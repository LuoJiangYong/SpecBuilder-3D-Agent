"""Headless Blender 5.x multi-asset instanced scene assembler for scene.schema.json.

Consumes a validated `scene.json`, builds each unique asset in `asset_catalog` ONCE
(preserving shared bpy.data.meshes across all placements for true instancing), places
every instance under an explicit `<instance_id>` parent Empty with full world transform,
and optionally exports a compact instanced Three.js .glb.

Pure Python 3.11+ stdlib outer orchestrator + Blender Python --inner worker.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import l2_geometry_check  # noqa: E402


def _find_contracts_dir(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    cur = Path(__file__).resolve()
    for parent in [cur.parent, *cur.parents]:
        cand = parent / "contracts"
        if (cand / "validators" / "validate_scene.py").is_file():
            return cand
    raise FileNotFoundError("Could not locate contracts/validators/validate_scene.py")


def _load_mod(name: str, path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load {path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def assemble_scene(
    scene_file: Path,
    *,
    export_glb: Path | None = None,
    save_blend: Path | None = None,
    seed: int = 42,
    blender_bin: str | None = None,
    contracts_dir: Path | None = None,
    timeout_seconds: int = 180,
) -> dict[str, Any]:
    """Validate scene.json (L1) and assemble all instanced assets in headless Blender."""
    scene_file = scene_file.resolve()
    if not scene_file.is_file():
        return {"ok": False, "errors": [{"code": "SCENE_FILE_NOT_FOUND", "message": f"Missing {scene_file}"}]}

    cdir = _find_contracts_dir(contracts_dir)
    val_scene = _load_mod("sb_val_scene", cdir / "validators" / "validate_scene.py")
    scene_data = json.loads(scene_file.read_text(encoding="utf-8"))
    s_issues, s_stats = val_scene.validate_scene_data(scene_data)
    if s_issues:
        return {
            "ok": False,
            "stage": "l1_scene_check",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in s_issues],
            "stats": s_stats,
        }

    resolved_blender = l2_geometry_check.find_blender_binary(blender_bin)
    if not resolved_blender:
        return {"ok": False, "errors": [{"code": "BLENDER_NOT_FOUND", "message": "No Blender binary found"}]}

    scratch = Path(tempfile.mkdtemp(prefix="specbuilder_scene_"))
    rep: dict[str, Any]
    try:
        report_json = scratch / "scene_report.json"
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
            "--scene-file",
            str(scene_file),
            "--scratch-dir",
            str(scratch),
            "--seed",
            str(seed),
            "--report-json",
            str(report_json),
        ]
        if export_glb is not None:
            cmd.extend(["--export-glb", str(export_glb.resolve())])
        if save_blend is not None:
            cmd.extend(["--save-blend", str(save_blend.resolve())])

        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_seconds, check=False)
        if proc.returncode != 0 or not report_json.is_file():
            rep = {
                "ok": False,
                "errors": [
                    {
                        "code": "SCENE_ASSEMBLY_FAILED",
                        "returncode": proc.returncode,
                        "message": f"Headless Blender scene assembly failed (rc={proc.returncode})",
                        "stderr_tail": proc.stderr[-1500:],
                    }
                ],
            }
        else:
            rep = json.loads(report_json.read_text(encoding="utf-8"))
    finally:
        if scratch.exists():
            shutil.rmtree(scratch)

    rep["teardown"] = {"executed": True, "workspace_cleaned": not scratch.exists()}
    return rep


def _build_asset_prototype_blend(asset_entry: dict[str, Any], scene_base: Path, scratch_dir: Path, seed: int) -> tuple[Path, list[dict[str, Any]]]:
    """Build an asset once in an isolated pass, save to a temporary prototype .blend, and return part metadata."""
    import bpy  # type: ignore

    aid = asset_entry["asset_id"]
    src_path = (scene_base / asset_entry["path"]).resolve()
    if asset_entry["source_type"] == "build_bundle":
        unpack_dir = scratch_dir / f"asset_{aid}"
        unpack_dir.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(src_path, "r") as zf:
            zf.extractall(unpack_dir)
        manifest = json.loads((unpack_dir / "manifest.json").read_text(encoding="utf-8"))
        proj_dir = unpack_dir
        parts_file = proj_dir / manifest["parts_spec_path"]
        entry_file = proj_dir / manifest["entrypoint"]
    else:
        proj_dir = src_path
        parts_file = proj_dir / "parts.json"
        entry_file = proj_dir / "build.py"

    parts_spec = json.loads(parts_file.read_text(encoding="utf-8"))
    old_kit = sys.modules.pop("kit", None)
    sys.path.insert(0, str(proj_dir))
    try:
        mod = _load_mod(f"sb_scene_asset_{aid}", entry_file)
        mod.build_scene(parts_spec, seed=seed)
    finally:
        if str(proj_dir) in sys.path:
            sys.path.remove(str(proj_dir))
        sys.modules.pop("kit", None)
        if old_kit is not None:
            sys.modules["kit"] = old_kit

    meta: list[dict[str, Any]] = []
    for ob in sorted((o for o in bpy.data.objects if o.type == "MESH"), key=lambda o: o.name):
        proto_mesh_name = f"proto_{aid}__{ob.name}"
        ob.data.name = proto_mesh_name
        mw = ob.matrix_world
        meta.append(
            {
                "part_name": ob.name,
                "mesh_name": proto_mesh_name,
                "matrix_rows": [[float(v) for v in row] for row in mw],
            }
        )

    proto_blend = scratch_dir / f"proto_{aid}.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(proto_blend))
    return proto_blend, meta


def _run_inner_assemble(args: argparse.Namespace) -> int:
    import bpy  # type: ignore
    from mathutils import Matrix  # type: ignore

    scene_file = args.scene_file.resolve()
    scene_base = scene_file.parent
    scene_data = json.loads(scene_file.read_text(encoding="utf-8"))
    scratch_dir = args.scratch_dir.resolve()

    # 1. Build each unique asset prototype once into an isolated temporary .blend
    proto_blends: dict[str, tuple[Path, list[dict[str, Any]]]] = {}
    for entry in scene_data["asset_catalog"]:
        proto_blends[entry["asset_id"]] = _build_asset_prototype_blend(entry, scene_base, scratch_dir, int(args.seed))

    # 2. Reset cleanly and append only the unique prototype Mesh datablocks (+ their materials)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    loaded_meshes: dict[str, Any] = {}
    for aid, (pblend, meta_list) in proto_blends.items():
        wanted = [m["mesh_name"] for m in meta_list]
        with bpy.data.libraries.load(str(pblend), link=False) as (data_from, data_to):
            data_to.meshes = [name for name in data_from.meshes if name in wanted]
        for me in data_to.meshes:
            if me is not None:
                loaded_meshes[me.name] = me

    # 3. Instantiate every placement sharing the exact same Mesh datablocks!
    root_coll = bpy.context.scene.collection
    instanced_nodes: list[str] = []
    shared_mesh_ids: set[str] = set()
    total_mesh_objects = 0

    for pl in scene_data["placements"]:
        iid = pl["instance_id"]
        aid = pl["asset_id"]
        scale = float(pl.get("scale", 1.0))
        pos = [float(x) for x in pl["position"]]
        rot = [math.radians(float(a)) for a in pl["rotation_euler_deg"]]

        parent_empty = bpy.data.objects.new(name=iid, object_data=None)
        parent_empty.location = tuple(pos)
        parent_empty.rotation_euler = tuple(rot)
        parent_empty.scale = (scale, scale, scale)
        parent_empty["spec_instance_id"] = iid
        parent_empty["spec_asset_id"] = aid
        if "zone_id" in pl:
            parent_empty["spec_zone_id"] = pl["zone_id"]
        root_coll.objects.link(parent_empty)
        instanced_nodes.append(iid)

        _, meta_list = proto_blends[aid]
        for item in meta_list:
            proto_mesh = loaded_meshes[item["mesh_name"]]
            part_name = item["part_name"]
            inst_obj = bpy.data.objects.new(name=f"{iid}__{part_name}", object_data=proto_mesh)
            inst_obj.parent = parent_empty
            inst_obj.matrix_basis = Matrix(item["matrix_rows"])
            inst_obj["spec_instance_id"] = iid
            inst_obj["spec_asset_id"] = aid
            inst_obj["spec_part_id"] = part_name
            root_coll.objects.link(inst_obj)
            shared_mesh_ids.add(proto_mesh.name)
            total_mesh_objects += 1

    bpy.context.view_layer.update()

    if args.save_blend:
        args.save_blend.parent.mkdir(parents=True, exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=str(args.save_blend))

    glb_info = None
    if args.export_glb:
        args.export_glb.parent.mkdir(parents=True, exist_ok=True)
        desired = {
            "filepath": str(args.export_glb),
            "export_format": "GLB",
            "export_yup": True,
            "export_apply": False,  # Preserve shared instanced mesh datablocks!
            "export_materials": "EXPORT",
            "export_extras": True,
            "export_cameras": False,
            "export_lights": False,
        }
        supported = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
        bpy.ops.export_scene.gltf(**{k: v for k, v in desired.items() if k in supported})
        glb_info = {
            "path": str(args.export_glb),
            "size_bytes": args.export_glb.stat().st_size,
        }

    rep = {
        "ok": True,
        "blender_version": bpy.app.version_string,
        "scene_id": scene_data["scene_id"],
        "unique_assets_built": len(proto_blends),
        "instances_placed": len(instanced_nodes),
        "instance_nodes": instanced_nodes,
        "unique_mesh_datablocks": len(shared_mesh_ids),
        "total_mesh_objects": total_mesh_objects,
        "instancing_reuse_ratio": round(total_mesh_objects / max(1, len(shared_mesh_ids)), 2),
        "exported_glb": glb_info,
        "errors": [],
    }
    args.report_json.write_text(json.dumps(rep, ensure_ascii=False, indent=2), encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    raw = list(sys.argv[1:]) if argv is None else list(argv)
    if "--" in raw:
        raw = raw[raw.index("--") + 1 :]

    parser = argparse.ArgumentParser(description="Assemble multi-asset instanced 3D scene from scene.json.")
    parser.add_argument("--inner", action="store_true")
    parser.add_argument("scene_file_pos", nargs="?", type=Path, default=None)
    parser.add_argument("--scene-file", type=Path, default=None)
    parser.add_argument("--export-glb", type=Path, default=None)
    parser.add_argument("--save-blend", type=Path, default=None)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--blender-bin", type=str, default=None)
    parser.add_argument("--contracts-dir", type=Path, default=None)
    parser.add_argument("--scratch-dir", type=Path, default=None)
    parser.add_argument("--report-json", type=Path, default=None)
    args = parser.parse_args(raw)

    if args.inner:
        return _run_inner_assemble(args)

    sf = args.scene_file or args.scene_file_pos
    if sf is None:
        parser.error("scene.json path is required")

    rep = assemble_scene(
        sf,
        export_glb=args.export_glb,
        save_blend=args.save_blend,
        seed=args.seed,
        blender_bin=args.blender_bin,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
