"""Pure-Python binary glTF 2.0 (.glb) budget and semantic-tree verifier.

Parses .glb binary containers directly (zero third-party dependencies) and checks
deliverables against delivery-spec.json and parts.json:
  1. Valid glTF 2.0 binary header & JSON/BIN chunk structure.
  2. File size <= budgets.max_file_size_mb.
  3. Scene-graph instanced triangle count <= budgets.max_triangles.
  4. Draw call count (instanced mesh primitives) <= budgets.max_draw_calls (if set).
  5. Embedded PNG/JPEG texture max dimension <= budgets.max_texture_size.
  6. 100% semantic node completeness & `<section.id> -> <part.id>` hierarchy check.

Pure Python 3.11+ standard library only.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import struct
import sys
from pathlib import Path
from typing import Any

GLB_MAGIC = b"glTF"
CHUNK_TYPE_JSON = 0x4E4F534A
CHUNK_TYPE_BIN = 0x004E4942
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def find_contracts_dir(explicit: Path | None = None) -> Path:
    if explicit is not None:
        return explicit.resolve()
    cur = Path(__file__).resolve()
    for parent in [cur.parent, *cur.parents]:
        cand = parent / "contracts"
        if (cand / "validators" / "validate_delivery_spec.py").is_file():
            return cand
    raise FileNotFoundError("Could not locate contracts/validators directory; pass --contracts-dir explicitly.")


def _load_validator(name: str, file_path: Path) -> Any:
    spec = importlib.util.spec_from_file_location(name, str(file_path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load validator: {file_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_glb(glb_path: Path) -> tuple[dict[str, Any], bytes]:
    """Parse a glTF 2.0 binary (.glb) file into (gltf_json, bin_chunk_bytes)."""
    raw = glb_path.read_bytes()
    if len(raw) < 20:
        raise ValueError("GLB file too small (< 20 bytes)")
    magic, version, total_len = struct.unpack("<4sII", raw[:12])
    if magic != GLB_MAGIC:
        raise ValueError(f"Invalid GLB magic header: {magic!r}")
    if version != 2:
        raise ValueError(f"Unsupported GLB version: {version} (expected 2)")
    if total_len != len(raw):
        raise ValueError(f"GLB header length ({total_len}) != actual file length ({len(raw)})")

    offset = 12
    gltf_json: dict[str, Any] | None = None
    bin_bytes = b""

    while offset + 8 <= total_len:
        chunk_len, chunk_type = struct.unpack("<II", raw[offset : offset + 8])
        offset += 8
        if offset + chunk_len > total_len:
            raise ValueError("GLB chunk length overflows file size")
        chunk_data = raw[offset : offset + chunk_len]
        offset += chunk_len
        if chunk_type == CHUNK_TYPE_JSON and gltf_json is None:
            gltf_json = json.loads(chunk_data.decode("utf-8").rstrip(" \x00"))
        elif chunk_type == CHUNK_TYPE_BIN and not bin_bytes:
            bin_bytes = chunk_data

    if gltf_json is None:
        raise ValueError("GLB missing required JSON chunk")
    return gltf_json, bin_bytes


def _probe_image_dims(img_bytes: bytes) -> tuple[int, int] | None:
    if len(img_bytes) >= 24 and img_bytes.startswith(PNG_SIG) and img_bytes[12:16] == b"IHDR":
        w, h = struct.unpack(">II", img_bytes[16:24])
        return int(w), int(h)
    # Minimal JPEG SOF0/SOF2 probe
    if len(img_bytes) >= 4 and img_bytes[:2] == b"\xff\xd8":
        i = 2
        while i + 4 < len(img_bytes):
            if img_bytes[i] != 0xFF:
                break
            marker = img_bytes[i + 1]
            i += 2
            if marker in (0xD8, 0xD9, 0x01) or (0xD0 <= marker <= 0xD7):
                continue
            if i + 2 > len(img_bytes):
                break
            seg_len = struct.unpack(">H", img_bytes[i : i + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2) and i + 7 <= len(img_bytes):
                h, w = struct.unpack(">HH", img_bytes[i + 3 : i + 7])
                return int(w), int(h)
            i += seg_len
    return None


def _count_primitive_triangles(prim: dict[str, Any], accessors: list[dict[str, Any]]) -> int:
    mode = int(prim.get("mode", 4))
    if "indices" in prim:
        count = int(accessors[prim["indices"]]["count"])
    else:
        pos_idx = prim.get("attributes", {}).get("POSITION")
        if pos_idx is None:
            return 0
        count = int(accessors[pos_idx]["count"])
    if mode == 4:  # TRIANGLES
        return count // 3
    if mode in (5, 6):  # TRIANGLE_STRIP / TRIANGLE_FAN
        return max(count - 2, 0)
    return 0


def _collect_scene_metrics(gltf: dict[str, Any], bin_bytes: bytes) -> dict[str, Any]:
    nodes = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])
    accessors = gltf.get("accessors", [])
    scenes = gltf.get("scenes", [])
    default_scene_idx = int(gltf.get("scene", 0)) if scenes else -1

    parent_of: dict[int, int] = {}
    for p_idx, node in enumerate(nodes):
        for c_idx in node.get("children", []):
            parent_of[int(c_idx)] = p_idx

    if 0 <= default_scene_idx < len(scenes):
        roots = [int(n) for n in scenes[default_scene_idx].get("nodes", [])]
    else:
        roots = [idx for idx in range(len(nodes)) if idx not in parent_of]

    total_tris = 0
    draw_calls = 0
    visited_nodes: set[int] = set()

    def walk(node_idx: int) -> None:
        nonlocal total_tris, draw_calls
        if node_idx in visited_nodes or not (0 <= node_idx < len(nodes)):
            return
        visited_nodes.add(node_idx)
        node = nodes[node_idx]
        if "mesh" in node:
            mesh = meshes[int(node["mesh"])]
            for prim in mesh.get("primitives", []):
                draw_calls += 1
                total_tris += _count_primitive_triangles(prim, accessors)
        for child_idx in node.get("children", []):
            walk(int(child_idx))

    for r in roots:
        walk(r)

    # Embedded image dimension probe
    max_tex_dim = 0
    texture_dims: list[dict[str, Any]] = []
    buffer_views = gltf.get("bufferViews", [])
    for img_idx, img in enumerate(gltf.get("images", [])):
        if "bufferView" in img and bin_bytes:
            bv = buffer_views[int(img["bufferView"])]
            off = int(bv.get("byteOffset", 0))
            ln = int(bv["byteLength"])
            dims = _probe_image_dims(bin_bytes[off : off + ln])
            if dims is not None:
                max_tex_dim = max(max_tex_dim, dims[0], dims[1])
                texture_dims.append({"image_index": img_idx, "name": img.get("name", f"img_{img_idx}"), "dimensions": list(dims)})

    name_to_indices: dict[str, list[int]] = {}
    for idx, node in enumerate(nodes):
        nm = node.get("name")
        if isinstance(nm, str) and nm:
            name_to_indices.setdefault(nm, []).append(idx)

    return {
        "node_count": len(nodes),
        "mesh_count": len(meshes),
        "material_count": len(gltf.get("materials", [])),
        "extensions_used": list(gltf.get("extensionsUsed", [])),
        "total_triangles": total_tris,
        "draw_calls": draw_calls,
        "max_texture_dimension": max_tex_dim,
        "textures": texture_dims,
        "name_to_indices": name_to_indices,
        "parent_of": parent_of,
        "nodes": nodes,
    }


def _node_local_translation(node: dict[str, Any]) -> list[float]:
    if "translation" in node and isinstance(node["translation"], list) and len(node["translation"]) == 3:
        return [float(x) for x in node["translation"]]
    if "matrix" in node and isinstance(node["matrix"], list) and len(node["matrix"]) == 16:
        m = node["matrix"]
        return [float(m[12]), float(m[13]), float(m[14])]
    return [0.0, 0.0, 0.0]


def _node_world_translation(node_idx: int, parent_of: dict[int, int], nodes: list[dict[str, Any]]) -> list[float]:
    acc = [0.0, 0.0, 0.0]
    cur: int | None = node_idx
    seen: set[int] = set()
    while cur is not None and cur not in seen and 0 <= cur < len(nodes):
        seen.add(cur)
        t = _node_local_translation(nodes[cur])
        acc[0] += t[0]
        acc[1] += t[1]
        acc[2] += t[2]
        cur = parent_of.get(cur)
    return acc


def _expected_gltf_pivot(pivot: list[float], up_axis: str) -> list[float]:
    px, py, pz = float(pivot[0]), float(pivot[1]), float(pivot[2])
    if up_axis == "+Z":
        return [px, pz, -py]
    return [px, py, pz]


def _has_ancestor_named(node_idx: int, target_name: str, parent_of: dict[int, int], nodes: list[dict[str, Any]]) -> bool:
    cur = parent_of.get(node_idx)
    seen: set[int] = set()
    while cur is not None and cur not in seen:
        seen.add(cur)
        if nodes[cur].get("name") == target_name:
            return True
        cur = parent_of.get(cur)
    return False


def verify_glb_against_spec(
    spec_file: Path,
    *,
    glb_override: Path | None = None,
    parts_override: Path | None = None,
    workspace_root: Path | None = None,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Verify an exported .glb file against delivery-spec.json budgets and parts.json semantic tree."""
    spec_file = spec_file.resolve()
    if not spec_file.is_file():
        return {"ok": False, "errors": [{"code": "SPEC_FILE_NOT_FOUND", "path": str(spec_file), "message": "delivery-spec.json not found"}]}

    base_root = (workspace_root or spec_file.parent).resolve()
    spec_data = json.loads(spec_file.read_text(encoding="utf-8"))

    parts_path = parts_override.resolve() if parts_override else (base_root / spec_data.get("parts_spec_path", "")).resolve()
    if not parts_path.is_file():
        return {"ok": False, "errors": [{"code": "PARTS_SPEC_NOT_FOUND", "path": str(parts_path), "message": "parts.json not found"}]}
    parts_data = json.loads(parts_path.read_text(encoding="utf-8"))

    cdir = find_contracts_dir(contracts_dir)
    val_delivery = _load_validator("specbuilder_vgb_val_delivery", cdir / "validators" / "validate_delivery_spec.py")
    d_issues, _ = val_delivery.validate_delivery_spec_data(spec_data, parts_data=parts_data)
    if d_issues:
        return {
            "ok": False,
            "stage": "delivery_spec_contract_check",
            "errors": [{"code": i.code, "path": i.path, "message": i.message} for i in d_issues],
        }

    glb_path = glb_override.resolve() if glb_override else (base_root / spec_data["output_path"]).resolve()
    if not glb_path.is_file():
        return {"ok": False, "errors": [{"code": "GLB_NOT_FOUND", "path": str(glb_path), "message": f"GLB file not found: {glb_path}"}]}

    try:
        gltf_json, bin_bytes = parse_glb(glb_path)
    except Exception as exc:
        return {"ok": False, "errors": [{"code": "INVALID_GLB_HEADER", "path": str(glb_path), "message": str(exc)}]}

    metrics = _collect_scene_metrics(gltf_json, bin_bytes)
    size_bytes = glb_path.stat().st_size
    size_mb = size_bytes / (1024.0 * 1024.0)
    budgets = spec_data["budgets"]
    errors: list[dict[str, Any]] = []

    if size_mb > float(budgets["max_file_size_mb"]):
        errors.append(
            {
                "code": "FILE_SIZE_EXCEEDED",
                "actual_mb": round(size_mb, 4),
                "max_mb": budgets["max_file_size_mb"],
                "message": f"GLB size ({size_mb:.4f} MB) exceeds max_file_size_mb ({budgets['max_file_size_mb']})",
            }
        )

    if metrics["total_triangles"] > int(budgets["max_triangles"]):
        errors.append(
            {
                "code": "TRIANGLE_BUDGET_EXCEEDED",
                "actual_triangles": metrics["total_triangles"],
                "max_triangles": budgets["max_triangles"],
                "message": f"GLB triangles ({metrics['total_triangles']}) exceeds max_triangles ({budgets['max_triangles']})",
            }
        )

    max_dc = budgets.get("max_draw_calls")
    if max_dc is not None and metrics["draw_calls"] > int(max_dc):
        errors.append(
            {
                "code": "DRAW_CALL_BUDGET_EXCEEDED",
                "actual_draw_calls": metrics["draw_calls"],
                "max_draw_calls": max_dc,
                "message": f"GLB draw calls ({metrics['draw_calls']}) exceeds max_draw_calls ({max_dc})",
            }
        )

    if metrics["max_texture_dimension"] > int(budgets["max_texture_size"]):
        errors.append(
            {
                "code": "TEXTURE_SIZE_EXCEEDED",
                "actual_max_texture_size": metrics["max_texture_dimension"],
                "max_texture_size": budgets["max_texture_size"],
                "message": f"Embedded texture dimension ({metrics['max_texture_dimension']}) exceeds max_texture_size ({budgets['max_texture_size']})",
            }
        )

    # Semantic tree completeness & hierarchy verification
    st = spec_data["semantic_tree"]
    expected_nodes: list[str] = []
    if st["preserve_section_nodes"]:
        expected_nodes.extend(sec["id"] for sec in parts_data.get("sections", []))
    if st["preserve_part_nodes"]:
        for sec in parts_data.get("sections", []):
            expected_nodes.extend(part["id"] for part in sec.get("parts", []))
    for req in st.get("required_node_ids", []):
        if req not in expected_nodes:
            expected_nodes.append(req)

    name_map = metrics["name_to_indices"]
    missing_nodes = [nid for nid in expected_nodes if nid not in name_map]
    completeness = (len(expected_nodes) - len(missing_nodes)) / len(expected_nodes) if expected_nodes else 1.0

    if missing_nodes:
        errors.append(
            {
                "code": "MISSING_SEMANTIC_NODES",
                "missing_nodes": missing_nodes,
                "completeness_ratio": round(completeness, 4),
                "message": f"Missing {len(missing_nodes)} required semantic node(s) in GLB: {missing_nodes}",
            }
        )

    hierarchy_broken: list[dict[str, str]] = []
    if st["preserve_section_nodes"] and st["preserve_part_nodes"]:
        for sec in parts_data.get("sections", []):
            sid = sec["id"]
            if sid not in name_map:
                continue
            for part in sec.get("parts", []):
                pid = part["id"]
                if pid not in name_map:
                    continue
                if not any(_has_ancestor_named(idx, sid, metrics["parent_of"], metrics["nodes"]) for idx in name_map[pid]):
                    hierarchy_broken.append({"section_id": sid, "part_id": pid})

    if hierarchy_broken:
        errors.append(
            {
                "code": "SEMANTIC_HIERARCHY_BROKEN",
                "broken_links": hierarchy_broken,
                "message": f"{len(hierarchy_broken)} part node(s) are not parented under their declared section node",
            }
        )

    # Verify non-zero part pivots match exported glTF node translations (catches zeroed-pivot export regressions)
    pivot_mismatches: list[dict[str, Any]] = []
    pivots_checked = 0
    if st["preserve_part_nodes"]:
        up_axis = str(parts_data.get("coordinate_system", {}).get("up_axis", "+Z"))
        for sec in parts_data.get("sections", []):
            for part in sec.get("parts", []):
                piv = part.get("pivot")
                if not isinstance(piv, list) or len(piv) != 3:
                    continue
                if max(abs(float(x)) for x in piv) <= 1e-4:
                    continue
                pid = part["id"]
                if pid not in name_map:
                    continue
                pivots_checked += 1
                expected_gltf = _expected_gltf_pivot(piv, up_axis)
                tol = max(5e-3, 1e-4 * max(abs(x) for x in expected_gltf))
                matched = False
                best_actual: list[float] | None = None
                best_err = float("inf")
                for nidx in name_map[pid]:
                    actual = _node_world_translation(nidx, metrics["parent_of"], metrics["nodes"])
                    err = max(abs(actual[k] - expected_gltf[k]) for k in range(3))
                    if err < best_err:
                        best_err = err
                        best_actual = actual
                    if err <= tol:
                        matched = True
                        break
                if not matched:
                    pivot_mismatches.append(
                        {
                            "part_id": pid,
                            "declared_pivot": [round(float(x), 6) for x in piv],
                            "expected_gltf_translation": [round(x, 6) for x in expected_gltf],
                            "actual_gltf_translation": [round(x, 6) for x in (best_actual or [0.0, 0.0, 0.0])],
                            "max_axis_error": round(best_err, 6),
                        }
                    )

    if pivot_mismatches:
        errors.append(
            {
                "code": "PIVOT_TRANSLATION_MISMATCH",
                "mismatches": pivot_mismatches,
                "message": f"{len(pivot_mismatches)} articulated/pivoted part node(s) have glTF translation mismatch vs parts.json pivot",
            }
        )

    return {
        "ok": len(errors) == 0,
        "delivery_id": spec_data["delivery_id"],
        "target": spec_data["target"],
        "glb_path": str(glb_path),
        "glb_sha256": _sha256_file(glb_path),
        "metrics": {
            "file_size_bytes": size_bytes,
            "file_size_mb": round(size_mb, 4),
            "total_triangles": metrics["total_triangles"],
            "draw_calls": metrics["draw_calls"],
            "node_count": metrics["node_count"],
            "mesh_count": metrics["mesh_count"],
            "material_count": metrics["material_count"],
            "extensions_used": metrics["extensions_used"],
            "max_texture_dimension": metrics["max_texture_dimension"],
        },
        "budgets": budgets,
        "semantic_tree": {
            "expected_count": len(expected_nodes),
            "found_count": len(expected_nodes) - len(missing_nodes),
            "completeness_ratio": round(completeness, 4),
            "missing_nodes": missing_nodes,
            "hierarchy_broken": hierarchy_broken,
            "pivots_checked": pivots_checked,
            "pivot_mismatches": pivot_mismatches,
        },
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify exported Three.js GLB budgets and parts.json semantic tree completeness.")
    parser.add_argument("spec_file", type=Path, help="Path to delivery-spec.json")
    parser.add_argument("--glb", type=Path, default=None, help="Optional explicit .glb file path override")
    parser.add_argument("--parts-spec", type=Path, default=None, help="Optional explicit parts.json path override")
    parser.add_argument("--workspace-root", type=Path, default=None, help="Base directory for resolving relative paths")
    parser.add_argument("--contracts-dir", type=Path, default=None, help="Optional explicit contracts/ directory")
    args = parser.parse_args(argv)

    report = verify_glb_against_spec(
        args.spec_file,
        glb_override=args.glb,
        parts_override=args.parts_spec,
        workspace_root=args.workspace_root,
        contracts_dir=args.contracts_dir,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
