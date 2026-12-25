"""L2 deterministic geometry gate for headless Blender 5.x (SpecBuilder-3D-Agent).

Dual-mode script:
- Outer mode (standard Python 3.11+): locates headless Blender, launches
  `blender --background --factory-startup --python-exit-code 1 --python l2_geometry_check.py -- --inner ...`,
  reads the structured JSON inspection report, and returns 0 on pass or non-zero on failure.
- Inner mode (--inner, inside Blender Python): rebuilds the project scene via its
  entrypoint (`build.py`), then verifies against `parts.json`:
  1. Semantic completeness (every section.id Collection and part.id Mesh Object exists).
  2. Evaluated world-space AABB containment inside part.bounds, section.envelope, and global_bounds.
  3. Exact triangle-mesh penetration check via mathutils.bvhtree.BVHTree (with smaller-triangle
     hotspot localization).
  4. Mesh topology & normal health (non-manifold edges, degenerate zero-area faces, outward signed volume).
  5. Per-part and total assembly triangle budget compliance.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from typing import Any

AXIS_TO_INDEX = {"X": 0, "Y": 1, "Z": 2}


def find_blender_binary(explicit: str | None = None) -> str | None:
    """Locate a Blender executable without hardcoding host-specific paths."""
    if explicit:
        p = Path(explicit)
        return str(p) if p.is_file() else shutil.which(explicit)

    env_bin = os.environ.get("BLENDER_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p)
        resolved = shutil.which(env_bin)
        if resolved:
            return resolved

    on_path = shutil.which("blender")
    if on_path:
        return on_path

    # Platform standard installation directories
    candidates: list[Path] = []
    prog_files = os.environ.get("ProgramFiles")
    if prog_files:
        bf = Path(prog_files) / "Blender Foundation"
        if bf.is_dir():
            # Sort descending so newest version (e.g. Blender 5.3) is preferred
            for exe in sorted(bf.glob("Blender */blender.exe"), reverse=True):
                candidates.append(exe)

    for mac_linux in (
        Path("/Applications/Blender.app/Contents/MacOS/Blender"),
        Path("/usr/bin/blender"),
        Path("/usr/local/bin/blender"),
        Path("/snap/bin/blender"),
    ):
        candidates.append(mac_linux)

    for cand in candidates:
        if cand.is_file():
            return str(cand)
    return None


def bounds_to_aabb(bounds: dict[str, Any]) -> tuple[list[float], list[float]]:
    if bounds["shape"] == "aabb":
        return [float(x) for x in bounds["min"]], [float(x) for x in bounds["max"]]
    if bounds["shape"] == "obb":
        import math

        c = [float(x) for x in bounds["center"]]
        he = [float(x) for x in bounds["half_extents"]]
        rx, ry, rz = [math.radians(float(a)) for a in bounds["rotation_euler_deg"]]
        cx, sx = math.cos(rx), math.sin(rx)
        cy, sy = math.cos(ry), math.sin(ry)
        cz, sz = math.cos(rz), math.sin(rz)
        rm = [
            [cz * cy, cz * sy * sx - sz * cx, cz * sy * cx + sz * sx],
            [sz * cy, sz * sy * sx + cz * cx, sz * sy * cx - cz * sx],
            [-sy, cy * sx, cy * cx],
        ]
        ext = [abs(rm[i][0]) * he[0] + abs(rm[i][1]) * he[1] + abs(rm[i][2]) * he[2] for i in range(3)]
        return [c[i] - ext[i] for i in range(3)], [c[i] + ext[i] for i in range(3)]
    axis_idx = AXIS_TO_INDEX[bounds["axis"]]
    c = [float(x) for x in bounds["center"]]
    r = float(bounds["radius"])
    half_len = float(bounds["length"]) / 2.0
    bmin = [c[i] - (half_len if i == axis_idx else r) for i in range(3)]
    bmax = [c[i] + (half_len if i == axis_idx else r) for i in range(3)]
    return bmin, bmax


def check_aabb_containment(
    outer_min: list[float],
    outer_max: list[float],
    inner_min: list[float],
    inner_max: list[float],
    tol: float,
) -> list[str]:
    violations: list[str] = []
    for idx, axis in enumerate(("X", "Y", "Z")):
        if inner_min[idx] < outer_min[idx] - tol:
            violations.append(f"{axis}-min ({inner_min[idx]:.5f} < {outer_min[idx]:.5f})")
        if inner_max[idx] > outer_max[idx] + tol:
            violations.append(f"{axis}-max ({inner_max[idx]:.5f} > {outer_max[idx]:.5f})")
    return violations


def _aabb_overlaps(min1: list[float], max1: list[float], min2: list[float], max2: list[float], pad: float = 0.0) -> bool:
    for i in range(3):
        if max1[i] + pad < min2[i] or max2[i] + pad < min1[i]:
            return False
    return True


def _count_connected_components(bm: Any) -> int:
    visited: set[int] = set()
    comps = 0
    for v in bm.verts:
        if v.index in visited:
            continue
        comps += 1
        stack = [v]
        visited.add(v.index)
        while stack:
            cur = stack.pop()
            for e in cur.link_edges:
                ov = e.other_vert(cur)
                if ov.index not in visited:
                    visited.add(ov.index)
                    stack.append(ov)
    return comps


def run_l2_check(
    project_dir: Path,
    *,
    parts_spec_rel: str = "parts.json",
    entrypoint_rel: str = "build.py",
    seed: int = 42,
    detail_tier: str = "standard",
    tolerance: float = 1e-4,
    check_floating: bool = False,
    floating_tolerance: float = 0.005,
    check_interfaces: bool = False,
    check_articulations: bool = False,
    only_section: str | None = None,
    max_sliver_ratio: float | None = None,
    blender_bin: str | None = None,
    save_blend: Path | None = None,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Outer orchestrator: invoke headless Blender and return structured L2 JSON report."""
    project_dir = project_dir.resolve()
    if not project_dir.is_dir():
        return {"ok": False, "issues": [{"code": "PROJECT_DIR_NOT_FOUND", "part_id": None, "message": f"Project dir not found: {project_dir}"}]}

    resolved_blender = find_blender_binary(blender_bin)
    if not resolved_blender:
        return {
            "ok": False,
            "issues": [
                {
                    "code": "BLENDER_NOT_FOUND",
                    "part_id": None,
                    "message": "No Blender binary found. Pass --blender-bin or set BLENDER_BIN environment variable.",
                }
            ],
        }

    with tempfile.TemporaryDirectory(prefix="specbuilder_l2_") as tmp_dir:
        report_path = Path(tmp_dir) / "l2_report.json"
        cmd = [
            resolved_blender,
            "--background",
            "--factory-startup",
            "--python-exit-code",
            "1",
            "--python",
            str(Path(__file__).resolve()),
            "--",
            "--inner",
            "--project-dir",
            str(project_dir),
            "--parts-spec",
            parts_spec_rel,
            "--entrypoint",
            entrypoint_rel,
            "--seed",
            str(seed),
            "--detail-tier",
            str(detail_tier),
            "--tolerance",
            str(tolerance),
            "--floating-tolerance",
            str(floating_tolerance),
            "--report-json",
            str(report_path),
        ]
        if check_floating:
            cmd.append("--check-floating")
        if check_interfaces:
            cmd.append("--check-interfaces")
        if check_articulations:
            cmd.append("--check-articulations")
        if only_section:
            cmd.extend(["--only-section", str(only_section)])
        if max_sliver_ratio is not None:
            cmd.extend(["--max-sliver-ratio", str(max_sliver_ratio)])
        if save_blend is not None:
            cmd.extend(["--save-blend", str(save_blend.resolve())])

        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )

        if not report_path.is_file():
            return {
                "ok": False,
                "blender_returncode": proc.returncode,
                "issues": [
                    {
                        "code": "BLENDER_EXECUTION_FAILED",
                        "part_id": None,
                        "message": f"Headless Blender failed to produce L2 report (rc={proc.returncode})",
                        "stderr_tail": proc.stderr[-1500:],
                        "stdout_tail": proc.stdout[-1500:],
                    }
                ],
            }

        report = json.loads(report_path.read_text(encoding="utf-8"))
        report["blender_returncode"] = proc.returncode
        return report


def _run_inner_blender_check(args: argparse.Namespace) -> int:
    """Inner worker executed inside Blender's embedded Python runtime."""
    import bmesh  # type: ignore
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    from mathutils.bvhtree import BVHTree  # type: ignore

    project_dir = args.project_dir.resolve()
    parts_path = project_dir / args.parts_spec
    entry_path = project_dir / args.entrypoint
    tol = float(args.tolerance)

    issues: list[dict[str, Any]] = []
    if not parts_path.is_file():
        issues.append({"code": "PARTS_SPEC_NOT_FOUND", "part_id": None, "message": f"Missing {args.parts_spec}"})
        args.report_json.write_text(json.dumps({"ok": False, "issues": issues}, indent=2), encoding="utf-8")
        return 1
    if not entry_path.is_file():
        issues.append({"code": "ENTRYPOINT_NOT_FOUND", "part_id": None, "message": f"Missing {args.entrypoint}"})
        args.report_json.write_text(json.dumps({"ok": False, "issues": issues}, indent=2), encoding="utf-8")
        return 1

    parts_spec = json.loads(parts_path.read_text(encoding="utf-8"))

    # Reset scene cleanly
    bpy.ops.wm.read_factory_settings(use_empty=True)

    # Import project entrypoint cleanly
    proj_str = str(project_dir)
    if proj_str not in sys.path:
        sys.path.insert(0, proj_str)

    spec = importlib.util.spec_from_file_location("specbuilder_project_entry", str(entry_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to import entrypoint {entry_path}")
    entry_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(entry_mod)

    if not hasattr(entry_mod, "build_scene"):
        raise RuntimeError(f"Entrypoint {args.entrypoint} must expose build_scene(parts_spec, seed=...)")
    try:
        entry_mod.build_scene(parts_spec, seed=int(args.seed), detail_tier=str(args.detail_tier))
    except TypeError:
        entry_mod.build_scene(parts_spec, seed=int(args.seed))

    if args.save_blend:
        args.save_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save_blend))

    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()

    global_min, global_max = bounds_to_aabb(parts_spec["global_bounds"])
    part_metrics: dict[str, dict[str, Any]] = {}
    part_meshes: dict[str, tuple[list[Any], list[tuple[int, int, int]]]] = {}
    part_aabbs: dict[str, tuple[list[float], list[float]]] = {}
    part_bvhs: dict[str, Any] = {}
    total_triangles = 0

    sections_to_check = parts_spec.get("sections", [])
    if args.only_section:
        sections_to_check = [s for s in sections_to_check if s["id"] == args.only_section]
        if not sections_to_check:
            issues.append(
                {
                    "code": "L2_UNKNOWN_SECTION",
                    "section_id": args.only_section,
                    "part_id": None,
                    "message": f"Requested --only-section '{args.only_section}' not found in parts.json",
                }
            )

    for sec in sections_to_check:
        sid = sec["id"]
        env_min, env_max = bounds_to_aabb(sec["envelope"])
        coll = bpy.data.collections.get(sid)
        if coll is None:
            issues.append(
                {
                    "code": "L2_MISSING_SECTION_COLLECTION",
                    "section_id": sid,
                    "part_id": None,
                    "message": f"Expected Blender Collection '{sid}' not found in scene",
                }
            )
            coll_obj_names: set[str] = set()
        else:
            coll_obj_names = {ob.name for ob in coll.all_objects if ob.type == "MESH"}

        for part in sec.get("parts", []):
            pid = part["id"]
            obj = bpy.data.objects.get(pid)
            if obj is None or obj.type != "MESH":
                issues.append(
                    {
                        "code": "L2_MISSING_PART_OBJECT",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Expected Mesh Object '{pid}' not found in scene",
                    }
                )
                continue

            if coll is not None and pid not in coll_obj_names:
                issues.append(
                    {
                        "code": "L2_WRONG_COLLECTION",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Mesh Object '{pid}' is not linked inside Collection '{sid}'",
                    }
                )

            ev = obj.evaluated_get(depsgraph)
            me = ev.to_mesh()
            me.calc_loop_triangles()
            mw = ev.matrix_world

            verts = [mw @ v.co for v in me.vertices]
            tris = [tuple(lt.vertices) for lt in me.loop_triangles]

            # Topology & normal check via bmesh on evaluated mesh
            bm = bmesh.new()
            bm.from_mesh(me)
            bm.transform(mw)
            bm.verts.index_update()
            non_manifold_edges = sum(1 for e in bm.edges if not e.is_manifold)
            degenerate_faces = sum(1 for f in bm.faces if f.calc_area() <= 1e-12)
            signed_volume = bm.calc_volume(signed=True) if non_manifold_edges == 0 else None
            connected_components = _count_connected_components(bm) if len(bm.verts) > 0 else 0
            bm.free()
            ev.to_mesh_clear()

            # Sliver triangle count (max_edge^2 / (2 * area) > 40 indicates severe sliver)
            sliver_triangles = 0
            for t0, t1, t2 in tris:
                v0, v1, v2 = verts[t0], verts[t1], verts[t2]
                e0 = (v1 - v0).length
                e1 = (v2 - v1).length
                e2 = (v0 - v2).length
                max_e = max(e0, e1, e2)
                area = 0.5 * (v1 - v0).cross(v2 - v0).length
                if area > 1e-12 and (max_e * max_e) / (2.0 * area) > 40.0:
                    sliver_triangles += 1

            tri_count = len(tris)
            total_triangles += tri_count

            if not verts or tri_count == 0:
                issues.append(
                    {
                        "code": "L2_EMPTY_MESH",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' has zero vertices or triangles",
                    }
                )
                continue

            amin = [min(v[i] for v in verts) for i in range(3)]
            amax = [max(v[i] for v in verts) for i in range(3)]

            # Check part.bounds, section.envelope, global_bounds
            pmin, pmax = bounds_to_aabb(part["bounds"])
            p_viols = check_aabb_containment(pmin, pmax, amin, amax, tol)
            if p_viols:
                issues.append(
                    {
                        "code": "L2_BOUNDS_EXCEEDED",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' mesh exceeds declared part.bounds: {', '.join(p_viols)}",
                    }
                )
            e_viols = check_aabb_containment(env_min, env_max, amin, amax, tol)
            if e_viols:
                issues.append(
                    {
                        "code": "L2_ENVELOPE_EXCEEDED",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' mesh exceeds section '{sid}' envelope: {', '.join(e_viols)}",
                    }
                )
            g_viols = check_aabb_containment(global_min, global_max, amin, amax, tol)
            if g_viols:
                issues.append(
                    {
                        "code": "L2_GLOBAL_BOUNDS_EXCEEDED",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' mesh exceeds global_bounds: {', '.join(g_viols)}",
                    }
                )

            if non_manifold_edges > 0:
                issues.append(
                    {
                        "code": "L2_NON_MANIFOLD_MESH",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' has {non_manifold_edges} non-manifold edge(s)",
                    }
                )
            if degenerate_faces > 0:
                issues.append(
                    {
                        "code": "L2_DEGENERATE_FACES",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' has {degenerate_faces} zero-area degenerate face(s)",
                    }
                )
            if signed_volume is not None and signed_volume <= 0.0:
                issues.append(
                    {
                        "code": "L2_INVERTED_NORMALS",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' closed manifold has non-positive signed volume ({signed_volume:.6f}); normals may be inverted",
                    }
                )

            p_budget = part.get("triangle_budget")
            p_hero_budget = part.get("hero_triangle_budget")
            if args.detail_tier == "standard" and p_budget is not None and tri_count > p_budget:
                issues.append(
                    {
                        "code": "L2_PART_TRIANGLE_BUDGET_EXCEEDED",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' has {tri_count} triangles, exceeding part triangle_budget ({p_budget})",
                    }
                )
            elif args.detail_tier == "hero" and p_hero_budget is not None and tri_count > p_hero_budget:
                issues.append(
                    {
                        "code": "L2_HERO_PART_TRIANGLE_BUDGET_EXCEEDED",
                        "section_id": sid,
                        "part_id": pid,
                        "message": f"Part '{pid}' has {tri_count} triangles in hero tier, exceeding hero_triangle_budget ({p_hero_budget})",
                    }
                )

            sliver_ratio = sliver_triangles / max(1, tri_count)
            if args.max_sliver_ratio is not None and sliver_ratio > float(args.max_sliver_ratio):
                issues.append(
                    {
                        "code": "L2_EXCESSIVE_SLIVER_TRIANGLES",
                        "section_id": sid,
                        "part_id": pid,
                        "sliver_triangles": sliver_triangles,
                        "sliver_ratio": round(sliver_ratio, 4),
                        "max_sliver_ratio": float(args.max_sliver_ratio),
                        "message": f"Part '{pid}' sliver triangle ratio {sliver_ratio:.4f} exceeds {float(args.max_sliver_ratio):.4f}",
                    }
                )

            part_meshes[pid] = (verts, tris)
            part_aabbs[pid] = (amin, amax)
            part_bvhs[pid] = BVHTree.FromPolygons(verts, tris, epsilon=0.0)
            part_metrics[pid] = {
                "section_id": sid,
                "triangles": tri_count,
                "triangle_budget": p_budget,
                "non_manifold_edges": non_manifold_edges,
                "degenerate_faces": degenerate_faces,
                "sliver_triangles": sliver_triangles,
                "sliver_ratio": round(sliver_ratio, 4),
                "connected_components": connected_components,
                "signed_volume": round(signed_volume, 6) if signed_volume is not None else None,
                "aabb_min": [round(x, 5) for x in amin],
                "aabb_max": [round(x, 5) for x in amax],
            }

    # Exact pairwise BVH mesh penetration check with AABB broad-phase pruning
    sorted_pids = sorted(part_bvhs.keys())
    g_span = max((Vector(global_max) - Vector(global_min)).length, 1e-6)
    quant = g_span * 0.05
    bvh_pairs_checked = 0
    bvh_narrow_phase_pairs = 0
    for i, a in enumerate(sorted_pids):
        amin_a, amax_a = part_aabbs[a]
        for b in sorted_pids[i + 1 :]:
            bvh_pairs_checked += 1
            amin_b, amax_b = part_aabbs[b]
            if not _aabb_overlaps(amin_a, amax_a, amin_b, amax_b, pad=1e-6):
                continue
            bvh_narrow_phase_pairs += 1
            overlaps = part_bvhs[a].overlap(part_bvhs[b])
            if not overlaps:
                continue
            va, ta = part_meshes[a]
            vb, tb = part_meshes[b]
            spots: Counter[tuple[float, float, float]] = Counter()
            for ia, ib in overlaps:
                pa = [va[idx] for idx in ta[ia]]
                pb = [vb[idx] for idx in tb[ib]]
                sa = max((pa[0] - pa[1]).length, (pa[1] - pa[2]).length, (pa[2] - pa[0]).length)
                sb = max((pb[0] - pb[1]).length, (pb[1] - pb[2]).length, (pb[2] - pb[0]).length)
                tri = pa if sa <= sb else pb
                c = (tri[0] + tri[1] + tri[2]) / 3.0
                spots[(round(c.x / quant) * quant, round(c.y / quant) * quant, round(c.z / quant) * quant)] += 1
            top_spots = [
                {"point": [round(pt[0], 4), round(pt[1], 4), round(pt[2], 4)], "triangle_pairs": cnt}
                for pt, cnt in spots.most_common(5)
            ]
            issues.append(
                {
                    "code": "L2_MESH_COLLISION",
                    "part_id": a,
                    "other_part_id": b,
                    "overlap_triangle_pairs": len(overlaps),
                    "hotspots": top_spots,
                    "message": f"Real mesh collision between '{a}' and '{b}' ({len(overlaps)} overlapping triangle pairs)",
                }
            )

    # Pairwise minimum surface gap helper (cached for floating + interface checks)
    pair_gap_cache: dict[tuple[str, str], float] = {}

    def _compute_pair_gap(pa: str, pb: str) -> float:
        key = (pa, pb) if pa < pb else (pb, pa)
        if key in pair_gap_cache:
            return pair_gap_cache[key]
        if part_bvhs[pa].overlap(part_bvhs[pb]):
            pair_gap_cache[key] = 0.0
            return 0.0
        best = float("inf")
        verts_a = part_meshes[pa][0]
        step_a = max(1, len(verts_a) // 2000)
        bvh_b = part_bvhs[pb]
        for pt in verts_a[::step_a]:
            hit = bvh_b.find_nearest(pt)
            if hit[0] is not None and hit[3] < best:
                best = float(hit[3])
        verts_b = part_meshes[pb][0]
        step_b = max(1, len(verts_b) // 2000)
        bvh_a = part_bvhs[pa]
        for pt in verts_b[::step_b]:
            hit = bvh_a.find_nearest(pt)
            if hit[0] is not None and hit[3] < best:
                best = float(hit[3])
        pair_gap_cache[key] = best
        return best

    # Nearest-neighbor physical gap & optional floating-part check (BVHTree.find_nearest)
    floating_tol = float(args.floating_tolerance)
    floating_parts: list[str] = []
    if len(sorted_pids) >= 2:
        for pid in sorted_pids:
            best_gap = float("inf")
            best_other: str | None = None
            for other in sorted_pids:
                if other == pid:
                    continue
                gap = _compute_pair_gap(pid, other)
                if gap < best_gap:
                    best_gap = gap
                    best_other = other

            gap_val = round(best_gap, 5) if best_gap < float("inf") else None
            part_metrics[pid]["nearest_neighbor"] = {"part_id": best_other, "gap": gap_val}
            if args.check_floating and (gap_val is None or gap_val > floating_tol):
                floating_parts.append(pid)
                issues.append(
                    {
                        "code": "L2_FLOATING_PART",
                        "section_id": part_metrics[pid]["section_id"],
                        "part_id": pid,
                        "nearest_part_id": best_other,
                        "gap": gap_val,
                        "floating_tolerance": floating_tol,
                        "message": f"Part '{pid}' is isolated/floating: nearest neighbor '{best_other}' is {gap_val} away (> {floating_tol})",
                    }
                )

    # Interface physical mating verification (--check-interfaces)
    interface_metrics: dict[str, Any] = {}
    if not args.only_section:
        iface_to_parts: dict[str, list[str]] = {iface["id"]: [] for iface in parts_spec.get("interfaces", [])}
        for sec in parts_spec.get("sections", []):
            for part in sec.get("parts", []):
                pid = part["id"]
                if pid not in part_bvhs:
                    continue
                for iref in part.get("interface_refs", []):
                    if iref in iface_to_parts and pid not in iface_to_parts[iref]:
                        iface_to_parts[iref].append(pid)
        for iface in parts_spec.get("interfaces", []):
            iid = iface["id"]
            tol_iface = float(iface.get("tolerance", 0.0))
            max_allowed_gap = max(tol_iface * 2.5, 0.005)
            members = sorted(iface_to_parts.get(iid, []))
            # Explicit owner/mating pair if declared in schema v1.1+
            owner_pid = iface.get("owner_part_id")
            mating_pid = iface.get("mating_part_id")
            if owner_pid and owner_pid in part_bvhs and owner_pid not in members:
                members.append(owner_pid)
            if mating_pid and mating_pid in part_bvhs and mating_pid not in members:
                members.append(mating_pid)
            members = sorted(set(members))

            min_cross_gap: float | None = None
            best_pair: list[str] | None = None
            for i_m, ma in enumerate(members):
                for mb in members[i_m + 1 :]:
                    # Prefer cross-section pairs when present, otherwise measure all member pairs
                    if owner_pid and mating_pid and {ma, mb} != {owner_pid, mating_pid}:
                        continue
                    g = _compute_pair_gap(ma, mb)
                    if min_cross_gap is None or g < min_cross_gap:
                        min_cross_gap = g
                        best_pair = [ma, mb]

            interface_metrics[iid] = {
                "tolerance": tol_iface,
                "max_allowed_gap": round(max_allowed_gap, 5),
                "referencing_parts": members,
                "measured_min_gap": round(min_cross_gap, 5) if min_cross_gap is not None else None,
                "closest_pair": best_pair,
            }
            if args.check_interfaces and len(members) >= 2 and min_cross_gap is not None and min_cross_gap > max_allowed_gap:
                issues.append(
                    {
                        "code": "L2_INTERFACE_MISMATCH",
                        "interface_id": iid,
                        "part_id": best_pair[0] if best_pair else None,
                        "other_part_id": best_pair[1] if best_pair else None,
                        "measured_gap": round(min_cross_gap, 5),
                        "max_allowed_gap": round(max_allowed_gap, 5),
                        "message": f"Interface '{iid}' mating gap {min_cross_gap:.5f} exceeds tolerance threshold {max_allowed_gap:.5f}",
                    }
                )

    # Articulation multi-state kinematic sweep collision verification (--check-articulations)
    articulation_metrics: list[dict[str, Any]] = []
    if args.check_articulations and not args.only_section and parts_spec.get("articulations"):
        import math
        from mathutils import Matrix  # type: ignore

        for art in parts_spec.get("articulations", []):
            aid = art["id"]
            apid = art["part_id"]
            if apid not in part_meshes:
                continue
            jtype = art["joint_type"]
            pivot_v = Vector([float(x) for x in art["pivot"]])
            axis_v = Vector([float(x) for x in art["axis"]]).normalized()
            base_verts, base_tris = part_meshes[apid]

            # Build downstream dependent set that moves rigidly with apid
            moving_parts: set[str] = {apid}
            changed_m = True
            while changed_m:
                changed_m = False
                for sec in parts_spec.get("sections", []):
                    for p in sec.get("parts", []):
                        if p["id"] not in moving_parts and any(d in moving_parts for d in p.get("depends_on", [])):
                            moving_parts.add(p["id"])
                            changed_m = True

            static_parts = [pid for pid in sorted_pids if pid not in moving_parts]
            state_results: list[dict[str, Any]] = []

            for sval in art.get("check_states", []):
                if jtype == "revolute":
                    rot_m = Matrix.Rotation(math.radians(float(sval)), 4, axis_v)
                    xf = Matrix.Translation(pivot_v) @ rot_m @ Matrix.Translation(-pivot_v)
                else:
                    xf = Matrix.Translation(axis_v * float(sval))

                collisions_at_state: list[dict[str, Any]] = []
                for mp in sorted(moving_parts):
                    if mp not in part_meshes:
                        continue
                    mv, mt = part_meshes[mp]
                    xf_verts = [xf @ v for v in mv]
                    xf_bvh = BVHTree.FromPolygons(xf_verts, mt, epsilon=0.0)
                    for sp in static_parts:
                        ov = xf_bvh.overlap(part_bvhs[sp])
                        if ov:
                            collisions_at_state.append(
                                {
                                    "moving_part_id": mp,
                                    "static_part_id": sp,
                                    "overlap_pairs": len(ov),
                                }
                            )
                            issues.append(
                                {
                                    "code": "L2_ARTICULATION_COLLISION",
                                    "articulation_id": aid,
                                    "state_value": sval,
                                    "part_id": mp,
                                    "other_part_id": sp,
                                    "overlap_triangle_pairs": len(ov),
                                    "message": f"Articulation '{aid}' at state {sval} causes collision between '{mp}' and '{sp}' ({len(ov)} pairs)",
                                }
                            )
                state_results.append({"state": sval, "collisions": collisions_at_state})

            articulation_metrics.append(
                {
                    "id": aid,
                    "part_id": apid,
                    "moving_parts": sorted(moving_parts),
                    "states_checked": state_results,
                }
            )

    total_budget = parts_spec.get("quality_gates", {}).get("total_triangle_budget")
    hero_total_budget = parts_spec.get("quality_gates", {}).get("hero_triangle_budget")
    if not args.only_section:
        if args.detail_tier == "standard" and total_budget is not None and total_triangles > total_budget:
            issues.append(
                {
                    "code": "L2_TOTAL_TRIANGLE_BUDGET_EXCEEDED",
                    "part_id": None,
                    "message": f"Total assembly triangles ({total_triangles}) exceeds total_triangle_budget ({total_budget})",
                }
            )
        elif args.detail_tier == "hero" and hero_total_budget is not None and total_triangles > hero_total_budget:
            issues.append(
                {
                    "code": "L2_HERO_TOTAL_TRIANGLE_BUDGET_EXCEEDED",
                    "part_id": None,
                    "message": f"Total hero assembly triangles ({total_triangles}) exceeds hero_triangle_budget ({hero_total_budget})",
                }
            )

    report = {
        "ok": len(issues) == 0,
        "blender_version": bpy.app.version_string,
        "project_id": parts_spec.get("project_id", ""),
        "seed": int(args.seed),
        "detail_tier": str(args.detail_tier),
        "only_section": args.only_section,
        "tolerance": tol,
        "check_floating": bool(args.check_floating),
        "floating_tolerance": floating_tol,
        "check_interfaces": bool(args.check_interfaces),
        "issue_count": len(issues),
        "issues": issues,
        "stats": {
            "sections_expected": len(sections_to_check),
            "parts_checked": len(part_metrics),
            "bvh_pairs_checked": bvh_pairs_checked,
            "bvh_narrow_phase_pairs": bvh_narrow_phase_pairs,
            "floating_parts_count": len(floating_parts),
            "total_triangles": total_triangles,
            "total_triangle_budget": total_budget,
        },
        "interfaces": interface_metrics,
        "articulations": articulation_metrics,
        "parts": part_metrics,
    }
    args.report_json.parent.mkdir(parents=True, exist_ok=True)
    args.report_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0 if report["ok"] else 1


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:]) if argv is None else list(argv)
    if "--" in raw_argv:
        raw_argv = raw_argv[raw_argv.index("--") + 1 :]

    parser = argparse.ArgumentParser(description="Run L2 headless Blender geometry check against parts.json.")
    parser.add_argument("--inner", action="store_true", help="Internal flag when executing inside Blender Python")
    parser.add_argument("--project-dir", type=Path, required=True, help="Directory containing parts.json and build.py")
    parser.add_argument("--parts-spec", type=str, default="parts.json", help="Relative path to parts.json")
    parser.add_argument("--entrypoint", type=str, default="build.py", help="Relative path to build.py")
    parser.add_argument("--seed", type=int, default=42, help="Deterministic build seed")
    parser.add_argument("--detail-tier", type=str, default="standard", help="Optional build_scene detail tier (default: standard)")
    parser.add_argument("--tolerance", type=float, default=1e-4, help="AABB containment tolerance in project units")
    parser.add_argument("--check-floating", action="store_true", help="Flag parts whose nearest neighbor gap exceeds --floating-tolerance")
    parser.add_argument("--floating-tolerance", type=float, default=0.005, help="Max physical gap for non-floating contact check")
    parser.add_argument("--check-interfaces", action="store_true", help="Verify physical mating gap across parts referencing each interface")
    parser.add_argument("--check-articulations", action="store_true", help="Sweep declared articulation check_states and verify zero BVH collisions")
    parser.add_argument("--only-section", type=str, default=None, help="Run sandboxed L2 check restricted to a single section_id")
    parser.add_argument("--max-sliver-ratio", type=float, default=None, help="Optional max sliver triangle ratio per part (e.g. 0.25)")
    parser.add_argument("--blender-bin", type=str, default=None, help="Optional explicit path to Blender binary")
    parser.add_argument("--save-blend", type=Path, default=None, help="Optional temporary .blend output path")
    parser.add_argument("--report-json", type=Path, default=None, help="Optional output path for JSON report")
    args = parser.parse_args(raw_argv)

    if args.inner:
        if args.report_json is None:
            raise ValueError("--report-json is required in --inner mode")
        return _run_inner_blender_check(args)

    report = run_l2_check(
        args.project_dir,
        parts_spec_rel=args.parts_spec,
        entrypoint_rel=args.entrypoint,
        seed=args.seed,
        detail_tier=args.detail_tier,
        tolerance=args.tolerance,
        check_floating=args.check_floating,
        floating_tolerance=args.floating_tolerance,
        check_interfaces=args.check_interfaces,
        check_articulations=args.check_articulations,
        only_section=args.only_section,
        max_sliver_ratio=args.max_sliver_ratio,
        blender_bin=args.blender_bin,
        save_blend=args.save_blend,
    )
    if args.report_json is not None:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        args.report_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
