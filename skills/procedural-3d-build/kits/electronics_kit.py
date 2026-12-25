"""Deterministic headless Blender 5.x parametric primitives kit for consumer electronics & computing hardware.

Zero host-specific paths, zero GUI bpy.ops dependencies, pure bmesh closed manifolds:
  - Superellipse / rounded-rectangle extruded slab & hollow chassis frame
  - Beveled cover glass & display stack with explicit optical PBR properties
  - Stepped camera island & optical lens ring arrays
  - Tactile side buttons, port recesses & explicit pivot-preserving object builder

Copy or import into a project directory so build_bundle.zip remains 100% self-contained.
"""

from __future__ import annotations

import math
from typing import Any

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Vector  # type: ignore


def srgb_hex_to_linear_rgba(hex_color: str) -> tuple[float, float, float, float]:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16) / 255.0, int(h[2:4], 16) / 255.0, int(h[4:6], 16) / 255.0

    def to_lin(c: float) -> float:
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return (to_lin(r), to_lin(g), to_lin(b), 1.0)


def ensure_collection(name: str) -> Any:
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(coll)
    return coll


def build_optical_materials(parts_spec: dict[str, Any]) -> dict[str, Any]:
    """Build Blender 5.x Principled BSDF materials supporting optics (transmission/IOR/coat/emission)."""
    mats: dict[str, Any] = {}
    for m in parts_spec.get("materials", []):
        mid = m["id"]
        mat = bpy.data.materials.new(name=mid)
        if mat.node_tree is None:
            mat.use_nodes = True
        tree = mat.node_tree
        bsdf = next((n for n in tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is None:
            out = next((n for n in tree.nodes if n.type == "OUTPUT_MATERIAL"), None) or tree.nodes.new("ShaderNodeOutputMaterial")
            bsdf = tree.nodes.new("ShaderNodeBsdfPrincipled")
            tree.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        if "base_color_hex" in m:
            bsdf.inputs["Base Color"].default_value = srgb_hex_to_linear_rgba(m["base_color_hex"])
        if "metallic" in m:
            bsdf.inputs["Metallic"].default_value = float(m["metallic"])
        if "roughness" in m:
            bsdf.inputs["Roughness"].default_value = float(m["roughness"])
        if "ior" in m and "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = float(m["ior"])
        if "transmission" in m:
            for key in ("Transmission Weight", "Transmission"):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = float(m["transmission"])
                    break
        if "coat_weight" in m:
            for key in ("Coat Weight", "Clearcoat"):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = float(m["coat_weight"])
                    break
        if "emission_color_hex" in m:
            for key in ("Emission Color", "Emission"):
                if key in bsdf.inputs:
                    bsdf.inputs[key].default_value = srgb_hex_to_linear_rgba(m["emission_color_hex"])
                    break
        if "emission_strength" in m and "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = float(m["emission_strength"])
        if "decal_slot" in m:
            mat["spec_decal_slot"] = str(m["decal_slot"])
        mats[mid] = mat
    return mats


def superellipse_loop_2d(
    half_x: float,
    half_y: float,
    corner_radius: float,
    *,
    corner_segments: int = 8,
    cx: float = 0.0,
    cy: float = 0.0,
) -> list[tuple[float, float]]:
    """Generate a clean counter-clockwise 2D rounded-rectangle perimeter."""
    r = max(1e-4, min(corner_radius, half_x * 0.95, half_y * 0.95))
    ix = half_x - r
    iy = half_y - r
    corners = [
        (cx + ix, cy + iy, 0.0, math.pi * 0.5),
        (cx - ix, cy + iy, math.pi * 0.5, math.pi),
        (cx - ix, cy - iy, math.pi, math.pi * 1.5),
        (cx + ix, cy - iy, math.pi * 1.5, math.pi * 2.0),
    ]
    pts: list[tuple[float, float]] = []
    for ox, oy, a0, a1 in corners:
        for s in range(corner_segments + 1):
            a = a0 + (a1 - a0) * (s / corner_segments)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


def add_beveled_rounded_slab(
    bm: Any,
    *,
    center: tuple[float, float, float],
    size_xyz: tuple[float, float, float],
    corner_radius: float,
    bevel_z: float = 0.0,
    bevel_xy: float = 0.0,
    corner_segments: int = 8,
    mat_index: int = 0,
) -> None:
    """Add a closed manifold rounded-rectangle slab with optional top/bottom chamfered bevels."""
    cx, cy, cz = center
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    bz = max(0.0, min(bevel_z, hz * 0.45))
    bxy = max(0.0, min(bevel_xy, corner_radius * 0.45))

    if bz > 1e-6 and bxy > 1e-6:
        z_levels = [
            (cz - hz, hx - bxy, hy - bxy, max(corner_radius - bxy, 0.2)),
            (cz - hz + bz, hx, hy, corner_radius),
            (cz + hz - bz, hx, hy, corner_radius),
            (cz + hz, hx - bxy, hy - bxy, max(corner_radius - bxy, 0.2)),
        ]
    else:
        z_levels = [
            (cz - hz, hx, hy, corner_radius),
            (cz + hz, hx, hy, corner_radius),
        ]

    rings: list[list[Any]] = []
    for z, rx, ry, cr in z_levels:
        pts = superellipse_loop_2d(rx, ry, cr, corner_segments=corner_segments, cx=cx, cy=cy)
        rings.append([bm.verts.new((px, py, z)) for px, py in pts])

    n = len(rings[0])
    for r_idx in range(len(rings) - 1):
        r0, r1 = rings[r_idx], rings[r_idx + 1]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_index

    # Cap bottom & top with triangle fans to a center vertex (clean convex manifold, zero n-gon artifacts)
    bot_c = bm.verts.new((cx, cy, z_levels[0][0]))
    top_c = bm.verts.new((cx, cy, z_levels[-1][0]))
    r_bot = rings[0]
    r_top = rings[-1]
    for i in range(n):
        j = (i + 1) % n
        fb = bm.faces.new((bot_c, r_bot[j], r_bot[i]))
        fb.material_index = mat_index
        ft = bm.faces.new((top_c, r_top[i], r_top[j]))
        ft.material_index = mat_index


def add_hollow_rounded_frame(
    bm: Any,
    *,
    center: tuple[float, float, float],
    outer_xyz: tuple[float, float, float],
    wall_thickness: float,
    corner_radius: float,
    corner_segments: int = 8,
    mat_index: int = 0,
) -> None:
    """Add a closed watertight hollow rectangular bezel/chassis frame (real open cavity)."""
    cx, cy, cz = center
    hx, hy, hz = outer_xyz[0] * 0.5, outer_xyz[1] * 0.5, outer_xyz[2] * 0.5
    ihx = max(1.0, hx - wall_thickness)
    ihy = max(1.0, hy - wall_thickness)
    icr = max(0.5, corner_radius - wall_thickness)

    out_pts = superellipse_loop_2d(hx, hy, corner_radius, corner_segments=corner_segments, cx=cx, cy=cy)
    in_pts = superellipse_loop_2d(ihx, ihy, icr, corner_segments=corner_segments, cx=cx, cy=cy)
    n = len(out_pts)

    z0, z1 = cz - hz, cz + hz
    ob = [bm.verts.new((x, y, z0)) for x, y in out_pts]
    ot = [bm.verts.new((x, y, z1)) for x, y in out_pts]
    ib = [bm.verts.new((x, y, z0)) for x, y in in_pts]
    it = [bm.verts.new((x, y, z1)) for x, y in in_pts]

    for i in range(n):
        j = (i + 1) % n
        for quad in (
            (ob[i], ob[j], ot[j], ot[i]),  # outer wall
            (it[i], it[j], ib[j], ib[i]),  # inner wall
            (ot[i], ot[j], it[j], it[i]),  # top rim
            (ib[i], ib[j], ob[j], ob[i]),  # bottom rim
        ):
            f = bm.faces.new(quad)
            f.material_index = mat_index


def add_stepped_cylinder(
    bm: Any,
    *,
    center_xy: tuple[float, float],
    z_min: float,
    z_max: float,
    radius_outer: float,
    radius_inner: float = 0.0,
    segments: int = 32,
    mat_index: int = 0,
) -> None:
    """Add a closed Z-aligned solid cylinder or hollow annular ring (e.g. camera lens bezel)."""
    cx, cy = center_xy
    angles = [2.0 * math.pi * i / segments for i in range(segments)]

    if radius_inner <= 1e-6:
        bot = [bm.verts.new((cx + radius_outer * math.cos(a), cy + radius_outer * math.sin(a), z_min)) for a in angles]
        top = [bm.verts.new((cx + radius_outer * math.cos(a), cy + radius_outer * math.sin(a), z_max)) for a in angles]
        bc = bm.verts.new((cx, cy, z_min))
        tc = bm.verts.new((cx, cy, z_max))
        for i in range(segments):
            j = (i + 1) % segments
            for verts in ((bot[i], bot[j], top[j], top[i]), (bc, bot[j], bot[i]), (tc, top[i], top[j])):
                f = bm.faces.new(verts)
                f.material_index = mat_index
    else:
        ob = [bm.verts.new((cx + radius_outer * math.cos(a), cy + radius_outer * math.sin(a), z_min)) for a in angles]
        ot = [bm.verts.new((cx + radius_outer * math.cos(a), cy + radius_outer * math.sin(a), z_max)) for a in angles]
        ib = [bm.verts.new((cx + radius_inner * math.cos(a), cy + radius_inner * math.sin(a), z_min)) for a in angles]
        it = [bm.verts.new((cx + radius_inner * math.cos(a), cy + radius_inner * math.sin(a), z_max)) for a in angles]
        for i in range(segments):
            j = (i + 1) % segments
            for quad in (
                (ob[i], ob[j], ot[j], ot[i]),
                (it[i], it[j], ib[j], ib[i]),
                (ot[i], ot[j], it[j], it[i]),
                (ib[i], ib[j], ob[j], ob[i]),
            ):
                f = bm.faces.new(quad)
                f.material_index = mat_index


def finalize_part_object(
    bm: Any,
    *,
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
) -> Any:
    """Weld, normalize outward normals, apply optional pivot origin, attach materials & metadata."""
    pid = part_spec["id"]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    pivot = part_spec.get("pivot")
    pivot_vec = Vector((float(pivot[0]), float(pivot[1]), float(pivot[2]))) if pivot else Vector((0.0, 0.0, 0.0))
    if pivot is not None:
        for v in bm.verts:
            v.co -= pivot_vec

    me = bpy.data.meshes.new(name=pid)
    bm.to_mesh(me)
    bm.free()

    for poly in me.polygons:
        poly.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(35.0))
    except Exception:
        pass

    slot_ids = [part_spec["material_id"]] + [m for m in part_spec.get("material_slots", []) if m != part_spec["material_id"]]
    for mid in slot_ids:
        if mid in materials:
            me.materials.append(materials[mid])

    obj = bpy.data.objects.new(name=pid, object_data=me)
    obj.location = pivot_vec
    obj["spec_part_id"] = pid
    obj["spec_section_id"] = section_id
    obj["spec_material_id"] = part_spec["material_id"]
    if pivot is not None:
        obj["spec_pivot"] = [float(x) for x in pivot]
    collection.objects.link(obj)
    return obj
