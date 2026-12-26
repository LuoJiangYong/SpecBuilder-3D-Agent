"""Semantic-tree-preserving decimation & Three.js GLB exporter (asset-realtime-delivery).

Consumes ONLY contract artifacts:
  - delivery-spec.json (validated against contracts/schemas/delivery-spec.schema.json)
  - parts.json (validated against contracts/schemas/parts.schema.json)
  - source_ref (build_bundle.zip verified via SHA256 + validate_bundle.py, or .blend verified via SHA256)

Guarantees mandatory try/finally cleanup of isolated temporary unpack workspaces,
explicit `<section.id> -> <part.id>` glTF parent-child hierarchy preservation,
fastener-safe decimation within budgets.max_triangles, and optional multi-LOD export.

Dual-mode script:
  - Outer mode (standard Python 3.11+): contract validation, SHA256 verification,
    isolated unpack, headless Blender invocation, and guaranteed teardown.
  - Inner mode (--inner, Blender Python): scene rebuild/open, semantic Empty hierarchy
    construction, budget-driven decimation, and glTF 2.0 binary (.glb) export.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import inspect
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

MIN_DECIMATE_TRIANGLES = 24


def find_contracts_dir(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    cur = Path(__file__).resolve()
    for parent in [cur.parent, *cur.parents]:
        cand = parent / "contracts"
        if (cand / "validators" / "validate_delivery_spec.py").is_file():
            return cand
    raise FileNotFoundError("Could not locate contracts/validators directory; pass --contracts-dir explicitly.")


def find_blender_binary(explicit: str | None = None) -> str | None:
    """Locate headless Blender executable without hardcoding host paths."""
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

    candidates: list[Path] = []
    prog_files = os.environ.get("ProgramFiles")
    if prog_files:
        bf = Path(prog_files) / "Blender Foundation"
        if bf.is_dir():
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


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _load_module(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load module from {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _safe_extract_zip(zip_path: Path, dest_dir: Path) -> None:
    dest_resolved = dest_dir.resolve()
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            target = (dest_resolved / member.filename).resolve()
            if dest_resolved != target and dest_resolved not in target.parents:
                raise ValueError(f"Unsafe zip member path traversal detected: {member.filename}")
        zf.extractall(dest_resolved)


def export_glb(
    spec_file: Path,
    *,
    workspace_root: Path | None = None,
    blender_bin: str | None = None,
    dry_run: bool = False,
    timeout_seconds: int = 180,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Validate delivery-spec + source, export semantic-preserving GLB via headless Blender."""
    spec_file = spec_file.resolve()
    if not spec_file.is_file():
        return {"ok": False, "errors": [{"code": "SPEC_FILE_NOT_FOUND", "path": str(spec_file), "message": "delivery-spec.json not found"}]}

    base_root = (workspace_root or spec_file.parent).resolve()
    spec_data = json.loads(spec_file.read_text(encoding="utf-8"))

    cdir = find_contracts_dir(contracts_dir)
    val_delivery = _load_module("specbuilder_ard_val_delivery", cdir / "validators" / "validate_delivery_spec.py")
    val_parts = _load_module("specbuilder_ard_val_parts", cdir / "validators" / "validate_parts.py")
    val_bundle = _load_module("specbuilder_ard_val_bundle", cdir / "validators" / "validate_bundle.py")

    # Resolve parts.json if present on disk (may also come from build_bundle if relative to workspace)
    parts_path = (base_root / spec_data.get("parts_spec_path", "")).resolve() if isinstance(spec_data.get("parts_spec_path"), str) else None
    parts_data: dict[str, Any] | None = None
    if parts_path is not None and parts_path.is_file():
        parts_data = json.loads(parts_path.read_text(encoding="utf-8"))
        p_issues, _ = val_parts.validate_parts_data(parts_data)
        if p_issues:
            return {
                "ok": False,
                "stage": "parts_contract_check",
                "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in p_issues],
                "teardown": {"executed": False, "workspace_cleaned": True},
            }

    d_issues, _ = val_delivery.validate_delivery_spec_data(spec_data, parts_data=parts_data)
    if d_issues:
        return {
            "ok": False,
            "stage": "delivery_spec_contract_check",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in d_issues],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    target = spec_data["target"]
    if target != "threejs_glb":
        return {
            "ok": False,
            "stage": "target_routing",
            "errors": [
                {
                    "code": "TARGET_NOT_READY",
                    "path": "$.target",
                    "message": f"Target '{target}' is currently planned and not executable; only 'threejs_glb' is ready.",
                }
            ],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    sref = spec_data["source_ref"]
    source_path = (base_root / sref["path"]).resolve()
    if not source_path.is_file():
        return {
            "ok": False,
            "stage": "source_verify",
            "errors": [{"code": "SOURCE_NOT_FOUND", "path": sref["path"], "message": f"Source file not found: {source_path}"}],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    actual_sha = _sha256_file(source_path)
    if actual_sha != sref["sha256"]:
        return {
            "ok": False,
            "stage": "source_verify",
            "errors": [
                {
                    "code": "SOURCE_SHA256_MISMATCH",
                    "path": "$.source_ref.sha256",
                    "message": f"Source SHA256 mismatch: actual {actual_sha} != expected {sref['sha256']}",
                }
            ],
            "teardown": {"executed": False, "workspace_cleaned": True},
        }

    resolved_blender: str | None = None
    if not dry_run:
        resolved_blender = find_blender_binary(blender_bin)
        if not resolved_blender:
            return {
                "ok": False,
                "stage": "engine_lookup",
                "errors": [
                    {
                        "code": "BLENDER_NOT_FOUND",
                        "path": "$.target",
                        "message": "No Blender binary found. Pass --blender-bin or set BLENDER_BIN environment variable.",
                    }
                ],
                "teardown": {"executed": False, "workspace_cleaned": True},
            }

    output_path = (base_root / spec_data["output_path"]).resolve()
    scratch_dir = Path(tempfile.mkdtemp(prefix="specbuilder_deliver_"))
    errors: list[dict[str, Any]] = []
    inner_report: dict[str, Any] = {}

    try:
        effective_parts_path: Path | None = parts_path if (parts_path and parts_path.is_file()) else None
        bundle_root: Path | None = None

        if sref["type"] == "build_bundle":
            bundle_root = scratch_dir / "bundle"
            bundle_root.mkdir(parents=True, exist_ok=True)
            _safe_extract_zip(source_path, bundle_root)
            manifest_path = bundle_root / "manifest.json"
            if not manifest_path.is_file():
                errors.append({"code": "MANIFEST_MISSING", "path": "manifest.json", "message": "Unpacked bundle missing manifest.json"})
            else:
                manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
                b_issues, _ = val_bundle.validate_bundle_data(manifest, bundle_root=bundle_root)
                if b_issues:
                    errors.extend({"code": i.code, "path": i.path, "message": i.message} for i in b_issues)
                elif effective_parts_path is None:
                    cand_parts = bundle_root / manifest["parts_spec_path"]
                    if cand_parts.is_file():
                        effective_parts_path = cand_parts
                        parts_data = json.loads(cand_parts.read_text(encoding="utf-8"))
                        d2_issues, _ = val_delivery.validate_delivery_spec_data(spec_data, parts_data=parts_data)
                        if d2_issues:
                            errors.extend({"code": i.code, "path": i.path, "message": i.message} for i in d2_issues)

        if effective_parts_path is None or not effective_parts_path.is_file():
            errors.append({"code": "PARTS_SPEC_NOT_FOUND", "path": spec_data["parts_spec_path"], "message": "parts.json not found on disk or inside bundle"})

        if not errors and not dry_run:
            report_json = scratch_dir / "export_report.json"
            cmd = [
                str(resolved_blender),
                "--background",
                "--factory-startup",
                "--python-exit-code",
                "1",
                "--python",
                str(Path(__file__).resolve()),
                "--",
                "--inner",
                "--spec-file",
                str(spec_file),
                "--parts-file",
                str(effective_parts_path),
                "--source-type",
                sref["type"],
                "--source-path",
                str(bundle_root if sref["type"] == "build_bundle" else source_path),
                "--output-path",
                str(output_path),
                "--report-json",
                str(report_json),
            ]
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False)
            if proc.returncode == 0 and report_json.is_file():
                inner_report = json.loads(report_json.read_text(encoding="utf-8"))
            else:
                errors.append(
                    {
                        "code": "BLENDER_EXPORT_FAILED",
                        "returncode": proc.returncode,
                        "message": f"Headless Blender GLB export failed (rc={proc.returncode})",
                        "stderr_tail": proc.stderr[-1500:],
                        "stdout_tail": proc.stdout[-1500:],
                    }
                )
    except Exception as exc:
        errors.append({"code": "EXPORTER_EXCEPTION", "message": str(exc)})
    finally:
        if scratch_dir.exists():
            shutil.rmtree(scratch_dir)
        teardown = {
            "executed": True,
            "workspace_cleaned": not scratch_dir.exists(),
            "scratch_dir": str(scratch_dir),
        }

    return {
        "ok": len(errors) == 0 and teardown["workspace_cleaned"],
        "delivery_id": spec_data["delivery_id"],
        "target": target,
        "dry_run": dry_run,
        "output_path": str(output_path),
        "export": inner_report,
        "teardown": teardown,
        "errors": errors,
    }


def _count_evaluated_triangles() -> tuple[int, dict[str, int]]:
    import bpy  # type: ignore

    dg = bpy.context.evaluated_depsgraph_get()
    dg.update()
    total = 0
    per_obj: dict[str, int] = {}
    for obj in bpy.data.objects:
        if obj.type != "MESH":
            continue
        ev = obj.evaluated_get(dg)
        me = ev.to_mesh()
        me.calc_loop_triangles()
        tris = len(me.loop_triangles)
        ev.to_mesh_clear()
        per_obj[obj.name] = tris
        total += tris
    return total, per_obj


def _build_semantic_hierarchy(parts_spec: dict[str, Any], semantic_cfg: dict[str, Any]) -> dict[str, Any]:
    """Create explicit Empty parent hierarchy so Blender glTF exporter preserves section -> part tree."""
    import bmesh  # type: ignore
    import bpy  # type: ignore

    preserve_sections = bool(semantic_cfg["preserve_section_nodes"])
    preserve_parts = bool(semantic_cfg["preserve_part_nodes"])
    scene_coll = bpy.context.scene.collection

    # Flush depsgraph so any newly created object.location (e.g. non-zero part pivots)
    # is reflected in matrix_world BEFORE reparenting!
    bpy.context.view_layer.update()

    # Remove non-mesh helper objects (cameras/lights) so GLB stays clean
    for obj in list(bpy.data.objects):
        if obj.type in {"CAMERA", "LIGHT"}:
            bpy.data.objects.remove(obj, do_unlink=True)

    section_nodes_created: list[str] = []
    part_nodes_linked: list[str] = []

    if preserve_sections and preserve_parts:
        for sec in parts_spec.get("sections", []):
            sid = sec["id"]
            sec_empty = bpy.data.objects.get(sid)
            if sec_empty is None or sec_empty.type != "EMPTY":
                sec_empty = bpy.data.objects.new(name=sid, object_data=None)
                sec_empty.location = (0.0, 0.0, 0.0)
                scene_coll.objects.link(sec_empty)
            sec_empty["spec_section_id"] = sid
            section_nodes_created.append(sid)

            for part in sec.get("parts", []):
                pid = part["id"]
                pobj = bpy.data.objects.get(pid)
                if pobj is not None and pobj.type == "MESH":
                    if "pivot" in part and "spec_pivot" not in pobj:
                        pobj["spec_pivot"] = [float(x) for x in part["pivot"]]
                    world_mat = pobj.matrix_world.copy()
                    pobj.parent = sec_empty
                    pobj.matrix_parent_inverse = sec_empty.matrix_world.inverted()
                    pobj.matrix_world = world_mat
                    part_nodes_linked.append(pid)

    elif preserve_sections and not preserve_parts:
        # Merge parts inside each section into a single `<section.id>` Mesh Object
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        to_remove: list[Any] = []
        created_sections: list[tuple[str, Any, list[Any]]] = []

        for sec in parts_spec.get("sections", []):
            sid = sec["id"]
            bm = bmesh.new()
            mats: list[Any] = []
            for part in sec.get("parts", []):
                pobj = bpy.data.objects.get(part["id"])
                if pobj is None or pobj.type != "MESH":
                    continue
                to_remove.append(pobj)
                ev = pobj.evaluated_get(dg)
                me_copy = bpy.data.meshes.new_from_object(ev)
                me_copy.transform(pobj.matrix_world)
                remap: list[int] = []
                for mt in me_copy.materials:
                    if mt not in mats:
                        mats.append(mt)
                    remap.append(mats.index(mt))
                start = len(bm.faces)
                bm.from_mesh(me_copy)
                bm.faces.ensure_lookup_table()
                for f in bm.faces[start:]:
                    f.material_index = remap[f.material_index] if remap else 0
                bpy.data.meshes.remove(me_copy)

            merged_mesh = bpy.data.meshes.new(name=sid)
            bm.to_mesh(merged_mesh)
            bm.free()
            created_sections.append((sid, merged_mesh, mats))

        for pobj in to_remove:
            bpy.data.objects.remove(pobj, do_unlink=True)

        for sid, merged_mesh, mats in created_sections:
            for mt in mats:
                merged_mesh.materials.append(mt)
            sec_obj = bpy.data.objects.new(name=sid, object_data=merged_mesh)
            sec_obj["spec_section_id"] = sid
            scene_coll.objects.link(sec_obj)
            section_nodes_created.append(sid)

        bpy.context.view_layer.update()

    return {
        "preserve_section_nodes": preserve_sections,
        "preserve_part_nodes": preserve_parts,
        "section_nodes": section_nodes_created,
        "part_nodes": part_nodes_linked,
    }


def _apply_budget_decimation(target_max_tris: int, explicit_ratio: float | None = None) -> dict[str, Any]:
    """Apply fastener-safe Collapse decimation to meet target_max_tris / explicit_ratio."""
    import bpy  # type: ignore

    before_total, before_map = _count_evaluated_triangles()
    applied = False
    passes = 0

    if explicit_ratio is not None and explicit_ratio < 0.999:
        for obj in bpy.data.objects:
            if obj.type != "MESH":
                continue
            if before_map.get(obj.name, 0) <= MIN_DECIMATE_TRIANGLES:
                continue
            mod = obj.modifiers.get("sb_decimate") or obj.modifiers.new(name="sb_decimate", type="DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = max(0.05, min(1.0, float(explicit_ratio)))
            mod.use_collapse_triangulate = True
            applied = True
        passes += 1

    cur_total, cur_map = _count_evaluated_triangles()
    while cur_total > target_max_tris and passes < 4:
        passes += 1
        fixed_tris = sum(t for t in cur_map.values() if t <= MIN_DECIMATE_TRIANGLES)
        reducible_tris = max(cur_total - fixed_tris, 1)
        desired_reducible = max(target_max_tris - fixed_tris, int(reducible_tris * 0.1))
        factor = max(0.05, min(0.95, (desired_reducible / reducible_tris) * 0.92))

        for obj in bpy.data.objects:
            if obj.type != "MESH":
                continue
            if cur_map.get(obj.name, 0) <= MIN_DECIMATE_TRIANGLES:
                continue
            mod = obj.modifiers.get("sb_decimate") or obj.modifiers.new(name="sb_decimate", type="DECIMATE")
            mod.decimate_type = "COLLAPSE"
            mod.ratio = max(0.05, min(1.0, float(mod.ratio) * factor))
            mod.use_collapse_triangulate = True
            applied = True
        cur_total, cur_map = _count_evaluated_triangles()

    return {
        "decimation_applied": applied,
        "passes": passes,
        "triangles_before": before_total,
        "triangles_after": cur_total,
    }


def _bake_object_pbr_maps(obj: Any, bake_maps: list[str], tex_size: int) -> dict[str, Any]:
    """Unwrap UVs and run headless Blender 5.x Cycles PBR baking, rewiring a glTF-native baked material."""
    import bpy  # type: ignore

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = 8
    scene.cycles.use_adaptive_sampling = False
    scene.cycles.use_denoising = False
    scene.render.bake.margin = 4
    scene.render.bake.use_clear = True

    # Ensure clean selection & apply modifiers before UV unwrap / bake
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    for mod in list(obj.modifiers):
        try:
            bpy.ops.object.modifier_apply(modifier=mod.name)
        except Exception:
            pass

    if not obj.data.uv_layers:
        obj.data.uv_layers.new(name="UVMap")
    obj.data.uv_layers.active_index = 0

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")

    orig_mats = list(obj.data.materials)
    baked_images: dict[str, Any] = {}

    for map_name in bake_maps:
        img = bpy.data.images.new(name=f"{obj.name}_{map_name}", width=tex_size, height=tex_size, alpha=False)
        try:
            img.colorspace_settings.name = "sRGB" if map_name == "base_color" else "Non-Color"
        except Exception:
            pass

        temp_nodes: list[tuple[Any, Any]] = []
        restore_links: list[tuple[Any, Any, Any]] = []
        temp_emit_nodes: list[tuple[Any, Any]] = []

        for mat in orig_mats:
            if mat is None:
                continue
            if mat.node_tree is None:
                mat.use_nodes = True
            tree = mat.node_tree
            tex_node = tree.nodes.new("ShaderNodeTexImage")
            tex_node.image = img
            tree.nodes.active = tex_node
            temp_nodes.append((tree, tex_node))

            if map_name == "metallic":
                bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
                out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
                if bsdf is not None and out is not None:
                    surf_in = out.inputs["Surface"]
                    prev_from = surf_in.links[0].from_socket if surf_in.is_linked else None
                    emit = tree.nodes.new("ShaderNodeEmission")
                    m_in = bsdf.inputs["Metallic"]
                    if m_in.is_linked:
                        tree.links.new(m_in.links[0].from_socket, emit.inputs["Color"])
                    else:
                        mv = float(m_in.default_value)
                        emit.inputs["Color"].default_value = (mv, mv, mv, 1.0)
                    tree.links.new(emit.outputs["Emission"], surf_in)
                    restore_links.append((tree, surf_in, prev_from))
                    temp_emit_nodes.append((tree, emit))

        if map_name == "base_color":
            scene.render.bake.use_pass_direct = False
            scene.render.bake.use_pass_indirect = False
            scene.render.bake.use_pass_color = True
            bpy.ops.object.bake(type="DIFFUSE")
        elif map_name == "roughness":
            bpy.ops.object.bake(type="ROUGHNESS")
        elif map_name == "normal":
            bpy.ops.object.bake(type="NORMAL")
        elif map_name == "ao":
            bpy.ops.object.bake(type="AO")
        elif map_name == "metallic":
            bpy.ops.object.bake(type="EMIT")

        for tree, surf_in, prev_from in restore_links:
            for lk in list(surf_in.links):
                tree.links.remove(lk)
            if prev_from is not None:
                tree.links.new(prev_from, surf_in)
        for tree, en in temp_emit_nodes:
            tree.nodes.remove(en)
        for tree, tn in temp_nodes:
            tree.nodes.remove(tn)

        img.pack()
        baked_images[map_name] = img

    # Build clean glTF-native baked Principled BSDF material referencing baked PNGs
    baked_mat = bpy.data.materials.new(name=f"{obj.name}_baked_pbr")
    if baked_mat.node_tree is None:
        baked_mat.use_nodes = True
    tree = baked_mat.node_tree
    nodes, links = tree.nodes, tree.links
    nodes.clear()
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    # Preserve scalar metallic/roughness fallback from original material if not baked
    if orig_mats and orig_mats[0] is not None and orig_mats[0].node_tree is not None:
        orig_bsdf = next((n for n in orig_mats[0].node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if orig_bsdf is not None:
            bsdf.inputs["Metallic"].default_value = float(orig_bsdf.inputs["Metallic"].default_value)
            bsdf.inputs["Roughness"].default_value = float(orig_bsdf.inputs["Roughness"].default_value)

    if "base_color" in baked_images:
        n = nodes.new("ShaderNodeTexImage")
        n.image = baked_images["base_color"]
        links.new(n.outputs["Color"], bsdf.inputs["Base Color"])
    if "roughness" in baked_images:
        n = nodes.new("ShaderNodeTexImage")
        n.image = baked_images["roughness"]
        links.new(n.outputs["Color"], bsdf.inputs["Roughness"])
    if "metallic" in baked_images:
        n = nodes.new("ShaderNodeTexImage")
        n.image = baked_images["metallic"]
        links.new(n.outputs["Color"], bsdf.inputs["Metallic"])
    if "normal" in baked_images:
        n = nodes.new("ShaderNodeTexImage")
        n.image = baked_images["normal"]
        nm = nodes.new("ShaderNodeNormalMap")
        links.new(n.outputs["Color"], nm.inputs["Color"])
        links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])

    obj.data.materials.clear()
    obj.data.materials.append(baked_mat)
    return {"object": obj.name, "maps_baked": list(baked_images.keys()), "texture_size": tex_size}


def _apply_material_baking(spec_data: dict[str, Any]) -> dict[str, Any]:
    """Run Cycles texture baking across scene mesh objects when material_baking.enabled is true."""
    import bpy  # type: ignore

    mb = spec_data.get("material_baking") or {}
    if not mb.get("enabled", False):
        return {"enabled": False, "objects_baked": 0, "maps": []}

    bake_maps = list(mb.get("bake_maps", []))
    tex_size = int(spec_data["budgets"]["max_texture_size"])
    baked_records: list[dict[str, Any]] = []
    for obj in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
        baked_records.append(_bake_object_pbr_maps(obj, bake_maps, tex_size))

    return {
        "enabled": True,
        "texture_size": tex_size,
        "maps": bake_maps,
        "objects_baked": len(baked_records),
        "details": baked_records,
    }


def _invoke_gltf_export(filepath: Path) -> None:
    import bpy  # type: ignore

    filepath.parent.mkdir(parents=True, exist_ok=True)
    desired: dict[str, Any] = {
        "filepath": str(filepath),
        "export_format": "GLB",
        "export_yup": True,
        "export_apply": True,
        "export_materials": "EXPORT",
        "export_extras": True,
        "export_cameras": False,
        "export_lights": False,
    }
    supported = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    filtered = {k: v for k, v in desired.items() if k in supported}
    bpy.ops.export_scene.gltf(**filtered)


def _run_inner_export(args: argparse.Namespace) -> int:
    import bpy  # type: ignore

    spec_data = json.loads(args.spec_file.read_text(encoding="utf-8"))
    parts_spec = json.loads(args.parts_file.read_text(encoding="utf-8"))

    if args.source_type == "build_bundle":
        bundle_root = args.source_path.resolve()
        manifest = json.loads((bundle_root / "manifest.json").read_text(encoding="utf-8"))
        entry_path = bundle_root / manifest["entrypoint"]
        if str(bundle_root) not in sys.path:
            sys.path.insert(0, str(bundle_root))
        entry_mod = _load_module("specbuilder_deliver_entry", entry_path)
        params = manifest.get("parameters") or {}
        sig = inspect.signature(entry_mod.build_scene)
        extra_kwargs = {k: v for k, v in params.items() if k in sig.parameters}
        entry_mod.build_scene(parts_spec, seed=int(manifest["deterministic_seed"]), **extra_kwargs)
    else:
        bpy.ops.wm.open_mainfile(filepath=str(args.source_path.resolve()))

    hierarchy_info = _build_semantic_hierarchy(parts_spec, spec_data["semantic_tree"])

    budgets = spec_data["budgets"]
    max_tris = int(budgets["max_triangles"])
    lods = sorted(spec_data.get("lod_levels", []), key=lambda x: x["level"])

    # Primary deliverable (LOD0 if declared, else budgets.max_triangles)
    primary_ratio = float(lods[0]["ratio"]) if lods and lods[0]["level"] == 0 else None
    primary_cap = min(max_tris, int(lods[0]["max_triangles"])) if lods and lods[0]["level"] == 0 else max_tris
    decim_info = _apply_budget_decimation(primary_cap, explicit_ratio=primary_ratio)
    baking_info = _apply_material_baking(spec_data)

    out_path = args.output_path.resolve()
    _invoke_gltf_export(out_path)

    exported_files: list[dict[str, Any]] = [
        {
            "level": 0,
            "path": str(out_path),
            "size_bytes": out_path.stat().st_size,
            "sha256": _sha256_file(out_path),
            "triangles": decim_info["triangles_after"],
        }
    ]

    # Export additional LOD levels (> 0) as sibling `<stem>_lod<level>.glb`
    for lod in lods:
        lv = int(lod["level"])
        if lv == 0:
            continue
        lod_decim = _apply_budget_decimation(min(max_tris, int(lod["max_triangles"])), explicit_ratio=float(lod["ratio"]))
        lod_path = out_path.with_name(f"{out_path.stem}_lod{lv}{out_path.suffix}")
        _invoke_gltf_export(lod_path)
        exported_files.append(
            {
                "level": lv,
                "path": str(lod_path),
                "size_bytes": lod_path.stat().st_size,
                "sha256": _sha256_file(lod_path),
                "triangles": lod_decim["triangles_after"],
            }
        )

    inner_rep = {
        "ok": True,
        "blender_version": bpy.app.version_string,
        "hierarchy": hierarchy_info,
        "decimation": decim_info,
        "material_baking": baking_info,
        "exported_files": exported_files,
    }
    args.report_json.write_text(json.dumps(inner_rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:]) if argv is None else list(argv)
    if "--" in raw_argv:
        raw_argv = raw_argv[raw_argv.index("--") + 1 :]

    parser = argparse.ArgumentParser(description="Export semantic-tree-preserving Three.js GLB via headless Blender.")
    parser.add_argument("--inner", action="store_true", help="Internal flag when running inside Blender Python")
    parser.add_argument("spec_file_pos", nargs="?", type=Path, default=None, help="Path to delivery-spec.json")
    parser.add_argument("--spec-file", type=Path, default=None, help="Path to delivery-spec.json")
    parser.add_argument("--workspace-root", type=Path, default=None, help="Base directory for resolving relative paths")
    parser.add_argument("--blender-bin", type=str, default=None, help="Optional explicit Blender binary path")
    parser.add_argument("--dry-run", action="store_true", help="Validate spec, source, and teardown without running Blender")
    parser.add_argument("--contracts-dir", type=Path, default=None, help="Optional explicit contracts/ directory")
    # Inner arguments
    parser.add_argument("--parts-file", type=Path, default=None)
    parser.add_argument("--source-type", type=str, default="build_bundle")
    parser.add_argument("--source-path", type=Path, default=None)
    parser.add_argument("--output-path", type=Path, default=None)
    parser.add_argument("--report-json", type=Path, default=None)
    args = parser.parse_args(raw_argv)

    if args.inner:
        if not all([args.spec_file, args.parts_file, args.source_path, args.output_path, args.report_json]):
            raise ValueError("Missing required --inner arguments")
        return _run_inner_export(args)

    spec_file = args.spec_file or args.spec_file_pos
    if spec_file is None:
        parser.error("delivery-spec.json path is required")

    report = export_glb(
        spec_file,
        workspace_root=args.workspace_root,
        blender_bin=args.blender_bin,
        dry_run=args.dry_run,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
