"""Tier S2 Real Gmsh + CalculiX (ccx) Finite Element Analysis (FEA) Adapter (Skill 4).

Strictly enforces STRICT_REAL_SOLVE = True:
  - Auto-discovers isolated `gmsh` and `ccx` CLI binaries (never fabricates FEA stress/deflection).
  - Returns honest `verdict: "SOLVER_NOT_READY"` if either binary is missing.
  - Meshes real `.STEP` B-Rep solids with `gmsh -3 -order 2` (10-node quadratic C3D10 tetrahedra).
  - Generates a genuine CalculiX `*STATIC` `.inp` deck in consistent mm-N-MPa-tonne units.
  - Executes `ccx` in an isolated temporary scratch directory (guaranteed try/finally teardown).
  - Parses real `.frd` nodal displacements (DISP) & Cauchy stress tensors (STRESS) using
    fixed-width Fortran formatting to compute exact von Mises stress, peak hotspot `world_xyz`,
    maximum deflection, and Factor of Safety (`FoS = yield_strength_mpa / max_von_mises_mpa`).
  - Emits validated `simulation-result.json` + `engineering-review.json` (`domain: "stress_fea"`)
    with physics-grounded `design_patches` when `min_fos < target_fos` or deflection exceeds target.

Pure Python 3.11+ standard library only. Zero cross-skill references.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def find_contracts_dir(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    cur = Path(__file__).resolve()
    for parent in [cur.parent, *cur.parents]:
        cand = parent / "contracts"
        if (cand / "validators" / "validate_simulation_job.py").is_file():
            return cand
    raise FileNotFoundError("Could not locate contracts/validators; pass --contracts-dir explicitly.")


def _load_module(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load module: {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def find_gmsh_binary(explicit: str | None = None) -> str | None:
    if explicit:
        p = Path(explicit)
        return str(p.resolve()) if p.is_file() else shutil.which(explicit)
    env_bin = os.environ.get("GMSH_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p.resolve())
        w = shutil.which(env_bin)
        if w:
            return w
    on_path = shutil.which("gmsh")
    if on_path:
        return on_path
    cache_root = Path.home() / ".cache" / "specbuilder_cae_tools"
    if cache_root.is_dir():
        for pattern in ("**/gmsh.exe", "**/gmsh"):
            for cand in sorted(cache_root.glob(pattern)):
                if cand.is_file():
                    return str(cand.resolve())
    return None


def find_ccx_binary(explicit: str | None = None) -> str | None:
    if explicit:
        p = Path(explicit)
        return str(p.resolve()) if p.is_file() else shutil.which(explicit)
    env_bin = os.environ.get("CCX_BIN")
    if env_bin:
        p = Path(env_bin)
        if p.is_file():
            return str(p.resolve())
        w = shutil.which(env_bin)
        if w:
            return w
    for name in ("ccx", "ccx_static", "ccx_dynamic", "ccx_MT"):
        w = shutil.which(name)
        if w:
            return w
    cache_root = Path.home() / ".cache" / "specbuilder_cae_tools"
    if cache_root.is_dir():
        for pattern in ("**/ccx_static.exe", "**/ccx.exe", "**/ccx*.exe", "**/ccx"):
            for cand in sorted(cache_root.glob(pattern)):
                if cand.is_file() and "cgx" not in cand.name.lower():
                    return str(cand.resolve())
    return None


def _parse_gmsh_inp(inp_path: Path) -> tuple[dict[int, tuple[float, float, float]], str, list[tuple[int, list[int]]]]:
    """Parse Gmsh Abaqus .inp file into nodes dict and 3D solid tetrahedral elements only."""
    nodes: dict[int, tuple[float, float, float]] = {}
    solid_elements: list[tuple[int, list[int]]] = []
    elem_type = "C3D10"

    mode = ""
    current_etype = ""
    pending_elem_id: int | None = None
    pending_nodes: list[int] = []
    expected_nodes = 10

    def _flush_elem() -> None:
        nonlocal pending_elem_id, pending_nodes
        if pending_elem_id is not None and len(pending_nodes) >= 4:
            solid_elements.append((pending_elem_id, pending_nodes[:expected_nodes]))
        pending_elem_id = None
        pending_nodes = []

    for raw in inp_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("**"):
            continue
        if line.startswith("*"):
            _flush_elem()
            up = line.upper()
            if up.startswith("*NODE"):
                mode = "NODE"
            elif up.startswith("*ELEMENT"):
                mode = "ELEM"
                current_etype = ""
                for tok in up.split(","):
                    if "TYPE=" in tok:
                        current_etype = tok.split("=", 1)[1].strip()
                if current_etype in {"C3D10", "C3D4"}:
                    elem_type = current_etype
                    expected_nodes = 10 if current_etype == "C3D10" else 4
                else:
                    mode = "SKIP"
            else:
                mode = "SKIP"
            continue

        parts = [p.strip() for p in line.split(",") if p.strip()]
        if mode == "NODE" and len(parts) >= 4:
            nid = int(parts[0])
            nodes[nid] = (float(parts[1]), float(parts[2]), float(parts[3]))
        elif mode == "ELEM":
            vals = [int(p) for p in parts]
            if pending_elem_id is None:
                pending_elem_id = vals[0]
                pending_nodes = vals[1:]
            else:
                pending_nodes.extend(vals)
            if len(pending_nodes) >= expected_nodes:
                _flush_elem()

    _flush_elem()
    return nodes, elem_type, solid_elements


def _select_face_nodes(nodes: dict[int, tuple[float, float, float]], face: str) -> list[int]:
    xs = [c[0] for c in nodes.values()]
    ys = [c[1] for c in nodes.values()]
    zs = [c[2] for c in nodes.values()]
    bounds = {
        "x_min": (0, min(xs), max(xs) - min(xs)),
        "x_max": (0, max(xs), max(xs) - min(xs)),
        "y_min": (1, min(ys), max(ys) - min(ys)),
        "y_max": (1, max(ys), max(ys) - min(ys)),
        "z_min": (2, min(zs), max(zs) - min(zs)),
        "z_max": (2, max(zs), max(zs) - min(zs)),
    }
    ax, target, span = bounds[face]
    tol = max(0.25, span * 0.015)
    selected = sorted(nid for nid, co in nodes.items() if abs(co[ax] - target) <= tol)
    if not selected:
        # Fallback to closest 4 nodes on that face
        selected = [nid for nid, _ in sorted(nodes.items(), key=lambda kv: abs(kv[1][ax] - target))[:4]]
    return selected


def _write_calculix_deck(
    deck_path: Path,
    *,
    nodes: dict[int, tuple[float, float, float]],
    elem_type: str,
    solid_elements: list[tuple[int, list[int]]],
    fixed_nodes: list[int],
    load_nodes: list[int],
    force_n: float,
    load_dof: int,
    youngs_modulus_mpa: float,
    poisson_ratio: float,
    density_kg_m3: float,
) -> None:
    lines: list[str] = ["** SpecBuilder-3D-Agent CalculiX Static FEA Deck (mm-N-MPa-tonne)"]
    lines.append("*NODE, NSET=NALL")
    for nid in sorted(nodes.keys()):
        x, y, z = nodes[nid]
        lines.append(f"{nid}, {x:.6f}, {y:.6f}, {z:.6f}")

    lines.append(f"*ELEMENT, TYPE={elem_type}, ELSET=EALL")
    for eid, nids in solid_elements:
        if len(nids) <= 8:
            lines.append(f"{eid}, " + ", ".join(str(n) for n in nids))
        else:
            lines.append(f"{eid}, " + ", ".join(str(n) for n in nids[:8]) + ",")
            lines.append("  " + ", ".join(str(n) for n in nids[8:]))

    lines.append("*NSET, NSET=NFIXED")
    for i in range(0, len(fixed_nodes), 10):
        lines.append(", ".join(str(n) for n in fixed_nodes[i : i + 10]))

    lines.append("*NSET, NSET=NLOAD")
    for i in range(0, len(load_nodes), 10):
        lines.append(", ".join(str(n) for n in load_nodes[i : i + 10]))

    rho_tonne_mm3 = density_kg_m3 * 1e-12
    lines.extend(
        [
            "*MATERIAL, NAME=MAT_STRUCT",
            "*ELASTIC",
            f"{youngs_modulus_mpa:.4f}, {poisson_ratio:.4f}",
            "*DENSITY",
            f"{rho_tonne_mm3:.6e}",
            "*SOLID SECTION, ELSET=EALL, MATERIAL=MAT_STRUCT",
            "*STEP",
            "*STATIC",
            "*BOUNDARY",
            "NFIXED, 1, 3, 0.0",
            "*CLOAD",
        ]
    )
    per_node_f = float(force_n) / max(1, len(load_nodes))
    eff_dof = load_dof if load_dof in {1, 2, 3} else 3
    for nid in load_nodes:
        lines.append(f"{nid}, {eff_dof}, {per_node_f:.6f}")

    lines.extend(
        [
            "*NODE FILE",
            "U, S",
            "*END STEP",
        ]
    )
    deck_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _parse_frd_fixed_floats(line: str, count: int) -> tuple[int, list[float]] | None:
    """Parse CalculiX fixed-width Fortran .frd record: ' -1<10-char nid><12-char floats...>'."""
    if not line.startswith(" -1") or len(line) < 13 + 12 * count:
        return None
    try:
        nid = int(line[3:13].strip())
        vals = [float(line[13 + 12 * i : 13 + 12 * (i + 1)].strip()) for i in range(count)]
        return nid, vals
    except ValueError:
        return None


def parse_calculix_frd(frd_path: Path) -> dict[str, Any]:
    """Parse real CalculiX .frd nodal DISP and STRESS blocks and compute exact von Mises stress."""
    displacements: dict[int, tuple[float, float, float]] = {}
    von_mises: dict[int, float] = {}

    section = ""
    for line in frd_path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith(" -4"):
            up = line.upper()
            if "DISP" in up:
                section = "DISP"
            elif "STRESS" in up:
                section = "STRESS"
            else:
                section = ""
            continue
        if line.startswith(" -3"):
            section = ""
            continue
        if section == "DISP" and line.startswith(" -1"):
            parsed = _parse_frd_fixed_floats(line, 3)
            if parsed is not None:
                nid, v = parsed
                displacements[nid] = (v[0], v[1], v[2])
        elif section == "STRESS" and line.startswith(" -1"):
            parsed = _parse_frd_fixed_floats(line, 6)
            if parsed is not None:
                nid, (sxx, syy, szz, sxy, syz, szx) = parsed
                vm = math.sqrt(
                    max(
                        0.0,
                        0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2 + 6.0 * (sxy * sxy + syz * syz + szx * szx)),
                    )
                )
                von_mises[nid] = vm

    return {"displacements": displacements, "von_mises": von_mises}


def _round_to_step(value: float, step: float | None) -> float:
    if step and step > 0:
        return round(math.ceil(value / step) * step, 6)
    return round(value, 4)


def run_calculix_fea(
    job_file: Path,
    *,
    workspace_root: Path | None = None,
    output_result: Path | None = None,
    output_review: Path | None = None,
    gmsh_bin: str | None = None,
    ccx_bin: str | None = None,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate simulation-job.json and run real Gmsh + CalculiX static FEA."""
    job_file = job_file.resolve()
    if not job_file.is_file():
        return {"ok": False, "errors": [{"code": "JOB_FILE_NOT_FOUND", "message": f"Missing {job_file}"}]}

    job_data = json.loads(job_file.read_text(encoding="utf-8-sig"))
    cdir = find_contracts_dir(contracts_dir)
    val_job = _load_module("specbuilder_fea_val_job", cdir / "validators" / "validate_simulation_job.py")
    val_res = _load_module("specbuilder_fea_val_res", cdir / "validators" / "validate_simulation_result.py")
    val_rev = _load_module("specbuilder_fea_val_rev", cdir / "validators" / "validate_engineering_review.py")

    j_issues, _ = val_job.validate_simulation_job_data(job_data)
    if j_issues:
        return {"ok": False, "stage": "job_contract_check", "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in j_issues]}

    resolved_gmsh = find_gmsh_binary(gmsh_bin)
    resolved_ccx = find_ccx_binary(ccx_bin)
    if not resolved_gmsh or not resolved_ccx:
        missing = []
        if not resolved_gmsh:
            missing.append("gmsh")
        if not resolved_ccx:
            missing.append("ccx")
        not_ready = {
            "schema_version": "1.0.0",
            "job_id": job_data["job_id"],
            "project_id": job_data["project_id"],
            "study_type": job_data["study_type"],
            "solver_adapter": "gmsh_calculix",
            "solver_version": "unavailable",
            "strict_real_solve": True,
            "verdict": "SOLVER_NOT_READY",
            "summary": {"missing_binaries": missing},
            "hotspots": [],
            "recommended_patches": [],
            "errors": [{"code": "SOLVER_NOT_READY", "missing": missing, "message": f"Missing required real FEA binary(s): {', '.join(missing)}"}],
        }
        return {"ok": False, "verdict": "SOLVER_NOT_READY", "result": not_ready, "errors": not_ready["errors"]}

    base_root = (workspace_root or job_file.parent).resolve()
    step_path = (base_root / job_data["source_ref"]["path"]).resolve()
    if not step_path.is_file():
        return {"ok": False, "errors": [{"code": "STEP_NOT_FOUND", "message": f"Missing STEP source: {step_path}"}]}

    parts_path = (base_root / job_data["parts_spec_path"]).resolve()
    parts_data = json.loads(parts_path.read_text(encoding="utf-8-sig")) if parts_path.is_file() else {}

    # Material properties (material_override -> parts.json primary material -> Al 6061-T6 fallback)
    mat_src = (parts_data.get("materials") or [{}])[0] if isinstance(parts_data.get("materials"), list) else {}
    mo = job_data.get("material_override") or {}
    e_gpa = float(mo.get("youngs_modulus_gpa", mat_src.get("youngs_modulus_gpa", 68.9)))
    nu = float(mo.get("poisson_ratio", mat_src.get("poisson_ratio", 0.33)))
    rho = float(mo.get("density_kg_m3", mat_src.get("density_kg_m3", 2700.0)))
    yield_mpa = float(mo.get("yield_strength_mpa", mat_src.get("yield_strength_mpa", 276.0)))

    lcs = job_data.get("load_cases") or [{"id": "lc_default", "fixed_face": "x_min", "load_face": "x_max", "force_n": -500.0, "load_dof": 3}]
    lc = lcs[0]
    fixed_face = lc.get("fixed_face", "x_min")
    load_face = lc.get("load_face", "x_max")
    force_n = float(lc.get("force_n", -500.0))
    load_dof = int(lc.get("load_dof", 3))
    target_param_id = lc.get("target_param_on_fail")

    targets = job_data.get("targets") or {}
    target_fos = float(targets.get("min_fos", 1.5))
    target_defl = targets.get("max_deflection_mm")
    mesh_size_mm = float(targets.get("mesh_size_mm", 4.0))

    out_dir = (base_root / job_data.get("output_dir", "fea_out")).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    res_path = (output_result or (out_dir / "simulation-result.json")).resolve()
    rev_path = (output_review or (out_dir / "stress-fea-review.json")).resolve()

    scratch = Path(tempfile.mkdtemp(prefix="specbuilder_fea_"))
    timeout_s = int(job_data["safety"]["max_wall_time_minutes"]) * 60
    try:
        mesh_inp = scratch / "mesh_raw.inp"
        gmsh_cmd = [
            resolved_gmsh,
            str(step_path),
            "-3",
            "-order",
            "2",
            "-clmax",
            str(mesh_size_mm),
            "-clmin",
            str(max(0.5, mesh_size_mm * 0.4)),
            "-format",
            "inp",
            "-o",
            str(mesh_inp),
        ]
        p_gmsh = subprocess.run(gmsh_cmd, capture_output=True, text=True, timeout=timeout_s, check=False)
        if p_gmsh.returncode != 0 or not mesh_inp.is_file():
            return {
                "ok": False,
                "verdict": "SOLVER_ERROR",
                "errors": [{"code": "GMSH_MESH_FAILED", "returncode": p_gmsh.returncode, "stderr_tail": p_gmsh.stderr[-1200:], "stdout_tail": p_gmsh.stdout[-1200:]}],
            }

        nodes, elem_type, solid_elements = _parse_gmsh_inp(mesh_inp)
        if not nodes or not solid_elements:
            return {"ok": False, "verdict": "SOLVER_ERROR", "errors": [{"code": "EMPTY_SOLID_MESH", "message": "Gmsh produced zero 3D solid elements"}]}

        fixed_nodes = _select_face_nodes(nodes, fixed_face)
        load_nodes = _select_face_nodes(nodes, load_face)
        deck_path = scratch / "study.inp"
        _write_calculix_deck(
            deck_path,
            nodes=nodes,
            elem_type=elem_type,
            solid_elements=solid_elements,
            fixed_nodes=fixed_nodes,
            load_nodes=load_nodes,
            force_n=force_n,
            load_dof=load_dof,
            youngs_modulus_mpa=e_gpa * 1000.0,
            poisson_ratio=nu,
            density_kg_m3=rho,
        )

        # Execute real CalculiX ccx binary
        ccx_env = dict(os.environ)
        ccx_env["OMP_NUM_THREADS"] = "2"
        ccx_dir = str(Path(resolved_ccx).parent)
        ccx_env["PATH"] = ccx_dir + os.pathsep + ccx_env.get("PATH", "")
        p_ccx = subprocess.run([resolved_ccx, "-i", "study"], cwd=str(scratch), env=ccx_env, capture_output=True, text=True, timeout=timeout_s, check=False)
        frd_path = scratch / "study.frd"
        if p_ccx.returncode != 0 or not frd_path.is_file():
            return {
                "ok": False,
                "verdict": "SOLVER_ERROR",
                "errors": [{"code": "CCX_SOLVE_FAILED", "returncode": p_ccx.returncode, "stderr_tail": p_ccx.stderr[-1200:], "stdout_tail": p_ccx.stdout[-1200:]}],
            }

        parsed = parse_calculix_frd(frd_path)
        disps = parsed["displacements"]
        vms = parsed["von_mises"]
        if not disps or not vms:
            return {"ok": False, "verdict": "SOLVER_ERROR", "errors": [{"code": "FRD_PARSE_EMPTY", "message": "CalculiX .frd contained no DISP/STRESS records"}]}

        # Exact peak von Mises stress, 99th-percentile stress & peak displacement
        peak_vm_nid, peak_vm_mpa = max(vms.items(), key=lambda kv: kv[1])
        sorted_vm = sorted(vms.values())
        p99_vm_mpa = sorted_vm[min(len(sorted_vm) - 1, int(len(sorted_vm) * 0.99))]
        peak_vm_xyz = list(nodes.get(peak_vm_nid, (0.0, 0.0, 0.0)))

        peak_disp_nid, peak_disp_mm = max(
            ((nid, math.sqrt(u[0] ** 2 + u[1] ** 2 + u[2] ** 2)) for nid, u in disps.items()),
            key=lambda kv: kv[1],
        )
        peak_disp_xyz = list(nodes.get(peak_disp_nid, (0.0, 0.0, 0.0)))

        min_fos = yield_mpa / max(peak_vm_mpa, 1e-6)
        p99_fos = yield_mpa / max(p99_vm_mpa, 1e-6)
        fos_ok = min_fos >= target_fos
        defl_ok = True if target_defl is None else (peak_disp_mm <= float(target_defl))
        verdict = "PASS" if (fos_ok and defl_ok) else "FAIL"

        # Determine primary part_id from parts.json for traceable overlays/patches
        primary_part_id = None
        for sec in parts_data.get("sections", []):
            for p in sec.get("parts", []):
                primary_part_id = p.get("id")
                break
            if primary_part_id:
                break

        recommended_patches: list[dict[str, Any]] = []
        if not fos_ok or not defl_ok:
            # Synthesize physics-grounded parameter patch if target_param_on_fail exists in parts.json
            param_meta = None
            if target_param_id:
                param_meta = next((p for p in parts_data.get("parameters", []) if p.get("id") == target_param_id), None)
            if param_meta is not None and not param_meta.get("locked", False):
                old_val = float(param_meta["value"])
                # Bending stress ~ 1/t^2, deflection ~ 1/t^3 -> scale conservatively
                scale_fos = math.sqrt(target_fos / max(min_fos, 0.05)) * 1.15 if not fos_ok else 1.0
                scale_defl = ((peak_disp_mm / float(target_defl)) ** (1.0 / 3.0)) * 1.10 if (not defl_ok and target_defl) else 1.0
                scale = max(1.15, scale_fos, scale_defl)
                proposed = _round_to_step(old_val * scale, param_meta.get("step"))
                if param_meta.get("max") is not None:
                    proposed = min(float(param_meta["max"]), proposed)
                if param_meta.get("min") is not None:
                    proposed = max(float(param_meta["min"]), proposed)
                patch_entry: dict[str, Any] = {
                    "patch_id": f"fea_reinforce_{target_param_id}",
                    "target_param": target_param_id,
                    "operation": "set",
                    "old_value": old_val,
                    "new_value": proposed,
                    "unit": param_meta.get("unit", "mm"),
                    "rationale": (
                        f"Real CalculiX FEA measured peak von Mises={peak_vm_mpa:.2f} MPa (FoS={min_fos:.2f} < target {target_fos:.2f}, "
                        f"max_defl={peak_disp_mm:.3f} mm); scale {target_param_id} {old_val} -> {proposed}."
                    ),
                    "expected_effect": f"Reduce peak bending stress below {yield_mpa / target_fos:.1f} MPa (FoS >= {target_fos:.2f})",
                    "priority": "p0",
                }
                if primary_part_id:
                    patch_entry["target_part_id"] = primary_part_id
                recommended_patches.append(patch_entry)

        hotspots = [
            {
                **({"part_id": primary_part_id} if primary_part_id else {}),
                "label": f"Peak Stress {peak_vm_mpa:.1f} MPa (FoS {min_fos:.2f})",
                "world_xyz": [round(x, 4) for x in peak_vm_xyz],
                "metric": "von_mises_mpa",
                "value": round(peak_vm_mpa, 3),
                "unit": "MPa",
                "severity": "info" if fos_ok else "critical",
            },
            {
                **({"part_id": primary_part_id} if primary_part_id else {}),
                "label": f"Max Deflection {peak_disp_mm:.3f} mm",
                "world_xyz": [round(x, 4) for x in peak_disp_xyz],
                "metric": "max_deflection_mm",
                "value": round(peak_disp_mm, 4),
                "unit": "mm",
                "severity": "info" if defl_ok else "warn",
            },
        ]

        sim_result: dict[str, Any] = {
            "schema_version": "1.0.0",
            "job_id": job_data["job_id"],
            "project_id": job_data["project_id"],
            "study_type": job_data["study_type"],
            "solver_adapter": "gmsh_calculix",
            "solver_version": f"gmsh+ccx ({Path(resolved_ccx).name})",
            "strict_real_solve": True,
            "verdict": verdict,
            "summary": {
                "element_type": elem_type,
                "node_count": len(nodes),
                "element_count": len(solid_elements),
                "fixed_node_count": len(fixed_nodes),
                "loaded_node_count": len(load_nodes),
                "applied_force_n": force_n,
                "yield_strength_mpa": yield_mpa,
                "max_von_mises_mpa": round(peak_vm_mpa, 3),
                "p99_von_mises_mpa": round(p99_vm_mpa, 3),
                "min_fos": round(min_fos, 3),
                "p99_fos": round(p99_fos, 3),
                "target_fos": target_fos,
                "max_deflection_mm": round(peak_disp_mm, 4),
                "target_max_deflection_mm": target_defl,
            },
            "hotspots": hotspots,
            "recommended_patches": recommended_patches,
            "artifacts": {},
            "errors": [],
        }

        hard_vetoes: list[dict[str, Any]] = []
        if not fos_ok:
            hard_vetoes.append(
                {
                    "code": "FOS_BELOW_TARGET",
                    "severity": "blocking",
                    **({"part_id": primary_part_id} if primary_part_id else {}),
                    "message": f"Minimum safety factor {min_fos:.2f} < target {target_fos:.2f} (peak von Mises {peak_vm_mpa:.1f} MPa vs yield {yield_mpa:.1f} MPa)",
                }
            )
        if not defl_ok and target_defl is not None:
            hard_vetoes.append(
                {
                    "code": "MAX_DEFLECTION_EXCEEDED",
                    "severity": "blocking",
                    **({"part_id": primary_part_id} if primary_part_id else {}),
                    "message": f"Peak deflection {peak_disp_mm:.3f} mm exceeds allowable {float(target_defl):.3f} mm",
                }
            )

        fos_score = round(min(10.0, max(1.0, (min_fos / max(target_fos, 0.1)) * 8.5)), 2)
        review_obj: dict[str, Any] = {
            "schema_version": "1.0.0",
            "review_id": f"sim_fea_{job_data['job_id']}"[:64],
            "project_id": job_data["project_id"],
            "stage": "stage3_simulation",
            "round": 1,
            "reviewer_id": "stress_fea_solver",
            "domain": "stress_fea",
            "verdict": "PASS" if not hard_vetoes else "HARD_VETO",
            "overall_score": min(9.5, fos_score) if not hard_vetoes else min(5.5, fos_score),
            "criteria_scores": {
                "safety_factor_margin": fos_score,
                "stiffness_deflection": 9.0 if defl_ok else 4.0,
            },
            "hard_vetoes": hard_vetoes,
            "spatial_findings": [
                {
                    **({"part_id": primary_part_id} if primary_part_id else {}),
                    "severity": "critical" if not fos_ok else "minor",
                    "observation": f"Peak von Mises stress {peak_vm_mpa:.2f} MPa (FoS={min_fos:.2f}) at node {peak_vm_nid}",
                    "world_xyz": [round(x, 4) for x in peak_vm_xyz],
                }
            ],
            "design_patches": recommended_patches,
            "spatial_overlays": [
                {
                    "kind": "stress_hotspot",
                    "label": f"Peak {peak_vm_mpa:.0f}MPa (FoS {min_fos:.2f})",
                    "world_xyz": [round(x, 4) for x in peak_vm_xyz],
                    "severity": "info" if fos_ok else "critical",
                    **({"part_id": primary_part_id} if primary_part_id else {}),
                    "value": round(peak_vm_mpa, 2),
                    "unit": "MPa",
                }
            ],
            "evidence_files": [],
        }

        r_issues, _ = val_res.validate_simulation_result_data(sim_result)
        if r_issues:
            return {"ok": False, "stage": "result_contract_check", "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in r_issues]}

        ev_issues, _ = val_rev.validate_engineering_review_data(review_obj, parts_data=parts_data if parts_data else None)
        if ev_issues:
            return {"ok": False, "stage": "review_contract_check", "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in ev_issues]}

        res_path.parent.mkdir(parents=True, exist_ok=True)
        res_path.write_text(json.dumps(sim_result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        rev_path.parent.mkdir(parents=True, exist_ok=True)
        rev_path.write_text(json.dumps(review_obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    finally:
        if scratch.exists():
            shutil.rmtree(scratch)
        teardown = {"executed": True, "workspace_cleaned": not scratch.exists()}

    return {
        "ok": True,
        "verdict": sim_result["verdict"],
        "result_path": str(res_path),
        "review_path": str(rev_path),
        "result": sim_result,
        "review": review_obj,
        "teardown": teardown,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Tier S2 real Gmsh + CalculiX static FEA adapter.")
    parser.add_argument("--job", type=Path, required=True)
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--output-result", type=Path, default=None)
    parser.add_argument("--output-review", type=Path, default=None)
    parser.add_argument("--gmsh-bin", type=str, default=None)
    parser.add_argument("--ccx-bin", type=str, default=None)
    parser.add_argument("--contracts-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    rep = run_calculix_fea(
        args.job,
        workspace_root=args.workspace_root,
        output_result=args.output_result,
        output_review=args.output_review,
        gmsh_bin=args.gmsh_bin,
        ccx_bin=args.ccx_bin,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
