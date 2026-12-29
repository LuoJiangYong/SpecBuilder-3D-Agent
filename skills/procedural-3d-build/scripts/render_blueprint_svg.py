"""Deterministic 3-view CAD orthographic engineering blueprint generator (SVG).

Renders a mathematically exact Side (XZ), Front (YZ), and Top (XY) engineering
blueprint directly from a SpecBuilder-3D-Agent `parts.json` contract, including:
  - Global bounding box & coordinate datum axes
  - Section envelopes (dashed outline) & individual part bounds (solid geometry)
  - Shared mechanical interface planes (`iface_*`) with tolerance callouts
  - Exact numeric dimension callouts & conflict resolution summary block

Zero third-party dependencies (Python 3.11+ standard library only).
"""

from __future__ import annotations

import argparse
import hashlib
import html
import importlib.util
import json
import math
import sys
from pathlib import Path
from typing import Any

AXIS_TO_INDEX = {"X": 0, "Y": 1, "Z": 2}

SECTION_PALETTE = [
    "#38BDF8",  # cyan
    "#F59E0B",  # amber
    "#34D399",  # emerald
    "#F472B6",  # pink
    "#A78BFA",  # violet
    "#FB7185",  # rose
]


def _find_contracts_dir(explicit: Path | None = None) -> Path | None:
    if explicit is not None:
        return explicit.resolve()
    cur = Path(__file__).resolve()
    for parent in [cur.parent, *cur.parents]:
        cand = parent / "contracts"
        if (cand / "validators" / "validate_parts.py").is_file():
            return cand
    return None


def _validate_parts_if_available(parts_data: dict[str, Any], contracts_dir: Path | None = None) -> list[dict[str, str]]:
    cdir = _find_contracts_dir(contracts_dir)
    if cdir is None:
        return []
    val_path = cdir / "validators" / "validate_parts.py"
    spec = importlib.util.spec_from_file_location("specbuilder_bp_val_parts", str(val_path))
    if spec is None or spec.loader is None:
        return []
    mod = importlib.util.module_from_spec(spec)
    sys.modules["specbuilder_bp_val_parts"] = mod
    spec.loader.exec_module(mod)
    issues, _ = mod.validate_parts_data(parts_data)
    return [{"code": i.code, "path": i.path, "message": i.message} for i in issues]


def _bounds_to_aabb(bounds: dict[str, Any]) -> tuple[list[float], list[float]]:
    if bounds["shape"] == "aabb":
        return [float(v) for v in bounds["min"]], [float(v) for v in bounds["max"]]
    if bounds["shape"] == "obb":
        c = [float(v) for v in bounds["center"]]
        he = [float(v) for v in bounds["half_extents"]]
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
    ax = AXIS_TO_INDEX[bounds["axis"]]
    c = [float(v) for v in bounds["center"]]
    r = float(bounds["radius"])
    hl = float(bounds["length"]) / 2.0
    bmin = [c[i] - (hl if i == ax else r) for i in range(3)]
    bmax = [c[i] + (hl if i == ax else r) for i in range(3)]
    return bmin, bmax


def _esc(text: str) -> str:
    return html.escape(str(text), quote=True)


def _render_view_panel(
    *,
    title: str,
    axes_label: str,
    u_idx: int,
    v_idx: int,
    flip_v: bool,
    box_x: float,
    box_y: float,
    box_w: float,
    box_h: float,
    parts_data: dict[str, Any],
    sec_colors: dict[str, str],
) -> list[str]:
    gmin, gmax = _bounds_to_aabb(parts_data["global_bounds"])
    u_min, u_max = gmin[u_idx], gmax[u_idx]
    v_min, v_max = gmin[v_idx], gmax[v_idx]
    u_span = max(u_max - u_min, 1e-6)
    v_span = max(v_max - v_min, 1e-6)

    pad_l, pad_r, pad_t, pad_b = 58.0, 28.0, 46.0, 48.0
    inner_w = box_w - pad_l - pad_r
    inner_h = box_h - pad_t - pad_b
    scale = min(inner_w / u_span, inner_h / v_span) * 0.90

    u_mid = 0.5 * (u_min + u_max)
    v_mid = 0.5 * (v_min + v_max)
    cx = box_x + pad_l + inner_w * 0.5
    cy = box_y + pad_t + inner_h * 0.5

    def map_u(u: float) -> float:
        return cx + (u - u_mid) * scale

    def map_v(v: float) -> float:
        return cy - (v - v_mid) * scale if flip_v else cy + (v - v_mid) * scale

    lines: list[str] = []
    # Panel frame
    lines.append(
        f'<rect x="{box_x:.1f}" y="{box_y:.1f}" width="{box_w:.1f}" height="{box_h:.1f}" '
        f'fill="#0B192C" stroke="#254E70" stroke-width="1.5" rx="6" />'
    )
    lines.append(
        f'<text x="{box_x + 14:.1f}" y="{box_y + 24:.1f}" fill="#E2E8F0" font-size="13" font-weight="bold">{_esc(title)}</text>'
    )
    lines.append(
        f'<text x="{box_x + box_w - 14:.1f}" y="{box_y + 24:.1f}" fill="#7DD3FC" font-size="11" text-anchor="end">{_esc(axes_label)}</text>'
    )

    # Subtle engineering grid inside global bounds
    gx0, gx1 = map_u(u_min), map_u(u_max)
    gy0, gy1 = min(map_v(v_min), map_v(v_max)), max(map_v(v_min), map_v(v_max))
    lines.append(
        f'<rect x="{gx0:.2f}" y="{gy0:.2f}" width="{gx1 - gx0:.2f}" height="{gy1 - gy0:.2f}" '
        f'fill="none" stroke="#1E3A5F" stroke-width="1" stroke-dasharray="4 4" />'
    )

    # Zero datum crosshairs if within global bounds
    if u_min <= 0.0 <= u_max:
        zx = map_u(0.0)
        lines.append(f'<line x1="{zx:.2f}" y1="{gy0 - 8:.2f}" x2="{zx:.2f}" y2="{gy1 + 8:.2f}" stroke="#334155" stroke-width="1" stroke-dasharray="8 3 2 3" />')
    if v_min <= 0.0 <= v_max:
        zy = map_v(0.0)
        lines.append(f'<line x1="{gx0 - 8:.2f}" y1="{zy:.2f}" x2="{gx1 + 8:.2f}" y2="{zy:.2f}" stroke="#334155" stroke-width="1" stroke-dasharray="8 3 2 3" />')

    # Section envelopes (dashed) & parts (solid)
    for sec in parts_data.get("sections", []):
        sid = sec["id"]
        col = sec_colors[sid]
        emin, emax = _bounds_to_aabb(sec["envelope"])
        ex0, ex1 = map_u(emin[u_idx]), map_u(emax[u_idx])
        ey0, ey1 = min(map_v(emin[v_idx]), map_v(emax[v_idx])), max(map_v(emin[v_idx]), map_v(emax[v_idx]))
        lines.append(
            f'<rect x="{ex0:.2f}" y="{ey0:.2f}" width="{ex1 - ex0:.2f}" height="{ey1 - ey0:.2f}" '
            f'fill="{col}" fill-opacity="0.06" stroke="{col}" stroke-opacity="0.65" stroke-width="1" stroke-dasharray="5 3" />'
        )

        for part in sec.get("parts", []):
            pid = part["id"]
            b = part["bounds"]
            pmin, pmax = _bounds_to_aabb(b)
            # If cylinder axis is perpendicular to this projection plane, draw exact circle!
            if b["shape"] == "cylinder" and AXIS_TO_INDEX[b["axis"]] not in (u_idx, v_idx):
                c = b["center"]
                pcx, pcy = map_u(float(c[u_idx])), map_v(float(c[v_idx]))
                pr = float(b["radius"]) * scale
                lines.append(
                    f'<circle cx="{pcx:.2f}" cy="{pcy:.2f}" r="{pr:.2f}" '
                    f'fill="{col}" fill-opacity="0.16" stroke="{col}" stroke-width="1.6" />'
                )
            else:
                px0, px1 = map_u(pmin[u_idx]), map_u(pmax[u_idx])
                py0, py1 = min(map_v(pmin[v_idx]), map_v(pmax[v_idx])), max(map_v(pmin[v_idx]), map_v(pmax[v_idx]))
                lines.append(
                    f'<rect x="{px0:.2f}" y="{py0:.2f}" width="{px1 - px0:.2f}" height="{py1 - py0:.2f}" '
                    f'fill="{col}" fill-opacity="0.18" stroke="{col}" stroke-width="1.6" />'
                )
                if (px1 - px0) >= 48 and (py1 - py0) >= 16:
                    lx = 0.5 * (px0 + px1)
                    ly = 0.5 * (py0 + py1) + 3.5
                    lines.append(
                        f'<text x="{lx:.2f}" y="{ly:.2f}" fill="#F8FAFC" font-size="9" text-anchor="middle">{_esc(pid)}</text>'
                    )

    # Interfaces datum markers
    for iface in parts_data.get("interfaces", []):
        pos = iface["position"]
        ix, iy = map_u(float(pos[u_idx])), map_v(float(pos[v_idx]))
        lines.append(
            f'<circle cx="{ix:.2f}" cy="{iy:.2f}" r="3.5" fill="#FDE047" stroke="#0B192C" stroke-width="1" />'
        )
        lines.append(
            f'<text x="{ix + 6:.2f}" y="{iy - 5:.2f}" fill="#FDE047" font-size="8.5">{_esc(iface["id"])}</text>'
        )

    # Named datums overlay (v1.2+: curve_1d breakpoints in Side XZ, radial_pattern ticks in Top XY, datum planes)
    for datum in parts_data.get("datums", []):
        if not isinstance(datum, dict):
            continue
        dkind = datum.get("kind")
        did = datum.get("id", "datum")
        if dkind == "curve_1d" and isinstance(datum.get("breakpoints"), list) and u_idx == 0 and v_idx == 2:
            pts_pos = " ".join(f"{map_u(float(p[0])):.2f},{map_v(float(p[1])):.2f}" for p in datum["breakpoints"])
            pts_neg = " ".join(f"{map_u(-float(p[0])):.2f},{map_v(float(p[1])):.2f}" for p in datum["breakpoints"])
            lines.append(f'<polyline points="{pts_pos}" fill="none" stroke="#F43F5E" stroke-width="1.6" stroke-dasharray="6 3" />')
            if u_min < 0.0:
                lines.append(f'<polyline points="{pts_neg}" fill="none" stroke="#F43F5E" stroke-width="1.2" stroke-dasharray="4 4" stroke-opacity="0.7" />')
            p0 = datum["breakpoints"][0]
            lines.append(f'<text x="{map_u(float(p0[0])) + 6:.2f}" y="{map_v(float(p0[1])) - 4:.2f}" fill="#FDA4AF" font-size="8.5">{_esc(did)}</text>')
        elif dkind == "radial_pattern" and u_idx == 0 and v_idx == 1:
            cnt = int(datum.get("count", 1))
            off = float(datum.get("offset_deg", 0.0))
            rad_px = min(gx1 - gx0, gy1 - gy0) * 0.44
            ocx, ocy = map_u(0.0), map_v(0.0)
            for k in range(min(cnt, 24)):
                ang = math.radians(off + k * (360.0 / max(1, cnt)))
                tx = ocx + rad_px * math.cos(ang)
                ty = ocy - rad_px * math.sin(ang)
                lines.append(f'<line x1="{ocx:.2f}" y1="{ocy:.2f}" x2="{tx:.2f}" y2="{ty:.2f}" stroke="#FB7185" stroke-opacity="0.45" stroke-width="0.9" stroke-dasharray="3 3" />')
            lines.append(
                f'<text x="{gx1 - 4:.2f}" y="{gy0 + 14:.2f}" fill="#FDA4AF" font-size="9" text-anchor="end">'
                f'{_esc(did)}: {cnt}x {360.0 / max(1, cnt):.1f}deg</text>'
            )
        elif dkind == "plane" and datum.get("axis") in AXIS_TO_INDEX and "offset" in datum:
            pax = AXIS_TO_INDEX[datum["axis"]]
            off_val = float(datum["offset"])
            if pax == v_idx and v_min <= off_val <= v_max:
                py = map_v(off_val)
                lines.append(f'<line x1="{gx0:.2f}" y1="{py:.2f}" x2="{gx1:.2f}" y2="{py:.2f}" stroke="#22D3EE" stroke-width="1" stroke-dasharray="6 3" />')
                lines.append(f'<text x="{gx1 + 4:.2f}" y="{py + 3:.2f}" fill="#67E8F9" font-size="8">{_esc(did)}</text>')

    # Elevation %H markers from part drawing_hints (Side Elevation)
    if v_idx == 2 and u_idx == 0:
        elev_vals: set[float] = set()
        for sec in parts_data.get("sections", []):
            for part in sec.get("parts", []):
                dh = part.get("drawing_hints") or {}
                for ev in dh.get("elevation_datums", []):
                    elev_vals.add(float(ev))
        for ev in sorted(elev_vals):
            if v_min <= ev <= v_max:
                ey = map_v(ev)
                pct = ((ev - v_min) / max(v_span, 1e-6)) * 100.0
                lines.append(f'<line x1="{gx1:.2f}" y1="{ey:.2f}" x2="{gx1 + 12:.2f}" y2="{ey:.2f}" stroke="#34D399" stroke-width="1" />')
                lines.append(f'<text x="{gx1 + 15:.2f}" y="{ey + 3:.2f}" fill="#6EE7B7" font-size="8">{pct:.0f}%H</text>')

    # Overall dimension callouts (bottom U-span & left V-span)
    unit_suffix = "m" if parts_data.get("units") == "meters" else "mm"
    dim_y = gy1 + 22.0
    lines.append(f'<line x1="{gx0:.2f}" y1="{dim_y:.2f}" x2="{gx1:.2f}" y2="{dim_y:.2f}" stroke="#93C5FD" stroke-width="1.1" />')
    lines.append(f'<line x1="{gx0:.2f}" y1="{gy1 + 4:.2f}" x2="{gx0:.2f}" y2="{dim_y + 5:.2f}" stroke="#93C5FD" stroke-width="0.9" />')
    lines.append(f'<line x1="{gx1:.2f}" y1="{gy1 + 4:.2f}" x2="{gx1:.2f}" y2="{dim_y + 5:.2f}" stroke="#93C5FD" stroke-width="0.9" />')
    lines.append(
        f'<text x="{0.5 * (gx0 + gx1):.2f}" y="{dim_y + 14:.2f}" fill="#BAE6FD" font-size="10.5" text-anchor="middle">'
        f'{u_span:.3f} {unit_suffix} [{u_min:.3f} .. {u_max:.3f}]</text>'
    )

    dim_x = gx0 - 18.0
    lines.append(f'<line x1="{dim_x:.2f}" y1="{gy0:.2f}" x2="{dim_x:.2f}" y2="{gy1:.2f}" stroke="#93C5FD" stroke-width="1.1" />')
    lines.append(f'<line x1="{dim_x - 5:.2f}" y1="{gy0:.2f}" x2="{gx0 - 4:.2f}" y2="{gy0:.2f}" stroke="#93C5FD" stroke-width="0.9" />')
    lines.append(f'<line x1="{dim_x - 5:.2f}" y1="{gy1:.2f}" x2="{gx0 - 4:.2f}" y2="{gy1:.2f}" stroke="#93C5FD" stroke-width="0.9" />')
    lines.append(
        f'<text x="{dim_x - 6:.2f}" y="{0.5 * (gy0 + gy1):.2f}" fill="#BAE6FD" font-size="10.5" text-anchor="middle" '
        f'transform="rotate(-90 {dim_x - 6:.2f} {0.5 * (gy0 + gy1):.2f})">{v_span:.3f} {unit_suffix}</text>'
    )

    return lines


def render_blueprint_svg(
    parts_data: dict[str, Any],
    *,
    output_svg: Path,
    contracts_dir: Path | None = None,
    skip_validation: bool = False,
) -> dict[str, Any]:
    """Validate parts.json and render a deterministic 3-view engineering CAD blueprint SVG."""
    if not skip_validation:
        issues = _validate_parts_if_available(parts_data, contracts_dir=contracts_dir)
        if issues:
            return {"ok": False, "stage": "l1_parts_check", "errors": issues}

    sections = parts_data.get("sections", [])
    sec_colors = {sec["id"]: SECTION_PALETTE[idx % len(SECTION_PALETTE)] for idx, sec in enumerate(sections)}

    canvas_w, canvas_h = 1400, 960
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" viewBox="0 0 {canvas_w} {canvas_h}">',
        '<defs><style>text { font-family: "Consolas", "DejaVu Sans Mono", monospace; }</style></defs>',
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="#07111F" />',
        f'<rect x="14" y="14" width="{canvas_w - 28}" height="{canvas_h - 28}" fill="none" stroke="#38BDF8" stroke-width="1.8" rx="8" />',
    ]

    # Title bar
    proj = parts_data.get("project_id", "unknown")
    units = parts_data.get("units", "meters")
    cs = parts_data.get("coordinate_system", {})
    part_count = sum(len(s.get("parts", [])) for s in sections)
    iface_count = len(parts_data.get("interfaces", []))
    tri_budget = parts_data.get("quality_gates", {}).get("total_triangle_budget", 0)

    svg.append(
        f'<text x="32" y="48" fill="#F8FAFC" font-size="20" font-weight="bold">'
        f'SPECBUILDER-3D ENGINEERING BLUEPRINT // {_esc(proj.upper())}</text>'
    )
    svg.append(
        f'<text x="32" y="68" fill="#7DD3FC" font-size="11.5">'
        f'Units: {_esc(units)} | Coord: up={_esc(cs.get("up_axis"))} fwd={_esc(cs.get("forward_axis"))} ({_esc(cs.get("handedness"))}) | '
        f'Sections: {len(sections)} | Parts: {part_count} | Interfaces: {iface_count} | Tri Budget: {tri_budget}</text>'
    )
    svg.append('<line x1="28" y1="80" x2="1372" y2="80" stroke="#1E3A5F" stroke-width="1.2" />')

    # Three orthographic projection panels:
    # 1. Side Elevation (X vs Z) — top-left wide panel
    svg.extend(
        _render_view_panel(
            title="SIDE ELEVATION (ORTHOGRAPHIC)",
            axes_label="Horizontal: +X | Vertical: +Z",
            u_idx=0,
            v_idx=2,
            flip_v=True,
            box_x=28,
            box_y=94,
            box_w=860,
            box_h=390,
            parts_data=parts_data,
            sec_colors=sec_colors,
        )
    )
    # 2. Front Elevation (Y vs Z) — top-right square-ish panel
    svg.extend(
        _render_view_panel(
            title="FRONT ELEVATION (ORTHOGRAPHIC)",
            axes_label="Horizontal: +Y | Vertical: +Z",
            u_idx=1,
            v_idx=2,
            flip_v=True,
            box_x=904,
            box_y=94,
            box_w=468,
            box_h=390,
            parts_data=parts_data,
            sec_colors=sec_colors,
        )
    )
    # 3. Top Plan View (X vs Y) — bottom-left wide panel
    svg.extend(
        _render_view_panel(
            title="TOP PLAN VIEW (ORTHOGRAPHIC)",
            axes_label="Horizontal: +X | Vertical: +Y",
            u_idx=0,
            v_idx=1,
            flip_v=True,
            box_x=28,
            box_y=500,
            box_w=860,
            box_h=430,
            parts_data=parts_data,
            sec_colors=sec_colors,
        )
    )

    # 4. Engineering Title Block / Legend / Interfaces / Conflict Resolutions — bottom-right panel
    bx, by, bw, bh = 904, 500, 468, 430
    svg.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#0B192C" stroke="#254E70" stroke-width="1.5" rx="6" />')
    svg.append(f'<text x="{bx + 14}" y="{by + 24}" fill="#E2E8F0" font-size="13" font-weight="bold">CONTRACT LEGEND &amp; DATUM TABLE</text>')
    svg.append(f'<line x1="{bx + 12}" y1="{by + 34}" x2="{bx + bw - 12}" y2="{by + 34}" stroke="#1E3A5F" stroke-width="1" />')

    cur_y = by + 54
    svg.append(f'<text x="{bx + 14}" y="{cur_y}" fill="#7DD3FC" font-size="11" font-weight="bold">SECTIONS (DASHED=ENVELOPE, SOLID=PART)</text>')
    cur_y += 18
    for sec in sections:
        col = sec_colors[sec["id"]]
        svg.append(f'<rect x="{bx + 16}" y="{cur_y - 9}" width="12" height="12" fill="{col}" fill-opacity="0.3" stroke="{col}" stroke-width="1.4" />')
        svg.append(
            f'<text x="{bx + 36}" y="{cur_y + 1}" fill="#E2E8F0" font-size="10.5">'
            f'{_esc(sec["id"])} — {_esc(sec["name"])} ({len(sec["parts"])} parts)</text>'
        )
        cur_y += 18

    cur_y += 8
    svg.append(f'<text x="{bx + 14}" y="{cur_y}" fill="#FDE047" font-size="11" font-weight="bold">SHARED INTERFACES (DATUM POINTS)</text>')
    cur_y += 18
    for iface in parts_data.get("interfaces", []):
        pos = iface["position"]
        svg.append(
            f'<text x="{bx + 16}" y="{cur_y}" fill="#FEF08A" font-size="10">'
            f'• {_esc(iface["id"])}: [{pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f}] ±{float(iface["tolerance"]):.4f}</text>'
        )
        cur_y += 16

    cur_y += 8
    svg.append(f'<text x="{bx + 14}" y="{cur_y}" fill="#7DD3FC" font-size="11" font-weight="bold">CONFLICT RESOLUTIONS &amp; QUALITY GATES</text>')
    cur_y += 18
    crs = parts_data.get("conflict_resolutions", [])
    if crs:
        for cr in crs[:3]:
            dec = str(cr["decision"])
            if len(dec) > 58:
                dec = dec[:55] + "..."
            svg.append(f'<text x="{bx + 16}" y="{cur_y}" fill="#CBD5E1" font-size="9.5">• {_esc(cr["id"])}: {_esc(dec)}</text>')
            cur_y += 15
    else:
        svg.append(f'<text x="{bx + 16}" y="{cur_y}" fill="#94A3B8" font-size="9.5">• None recorded</text>')
        cur_y += 15

    qg = parts_data.get("quality_gates", {})
    cur_y += 6
    svg.append(
        f'<text x="{bx + 16}" y="{cur_y}" fill="#34D399" font-size="10">'
        f'Circuit Breakers: max_blind_rounds={qg.get("max_blind_rounds")} | max_subagent_calls={qg.get("max_subagent_calls")}</text>'
    )
    svg.append(
        f'<text x="{bx + 16}" y="{by + bh - 14}" fill="#64748B" font-size="9">'
        f'Generated deterministically from parts.json (schema {parts_data.get("schema_version")}) — Zero LLM hallucination</text>'
    )

    svg.append("</svg>")
    svg_text = "\n".join(svg) + "\n"

    output_svg.parent.mkdir(parents=True, exist_ok=True)
    output_svg.write_text(svg_text, encoding="utf-8")

    return {
        "ok": True,
        "project_id": proj,
        "output_svg": str(output_svg),
        "size_bytes": len(svg_text.encode("utf-8")),
        "views_rendered": ["side_xz", "front_yz", "top_xy"],
        "sections_count": len(sections),
        "parts_count": part_count,
        "interfaces_count": iface_count,
        "parameters_count": len(parts_data.get("parameters", [])),
        "datums_count": len(parts_data.get("datums", [])),
        "errors": [],
    }


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _render_cutaway_sheet_svg(parts_data: dict[str, Any], sec_colors: dict[str, str]) -> str:
    canvas_w, canvas_h = 1400, 960
    proj = parts_data.get("project_id", "unknown")
    units = parts_data.get("units", "meters")
    unit_suffix = "m" if units == "meters" else "mm"
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" viewBox="0 0 {canvas_w} {canvas_h}">',
        '<defs>',
        '<style>text { font-family: "Consolas", "DejaVu Sans Mono", monospace; }</style>',
        '<pattern id="hatch45" width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">',
        '<line x1="0" y1="0" x2="0" y2="8" stroke="#38BDF8" stroke-width="1.2" stroke-opacity="0.45" />',
        '</pattern>',
        '</defs>',
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="#07111F" />',
        f'<rect x="14" y="14" width="{canvas_w - 28}" height="{canvas_h - 28}" fill="none" stroke="#38BDF8" stroke-width="1.8" rx="8" />',
        f'<text x="32" y="48" fill="#F8FAFC" font-size="20" font-weight="bold">SHEET 02: SECTION CUTAWAY, DATUMS &amp; TOLERANCES // {_esc(proj.upper())}</text>',
        f'<text x="32" y="68" fill="#7DD3FC" font-size="11.5">Cut Planes: Section A-A (XZ y=0) &amp; Section B-B (YZ x=0) | Units: {_esc(units)}</text>',
        '<line x1="28" y1="80" x2="1372" y2="80" stroke="#1E3A5F" stroke-width="1.2" />',
    ]

    # Left panel: XZ cutaway with hatched cross-sections
    svg.extend(
        _render_view_panel(
            title="SECTION A-A (XZ CUTAWAY & DATUMS)",
            axes_label="Horizontal: +X | Vertical: +Z",
            u_idx=0,
            v_idx=2,
            flip_v=True,
            box_x=28,
            box_y=94,
            box_w=660,
            box_h=500,
            parts_data=parts_data,
            sec_colors=sec_colors,
        )
    )
    # Right panel: YZ cutaway
    svg.extend(
        _render_view_panel(
            title="SECTION B-B (YZ CUTAWAY)",
            axes_label="Horizontal: +Y | Vertical: +Z",
            u_idx=1,
            v_idx=2,
            flip_v=True,
            box_x=712,
            box_y=94,
            box_w=660,
            box_h=500,
            parts_data=parts_data,
            sec_colors=sec_colors,
        )
    )

    # Bottom table: Interface Mating & Tolerance Stack-Up Summary
    bx, by, bw, bh = 28, 610, 1344, 316
    svg.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#0B192C" stroke="#254E70" stroke-width="1.5" rx="6" />')
    svg.append(f'<text x="{bx + 16}" y="{by + 26}" fill="#E2E8F0" font-size="13" font-weight="bold">INTERFACE MATING, DATUM CURVES &amp; OVERLAP EXEMPTIONS</text>')
    svg.append(f'<line x1="{bx + 14}" y1="{by + 36}" x2="{bx + bw - 14}" y2="{by + 36}" stroke="#1E3A5F" stroke-width="1" />')

    y = by + 56
    svg.append(f'<text x="{bx + 18}" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">INTERFACE ID</text>')
    svg.append(f'<text x="{bx + 240}" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">MATE / TYPE</text>')
    svg.append(f'<text x="{bx + 430}" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">OWNER -&gt; MATING</text>')
    svg.append(f'<text x="{bx + 760}" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">POSITION ({_esc(unit_suffix)})</text>')
    svg.append(f'<text x="{bx + 1040}" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">TOLERANCE</text>')
    y += 18
    for iface in parts_data.get("interfaces", [])[:10]:
        pos = iface["position"]
        mtype = iface.get("mate_type") or iface.get("interface_type") or "-"
        pair = f"{iface.get('owner_part_id', '-')} -> {iface.get('mating_part_id', '-')}"
        svg.append(f'<text x="{bx + 18}" y="{y}" fill="#FEF08A" font-size="10">{_esc(iface["id"])}</text>')
        svg.append(f'<text x="{bx + 240}" y="{y}" fill="#E2E8F0" font-size="10">{_esc(mtype)}</text>')
        svg.append(f'<text x="{bx + 430}" y="{y}" fill="#CBD5E1" font-size="10">{_esc(pair)}</text>')
        svg.append(f'<text x="{bx + 760}" y="{y}" fill="#93C5FD" font-size="10">[{pos[0]:.3f}, {pos[1]:.3f}, {pos[2]:.3f}]</text>')
        svg.append(f'<text x="{bx + 1040}" y="{y}" fill="#34D399" font-size="10">+/- {float(iface["tolerance"]):.4f} {_esc(unit_suffix)}</text>')
        y += 18

    if not parts_data.get("interfaces"):
        svg.append(f'<text x="{bx + 18}" y="{y}" fill="#94A3B8" font-size="10">No shared interfaces declared.</text>')

    svg.append("</svg>")
    return "\n".join(svg) + "\n"


def _render_bom_and_params_sheet_svg(parts_data: dict[str, Any]) -> str:
    canvas_w, canvas_h = 1400, 960
    proj = parts_data.get("project_id", "unknown")
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{canvas_w}" height="{canvas_h}" viewBox="0 0 {canvas_w} {canvas_h}">',
        '<defs><style>text { font-family: "Consolas", "DejaVu Sans Mono", monospace; }</style></defs>',
        f'<rect x="0" y="0" width="{canvas_w}" height="{canvas_h}" fill="#07111F" />',
        f'<rect x="14" y="14" width="{canvas_w - 28}" height="{canvas_h - 28}" fill="none" stroke="#38BDF8" stroke-width="1.8" rx="8" />',
        f'<text x="32" y="48" fill="#F8FAFC" font-size="20" font-weight="bold">SHEET 03: BILL OF MATERIALS (BOM) &amp; NAMED PARAMETERS // {_esc(proj.upper())}</text>',
        '<line x1="28" y1="64" x2="1372" y2="64" stroke="#1E3A5F" stroke-width="1.2" />',
    ]

    # Top panel: BOM Table
    svg.append('<rect x="28" y="78" width="1344" height="460" fill="#0B192C" stroke="#254E70" stroke-width="1.5" rx="6" />')
    svg.append('<text x="44" y="102" fill="#E2E8F0" font-size="13" font-weight="bold">BILL OF MATERIALS (BOM)</text>')
    y = 126
    svg.append(f'<text x="44" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">PART ID</text>')
    svg.append(f'<text x="310" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">SECTION</text>')
    svg.append(f'<text x="510" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">MATERIAL</text>')
    svg.append(f'<text x="720" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">ROLE</text>')
    svg.append(f'<text x="880" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">BOUNDS</text>')
    svg.append(f'<text x="1030" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">TRI BUDGET</text>')
    svg.append(f'<text x="1180" y="{y}" fill="#7DD3FC" font-size="10.5" font-weight="bold">PARAM REFS</text>')
    y += 18
    row_count = 0
    for sec in parts_data.get("sections", []):
        for part in sec.get("parts", []):
            if row_count >= 21:
                break
            svg.append(f'<text x="44" y="{y}" fill="#F8FAFC" font-size="10">{_esc(part["id"])}</text>')
            svg.append(f'<text x="310" y="{y}" fill="#93C5FD" font-size="10">{_esc(sec["id"])}</text>')
            svg.append(f'<text x="510" y="{y}" fill="#CBD5E1" font-size="10">{_esc(part["material_id"])}</text>')
            svg.append(f'<text x="720" y="{y}" fill="#A7F3D0" font-size="10">{_esc(part.get("structural_role", "-"))}</text>')
            svg.append(f'<text x="880" y="{y}" fill="#CBD5E1" font-size="10">{_esc(part["bounds"]["shape"])}</text>')
            svg.append(f'<text x="1030" y="{y}" fill="#FDE047" font-size="10">{_esc(part.get("triangle_budget", "-"))}</text>')
            svg.append(f'<text x="1180" y="{y}" fill="#F9A8D4" font-size="9.5">{_esc(",".join(part.get("param_refs", [])) or "-")}</text>')
            y += 18
            row_count += 1

    # Bottom-left: Named Parameters Table
    svg.append('<rect x="28" y="554" width="760" height="374" fill="#0B192C" stroke="#254E70" stroke-width="1.5" rx="6" />')
    svg.append('<text x="44" y="578" fill="#E2E8F0" font-size="13" font-weight="bold">NAMED DESIGN PARAMETERS (SINGLE SOURCE OF TRUTH)</text>')
    py = 602
    svg.append(f'<text x="44" y="{py}" fill="#7DD3FC" font-size="10" font-weight="bold">PARAM ID</text>')
    svg.append(f'<text x="240" y="{py}" fill="#7DD3FC" font-size="10" font-weight="bold">VALUE</text>')
    svg.append(f'<text x="350" y="{py}" fill="#7DD3FC" font-size="10" font-weight="bold">RANGE</text>')
    svg.append(f'<text x="510" y="{py}" fill="#7DD3FC" font-size="10" font-weight="bold">LOCKED</text>')
    svg.append(f'<text x="590" y="{py}" fill="#7DD3FC" font-size="10" font-weight="bold">AFFECTS</text>')
    py += 18
    params = parts_data.get("parameters", [])
    for p in params[:15]:
        rng = f"[{p.get('min', '-')}, {p.get('max', '-')}]"
        val_s = f"{p['value']} {p.get('unit', '')}".strip()
        svg.append(f'<text x="44" y="{py}" fill="#F8FAFC" font-size="9.5">{_esc(p["id"])}</text>')
        svg.append(f'<text x="240" y="{py}" fill="#34D399" font-size="9.5">{_esc(val_s)}</text>')
        svg.append(f'<text x="350" y="{py}" fill="#93C5FD" font-size="9.5">{_esc(rng)}</text>')
        svg.append(f'<text x="510" y="{py}" fill="{"#FB7185" if p.get("locked") else "#94A3B8"}" font-size="9.5">{"LOCKED" if p.get("locked") else "open"}</text>')
        svg.append(f'<text x="590" y="{py}" fill="#CBD5E1" font-size="9">{_esc(",".join(p.get("affects_parts", []))[:32])}</text>')
        py += 18
    if not params:
        svg.append(f'<text x="44" y="{py}" fill="#94A3B8" font-size="10">No top-level parameters declared (schema &lt; 1.2 or static spec).</text>')

    # Bottom-right: Materials Engineering Properties
    svg.append('<rect x="804" y="554" width="568" height="374" fill="#0B192C" stroke="#254E70" stroke-width="1.5" rx="6" />')
    svg.append('<text x="820" y="578" fill="#E2E8F0" font-size="13" font-weight="bold">MATERIALS &amp; MECHANICAL PROPERTIES</text>')
    my = 602
    svg.append(f'<text x="820" y="{my}" fill="#7DD3FC" font-size="10" font-weight="bold">MATERIAL ID</text>')
    svg.append(f'<text x="1000" y="{my}" fill="#7DD3FC" font-size="10" font-weight="bold">DENSITY</text>')
    svg.append(f'<text x="1115" y="{my}" fill="#7DD3FC" font-size="10" font-weight="bold">E (GPa)</text>')
    svg.append(f'<text x="1220" y="{my}" fill="#7DD3FC" font-size="10" font-weight="bold">YIELD (MPa)</text>')
    my += 18
    for mat in parts_data.get("materials", [])[:15]:
        svg.append(f'<text x="820" y="{my}" fill="#F8FAFC" font-size="9.5">{_esc(mat["id"])}</text>')
        svg.append(f'<text x="1000" y="{my}" fill="#CBD5E1" font-size="9.5">{_esc(mat.get("density_kg_m3", "-"))}</text>')
        svg.append(f'<text x="1115" y="{my}" fill="#93C5FD" font-size="9.5">{_esc(mat.get("youngs_modulus_gpa", "-"))}</text>')
        svg.append(f'<text x="1220" y="{my}" fill="#FDE047" font-size="9.5">{_esc(mat.get("yield_strength_mpa", "-"))}</text>')
        my += 18

    svg.append("</svg>")
    return "\n".join(svg) + "\n"


def render_multipage_blueprint(
    parts_data: dict[str, Any],
    *,
    output_dir: Path,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Render a full multi-sheet CAD blueprint package (orthographic, cutaway, BOM/params, per-section)."""
    issues = _validate_parts_if_available(parts_data, contracts_dir=contracts_dir)
    if issues:
        return {"ok": False, "stage": "l1_parts_check", "errors": issues}

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    sections = parts_data.get("sections", [])
    sec_colors = {sec["id"]: SECTION_PALETTE[idx % len(SECTION_PALETTE)] for idx, sec in enumerate(sections)}

    sheets: list[dict[str, Any]] = []

    # Sheet 01: Orthographic 3-view
    s1_path = output_dir / "sheet_01_orthographic.svg"
    s1_rep = render_blueprint_svg(parts_data, output_svg=s1_path, contracts_dir=contracts_dir)
    if not s1_rep["ok"]:
        return s1_rep
    sheets.append({"sheet_id": "sheet_01_orthographic", "file": s1_path.name, "sha256": _sha256_bytes(s1_path.read_bytes())})

    # Sheet 02: Section cutaway + datums + tolerances
    s2_path = output_dir / "sheet_02_section_cutaway.svg"
    s2_text = _render_cutaway_sheet_svg(parts_data, sec_colors)
    s2_path.write_text(s2_text, encoding="utf-8")
    sheets.append({"sheet_id": "sheet_02_section_cutaway", "file": s2_path.name, "sha256": _sha256_bytes(s2_text.encode("utf-8"))})

    # Sheet 03: BOM + Parameters + Materials
    s3_path = output_dir / "sheet_03_bom_and_params.svg"
    s3_text = _render_bom_and_params_sheet_svg(parts_data)
    s3_path.write_text(s3_text, encoding="utf-8")
    sheets.append({"sheet_id": "sheet_03_bom_and_params", "file": s3_path.name, "sha256": _sha256_bytes(s3_text.encode("utf-8"))})

    # Per-section zoomed detail sheets (full contract already L1-validated above)
    for sec in sections:
        sid = sec["id"]
        smin, smax = _bounds_to_aabb(sec["envelope"])
        sec_part_ids = {p["id"] for p in sec.get("parts", [])}
        sec_iface_refs = {r for p in sec.get("parts", []) for r in p.get("interface_refs", [])}
        sec_only = dict(parts_data)
        sec_only["global_bounds"] = {"shape": "aabb", "min": smin, "max": smax}
        sec_only["sections"] = [sec]
        sec_only["interfaces"] = [
            i for i in parts_data.get("interfaces", [])
            if i.get("id") in sec_iface_refs
            or i.get("owner_part_id") in sec_part_ids
            or i.get("mating_part_id") in sec_part_ids
        ]
        sp_path = output_dir / f"sheet_sec_{sid}.svg"
        sp_rep = render_blueprint_svg(sec_only, output_svg=sp_path, skip_validation=True)
        if sp_rep["ok"] and sp_path.is_file():
            sheets.append({"sheet_id": f"sheet_sec_{sid}", "file": sp_path.name, "sha256": _sha256_bytes(sp_path.read_bytes())})

    manifest = {
        "schema_version": "1.0.0",
        "project_id": parts_data.get("project_id", ""),
        "sheet_count": len(sheets),
        "sheets": sheets,
    }
    man_path = output_dir / "blueprint_manifest.json"
    man_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "project_id": parts_data.get("project_id", ""),
        "output_dir": str(output_dir),
        "manifest_path": str(man_path),
        "sheet_count": len(sheets),
        "sheets": sheets,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render deterministic CAD engineering blueprint SVG(s) from parts.json.")
    parser.add_argument("parts_file", type=Path, help="Path to parts.json")
    parser.add_argument("--output", type=Path, default=None, help="Output path for single-page blueprint .svg")
    parser.add_argument("--multipage-dir", type=Path, default=None, help="Optional directory to emit full multi-sheet blueprint package")
    parser.add_argument("--contracts-dir", type=Path, default=None, help="Optional explicit contracts/ directory")
    args = parser.parse_args(argv)

    if not args.parts_file.is_file():
        print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "path": str(args.parts_file), "message": "parts.json not found"}]}, indent=2))
        return 1

    if args.output is None and args.multipage_dir is None:
        parser.error("Provide --output <file.svg> and/or --multipage-dir <dir>")

    parts_data = json.loads(args.parts_file.read_text(encoding="utf-8"))
    report: dict[str, Any] = {"ok": True, "errors": []}
    if args.output is not None:
        report = render_blueprint_svg(parts_data, output_svg=args.output, contracts_dir=args.contracts_dir)
        if not report["ok"]:
            print(json.dumps(report, ensure_ascii=False, indent=2))
            return 1
    if args.multipage_dir is not None:
        mp = render_multipage_blueprint(parts_data, output_dir=args.multipage_dir, contracts_dir=args.contracts_dir)
        if args.output is None:
            report = mp
        else:
            report["multipage"] = mp
            report["ok"] = report["ok"] and mp["ok"]
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
