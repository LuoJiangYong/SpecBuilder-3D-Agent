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
) -> dict[str, Any]:
    """Validate parts.json and render a deterministic 3-view engineering CAD blueprint SVG."""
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
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Render a deterministic 3-view CAD engineering blueprint SVG from parts.json.")
    parser.add_argument("parts_file", type=Path, help="Path to parts.json")
    parser.add_argument("--output", type=Path, required=True, help="Output path for blueprint .svg")
    parser.add_argument("--contracts-dir", type=Path, default=None, help="Optional explicit contracts/ directory")
    args = parser.parse_args(argv)

    if not args.parts_file.is_file():
        print(json.dumps({"ok": False, "errors": [{"code": "FILE_NOT_FOUND", "path": str(args.parts_file), "message": "parts.json not found"}]}, indent=2))
        return 1

    parts_data = json.loads(args.parts_file.read_text(encoding="utf-8"))
    report = render_blueprint_svg(parts_data, output_svg=args.output, contracts_dir=args.contracts_dir)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
