"""Self-contained deterministic electronics primitives kit for examples/smartphone-flagship."""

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


def build_materials(parts_spec: dict[str, Any]) -> dict[str, Any]:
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


def rounded_rect_loop(
    half_x: float,
    half_y: float,
    corner_r: float,
    *,
    segs: int = 8,
    cx: float = 0.0,
    cy: float = 0.0,
) -> list[tuple[float, float]]:
    r = max(0.1, min(corner_r, half_x * 0.92, half_y * 0.92))
    ix, iy = half_x - r, half_y - r
    corners = [
        (cx + ix, cy + iy, 0.0, math.pi * 0.5),
        (cx - ix, cy + iy, math.pi * 0.5, math.pi),
        (cx - ix, cy - iy, math.pi, math.pi * 1.5),
        (cx + ix, cy - iy, math.pi * 1.5, math.pi * 2.0),
    ]
    pts: list[tuple[float, float]] = []
    for ox, oy, a0, a1 in corners:
        for s in range(segs + 1):
            a = a0 + (a1 - a0) * (s / segs)
            pts.append((ox + r * math.cos(a), oy + r * math.sin(a)))
    return pts


def add_rounded_slab(
    bm: Any,
    *,
    center: tuple[float, float, float],
    size_xyz: tuple[float, float, float],
    corner_r: float,
    bevel_z: float = 0.0,
    bevel_xy: float = 0.0,
    segs: int = 8,
    mat_idx: int = 0,
) -> None:
    cx, cy, cz = center
    hx, hy, hz = size_xyz[0] * 0.5, size_xyz[1] * 0.5, size_xyz[2] * 0.5
    if bevel_z > 1e-4 and bevel_xy > 1e-4:
        levels = [
            (cz - hz, hx - bevel_xy, hy - bevel_xy, max(corner_r - bevel_xy, 0.3)),
            (cz - hz + bevel_z, hx, hy, corner_r),
            (cz + hz - bevel_z, hx, hy, corner_r),
            (cz + hz, hx - bevel_xy, hy - bevel_xy, max(corner_r - bevel_xy, 0.3)),
        ]
    else:
        levels = [(cz - hz, hx, hy, corner_r), (cz + hz, hx, hy, corner_r)]

    rings = [[bm.verts.new((px, py, z)) for px, py in rounded_rect_loop(rx, ry, cr, segs=segs, cx=cx, cy=cy)] for z, rx, ry, cr in levels]
    n = len(rings[0])
    for r_i in range(len(rings) - 1):
        r0, r1 = rings[r_i], rings[r_i + 1]
        for i in range(n):
            j = (i + 1) % n
            f = bm.faces.new((r0[i], r0[j], r1[j], r1[i]))
            f.material_index = mat_idx

    bc = bm.verts.new((cx, cy, levels[0][0]))
    tc = bm.verts.new((cx, cy, levels[-1][0]))
    for i in range(n):
        j = (i + 1) % n
        fb = bm.faces.new((bc, rings[0][j], rings[0][i]))
        fb.material_index = mat_idx
        ft = bm.faces.new((tc, rings[-1][i], rings[-1][j]))
        ft.material_index = mat_idx


def add_hollow_frame(
    bm: Any,
    *,
    center: tuple[float, float, float],
    outer_xyz: tuple[float, float, float],
    wall: float,
    corner_r: float,
    segs: int = 8,
    mat_idx: int = 0,
) -> None:
    cx, cy, cz = center
    hx, hy, hz = outer_xyz[0] * 0.5, outer_xyz[1] * 0.5, outer_xyz[2] * 0.5
    out_pts = rounded_rect_loop(hx, hy, corner_r, segs=segs, cx=cx, cy=cy)
    in_pts = rounded_rect_loop(hx - wall, hy - wall, max(0.5, corner_r - wall), segs=segs, cx=cx, cy=cy)
    n = len(out_pts)
    z0, z1 = cz - hz, cz + hz
    ob = [bm.verts.new((x, y, z0)) for x, y in out_pts]
    ot = [bm.verts.new((x, y, z1)) for x, y in out_pts]
    ib = [bm.verts.new((x, y, z0)) for x, y in in_pts]
    it = [bm.verts.new((x, y, z1)) for x, y in in_pts]
    for i in range(n):
        j = (i + 1) % n
        for quad in ((ob[i], ob[j], ot[j], ot[i]), (it[i], it[j], ib[j], ib[i]), (ot[i], ot[j], it[j], it[i]), (ib[i], ib[j], ob[j], ob[i])):
            f = bm.faces.new(quad)
            f.material_index = mat_idx


def add_z_cylinder(
    bm: Any,
    *,
    cx: float,
    cy: float,
    z0: float,
    z1: float,
    r_out: float,
    r_in: float = 0.0,
    segs: int = 28,
    mat_idx: int = 0,
) -> None:
    ang = [2.0 * math.pi * i / segs for i in range(segs)]
    if r_in <= 1e-6:
        bot = [bm.verts.new((cx + r_out * math.cos(a), cy + r_out * math.sin(a), z0)) for a in ang]
        top = [bm.verts.new((cx + r_out * math.cos(a), cy + r_out * math.sin(a), z1)) for a in ang]
        bc = bm.verts.new((cx, cy, z0))
        tc = bm.verts.new((cx, cy, z1))
        for i in range(segs):
            j = (i + 1) % segs
            for vs in ((bot[i], bot[j], top[j], top[i]), (bc, bot[j], bot[i]), (tc, top[i], top[j])):
                f = bm.faces.new(vs)
                f.material_index = mat_idx
    else:
        ob = [bm.verts.new((cx + r_out * math.cos(a), cy + r_out * math.sin(a), z0)) for a in ang]
        ot = [bm.verts.new((cx + r_out * math.cos(a), cy + r_out * math.sin(a), z1)) for a in ang]
        ib = [bm.verts.new((cx + r_in * math.cos(a), cy + r_in * math.sin(a), z0)) for a in ang]
        it = [bm.verts.new((cx + r_in * math.cos(a), cy + r_in * math.sin(a), z1)) for a in ang]
        for i in range(segs):
            j = (i + 1) % segs
            for quad in ((ob[i], ob[j], ot[j], ot[i]), (it[i], it[j], ib[j], ib[i]), (ot[i], ot[j], it[j], it[i]), (ib[i], ib[j], ob[j], ob[i])):
                f = bm.faces.new(quad)
                f.material_index = mat_idx


def finalize_part(
    bm: Any,
    *,
    part_spec: dict[str, Any],
    section_id: str,
    collection: Any,
    materials: dict[str, Any],
) -> Any:
    pid = part_spec["id"]
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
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
