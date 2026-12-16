"""Shared deterministic bmesh helpers for the jet-engine procedural prototype.

Headless Blender 5.x compatible (tested on Blender 5.3.1).
Inspired in part by the bmesh/lathe ergonomics of cth9191/blender-to-web (MIT License),
refactored cleanly for SpecBuilder-3D-Agent's pure-contract architecture.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore


def srgb_hex_to_linear_rgba(hex_color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    vals = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in vals]
    return (lin[0], lin[1], lin[2], alpha)


def ensure_collection(name: str) -> Any:
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    return coll


def build_materials(parts_spec: dict[str, Any]) -> dict[str, Any]:
    materials: dict[str, Any] = {}
    for mat_def in parts_spec.get("materials", []):
        mid = mat_def["id"]
        mat = bpy.data.materials.get(mid)
        if mat is None:
            mat = bpy.data.materials.new(name=mid)
        if mat.node_tree is None:
            mat.use_nodes = True
        tree = mat.node_tree
        bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None)
        if out is None:
            out = tree.nodes.new("ShaderNodeOutputMaterial")
        if bsdf is None:
            bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
            tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        hex_col = mat_def.get("base_color_hex", "#808080")
        bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(hex_col)
        bsdf.inputs["Metallic"].default_value = float(mat_def.get("metallic", 0.5))
        bsdf.inputs["Roughness"].default_value = float(mat_def.get("roughness", 0.45))
        materials[mid] = mat
    return materials


def add_lathe_x(
    bm: Any,
    profile: list[tuple[float, float]],
    *,
    segments: int = 32,
    closed: bool = True,
    center_yz: tuple[float, float] = (0.0, 0.0),
) -> None:
    """Revolve a 2D (x, radius) profile around an axis parallel to +X."""
    cy, cz = center_yz
    rings: list[list[Any]] = []
    for x, r in profile:
        if r <= 1e-9:
            rings.append([bm.verts.new((x, cy, cz))])
        else:
            ring = []
            for i in range(segments):
                ang = math.tau * i / segments
                ring.append(bm.verts.new((x, cy + r * math.cos(ang), cz + r * math.sin(ang))))
            rings.append(ring)

    pairs = list(zip(rings, rings[1:]))
    if closed and len(rings) >= 3:
        pairs.append((rings[-1], rings[0]))

    for r_a, r_b in pairs:
        if len(r_a) == 1 and len(r_b) == 1:
            continue
        for i in range(segments):
            j = (i + 1) % segments
            if len(r_a) == 1:
                bm.faces.new((r_a[0], r_b[i], r_b[j]))
            elif len(r_b) == 1:
                bm.faces.new((r_a[i], r_b[0], r_a[j]))
            else:
                bm.faces.new((r_a[i], r_b[i], r_b[j], r_a[j]))


def add_box(bm: Any, center: tuple[float, float, float], size: tuple[float, float, float]) -> None:
    """Append an axis-aligned closed box to an existing bmesh."""
    sx, sy, sz = size
    cx, cy, cz = center
    mat = Matrix.Translation((cx, cy, cz)) @ Matrix.Diagonal((sx, sy, sz, 1.0))
    bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def add_radial_box_array_x(
    bm: Any,
    *,
    x_center: float,
    x_len: float,
    r_inner: float,
    r_outer: float,
    thickness: float,
    count: int,
    phase_deg: float = 0.0,
) -> None:
    """Append `count` closed radial blade/fin boxes evenly spaced around the +X axis."""
    radial_len = r_outer - r_inner
    r_mid = 0.5 * (r_inner + r_outer)
    for idx in range(count):
        ang = math.radians(phase_deg + 360.0 * idx / count)
        rot = Matrix.Rotation(ang, 4, "X")
        world_pos = Matrix.Translation((x_center, 0.0, 0.0)) @ rot @ Vector((0.0, r_mid, 0.0))
        mat = Matrix.Translation(world_pos) @ rot @ Matrix.Diagonal((x_len, radial_len, thickness, 1.0))
        bmesh.ops.create_cube(bm, size=1.0, matrix=mat)


def finalize_part(
    bm: Any,
    *,
    part_def: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
    smooth: bool = True,
) -> Any:
    """Weld seam vertices, ensure outward normals, create semantic Mesh Object."""
    part_id = part_def["id"]
    material_id = part_def["material_id"]

    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    mesh = bpy.data.meshes.new(name=part_id)
    bm.to_mesh(mesh)
    bm.free()

    if smooth:
        for poly in mesh.polygons:
            poly.use_smooth = True
        try:
            mesh.set_sharp_from_angle(angle=math.radians(35.0))
        except Exception:
            pass

    obj = bpy.data.objects.new(name=part_id, object_data=mesh)
    collection.objects.link(obj)
    mat = materials.get(material_id)
    if mat is not None:
        mesh.materials.append(mat)

    obj["spec_part_id"] = part_id
    obj["spec_section_id"] = section_id
    obj["spec_material_id"] = material_id
    return obj
