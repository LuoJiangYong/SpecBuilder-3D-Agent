"""OpenCASCADE B-Rep (.STEP) to 2D Engineering CAD Drawing (.DXF + .SVG) exporter (Skill 1).

Executes inside an isolated Build123d / OCP / ezdxf Python venv (auto-discovered via
`--cad-python`, `SPECBUILDER_CAD_PYTHON`, `GEMCAD_OPENSOURCE_PYTHON`, or user venv paths).
Never pollutes the system Python or repo directory, and returns honest `BREP_KERNEL_NOT_INSTALLED`
when no B-Rep venv is available.

Produces:
  - True OpenCASCADE HLR (`project_to_viewport` / `HLRBRep_Algo`) 3-view orthographic + ISO projections
  - Standard multi-layer R2018 `.dxf` (`VISIBLE`, `HIDDEN`, `DIMENSIONS`, `TITLE_BLOCK`) via `ezdxf`
  - Clean 2D vector `.svg` + `brep_drawing_manifest.json` with exact B-Rep metrology (bbox, volume, faces).

Pure Python 3.11+ stdlib outer runner; heavy `build123d`/`OCP`/`ezdxf` imports live strictly in `--inner`.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


def find_cad_python(explicit: str | None = None) -> str | None:
    """Locate isolated Python executable containing build123d + OCP + ezdxf."""
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return str(p.resolve())
        import shutil

        return shutil.which(explicit)
    candidates: list[Path] = []
    for env_key in ("SPECBUILDER_CAD_PYTHON", "GEMCAD_OPENSOURCE_PYTHON", "GEMCAD_CAD_VENV_PYTHON"):
        v = os.environ.get(env_key)
        if v:
            candidates.append(Path(v))
    for env_venv in ("SPECBUILDER_CAD_VENV", "GEMCAD_OS_VENV", "GEMCAD_CAD_VENV"):
        v = os.environ.get(env_venv)
        if v:
            candidates.append(Path(v) / "Scripts" / "python.exe")
            candidates.append(Path(v) / "bin" / "python")

    home = Path.home()
    for base in (
        home / ".gemini" / "antigravity" / "plugin_data" / "cad" / "venv",
        home / ".cache" / "specbuilder_cad_venv",
        home / ".cache" / "gemcad" / "venv",
        home / ".gemini" / "gemcad_cad_venv",
    ):
        candidates.append(base / "Scripts" / "python.exe")
        candidates.append(base / "bin" / "python")

    for cand in candidates:
        if cand.is_file():
            return str(cand.resolve())
    return None


def export_brep_2d_drawing(
    step_file: Path,
    *,
    output_dir: Path,
    title: str = "",
    cad_python: str | None = None,
    timeout_seconds: int = 120,
) -> dict[str, Any]:
    """Run real OpenCASCADE HLR + ezdxf inside the isolated CAD venv to emit .DXF and .SVG."""
    step_file = step_file.resolve()
    if not step_file.is_file():
        return {"ok": False, "errors": [{"code": "STEP_FILE_NOT_FOUND", "message": f"Missing {step_file}"}]}

    py_bin = find_cad_python(cad_python)
    if not py_bin:
        return {
            "ok": False,
            "errors": [
                {
                    "code": "BREP_KERNEL_NOT_INSTALLED",
                    "message": "No isolated Build123d/OCP/ezdxf Python venv found. Set SPECBUILDER_CAD_PYTHON or provision the optional CAD venv.",
                }
            ],
        }

    output_dir = output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="specbuilder_brep2d_") as tmp:
        rep_json = Path(tmp) / "brep_2d_report.json"
        env = dict(os.environ)
        env["PYTHONSAFEPATH"] = "1"
        env["PYTHONUTF8"] = "1"
        cmd = [
            py_bin,
            str(Path(__file__).resolve()),
            "--inner",
            "--step",
            str(step_file),
            "--output-dir",
            str(output_dir),
            "--title",
            title or step_file.stem.upper(),
            "--report-json",
            str(rep_json),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=timeout_seconds, check=False)
        if proc.returncode != 0 or not rep_json.is_file():
            return {
                "ok": False,
                "errors": [
                    {
                        "code": "BREP_2D_EXPORT_FAILED",
                        "returncode": proc.returncode,
                        "message": f"B-Rep 2D DXF/SVG export failed (rc={proc.returncode})",
                        "stderr_tail": proc.stderr[-1500:],
                        "stdout_tail": proc.stdout[-1500:],
                    }
                ],
            }
        return json.loads(rep_json.read_text(encoding="utf-8"))


def _sample_edge_2d(edge: Any, samples: int = 16) -> list[tuple[float, float]]:
    """Discretize a projected 2D Build123d edge into polyline points (X, Y)."""
    pts: list[tuple[float, float]] = []
    try:
        gtype = str(edge.geom_type())
    except Exception:
        gtype = ""
    n = 2 if "LINE" in gtype.upper() else samples
    for i in range(n + 1):
        t = i / float(n)
        try:
            p = edge.position_at(t)
            pts.append((float(p.X), float(p.Y)))
        except Exception:
            break
    return pts


def _run_inner_brep_2d(args: argparse.Namespace) -> int:
    import ezdxf  # type: ignore
    from build123d import import_step  # type: ignore

    step_path = args.step.resolve()
    out_dir = args.output_dir.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    shape = import_step(str(step_path))
    bb = shape.bounding_box()
    size_xyz = [round(float(bb.size.X), 4), round(float(bb.size.Y), 4), round(float(bb.size.Z), 4)]
    center = ((bb.min.X + bb.max.X) * 0.5, (bb.min.Y + bb.max.Y) * 0.5, (bb.min.Z + bb.max.Z) * 0.5)
    vol = round(float(getattr(shape, "volume", 0.0)), 4)

    # True OpenCASCADE HLR projections across 4 standard engineering viewports
    view_specs = [
        ("front_xz", (center[0], center[1] - max(size_xyz) * 5.0 - 10.0, center[2]), (0, 0, 1)),
        ("right_yz", (center[0] + max(size_xyz) * 5.0 + 10.0, center[1], center[2]), (0, 0, 1)),
        ("top_xy", (center[0], center[1], center[2] + max(size_xyz) * 5.0 + 10.0), (0, 1, 0)),
        ("iso_34", (center[0] + max(size_xyz) * 4.0, center[1] - max(size_xyz) * 4.0, center[2] + max(size_xyz) * 3.0), (0, 0, 1)),
    ]

    projected_views: dict[str, dict[str, Any]] = {}
    for vname, origin, up in view_specs:
        vis_edges, hid_edges = shape.project_to_viewport(origin, viewport_up=up, look_at=center)
        vis_polys = [pts for e in vis_edges if len(pts := _sample_edge_2d(e)) >= 2]
        hid_polys = [pts for e in hid_edges if len(pts := _sample_edge_2d(e)) >= 2]
        all_pts = [pt for poly in vis_polys + hid_polys for pt in poly]
        if all_pts:
            umin = min(p[0] for p in all_pts)
            umax = max(p[0] for p in all_pts)
            vmin = min(p[1] for p in all_pts)
            vmax = max(p[1] for p in all_pts)
        else:
            umin, umax, vmin, vmax = 0.0, 1.0, 0.0, 1.0
        projected_views[vname] = {
            "visible": vis_polys,
            "hidden": hid_polys,
            "bounds": {"u_min": umin, "u_max": umax, "v_min": vmin, "v_max": vmax},
        }

    # 1. Export multi-layer standard CAD R2018 .DXF via ezdxf
    doc = ezdxf.new("R2018")
    doc.layers.add("VISIBLE", color=7)
    doc.layers.add("HIDDEN", color=8, linetype="DASHED")
    doc.layers.add("DIMENSIONS", color=4)
    doc.layers.add("TITLE_BLOCK", color=3)
    msp = doc.modelspace()

    # Lay out 4 views cleanly in DXF modelspace (mm)
    pad = max(max(size_xyz) * 0.45, 20.0)
    span_u = max(size_xyz[0], size_xyz[1], 10.0)
    span_v = max(size_xyz[2], size_xyz[1], 10.0)
    offsets = {
        "front_xz": (0.0, 0.0),
        "right_yz": (span_u + pad, 0.0),
        "top_xy": (0.0, span_v + pad),
        "iso_34": (span_u + pad, span_v + pad),
    }

    for vname, vd in projected_views.items():
        ox, oy = offsets[vname]
        b = vd["bounds"]
        cx0 = 0.5 * (b["u_min"] + b["u_max"])
        cy0 = 0.5 * (b["v_min"] + b["v_max"])
        for poly in vd["visible"]:
            pts = [(ox + (x - cx0), oy + (y - cy0)) for x, y in poly]
            msp.add_lwpolyline(pts, dxfattribs={"layer": "VISIBLE"})
        for poly in vd["hidden"]:
            pts = [(ox + (x - cx0), oy + (y - cy0)) for x, y in poly]
            msp.add_lwpolyline(pts, dxfattribs={"layer": "HIDDEN"})
        # View label & span dimensions
        u_w = b["u_max"] - b["u_min"]
        v_h = b["v_max"] - b["v_min"]
        msp.add_text(
            f"{vname.upper()} ({u_w:.2f} x {v_h:.2f} mm)",
            dxfattribs={"layer": "DIMENSIONS", "height": max(2.0, span_u * 0.03)},
        ).set_placement((ox - u_w * 0.5, oy - v_h * 0.5 - max(6.0, span_v * 0.12)))

    msp.add_text(
        f"SPECBUILDER-3D B-REP CAD DRAWING // {args.title} // BBOX: {size_xyz[0]}x{size_xyz[1]}x{size_xyz[2]} mm // VOL: {vol} mm^3",
        dxfattribs={"layer": "TITLE_BLOCK", "height": max(2.5, span_u * 0.035)},
    ).set_placement((-span_u * 0.5, -span_v * 0.9 - pad * 0.5))

    dxf_path = out_dir / f"{step_path.stem}_drawing.dxf"
    doc.saveas(str(dxf_path))

    # 2. Export crisp engineering 4-view .SVG
    cw, ch = 1400, 960
    svg: list[str] = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" viewBox="0 0 {cw} {ch}">',
        '<defs><style>text { font-family: "Consolas", "DejaVu Sans Mono", monospace; }</style></defs>',
        f'<rect x="0" y="0" width="{cw}" height="{ch}" fill="#07111F" />',
        f'<rect x="14" y="14" width="{cw - 28}" height="{ch - 28}" fill="none" stroke="#38BDF8" stroke-width="1.8" rx="8" />',
        f'<text x="32" y="46" fill="#F8FAFC" font-size="19" font-weight="bold">OPENCASCADE B-REP 2D ENGINEERING DRAWING // {html.escape(args.title)}</text>',
        f'<text x="32" y="66" fill="#7DD3FC" font-size="11">STEP B-Rep Exact HLR Projection + DXF R2018 | BBox: {size_xyz[0]:.2f} x {size_xyz[1]:.2f} x {size_xyz[2]:.2f} mm | Vol: {vol:.2f} mm^3</text>',
        '<line x1="28" y1="78" x2="1372" y2="78" stroke="#1E3A5F" stroke-width="1.2" />',
    ]
    panel_boxes = {
        "front_xz": ("FRONT ELEVATION (XZ — OCP HLR)", 28, 92, 660, 410),
        "right_yz": ("RIGHT ELEVATION (YZ — OCP HLR)", 712, 92, 660, 410),
        "top_xy": ("TOP PLAN VIEW (XY — OCP HLR)", 28, 518, 660, 410),
        "iso_34": ("ISOMETRIC VIEW (OCP HLR)", 712, 518, 660, 410),
    }
    for vname, (ptitle, bx, by, bw, bh) in panel_boxes.items():
        vd = projected_views[vname]
        b = vd["bounds"]
        us = max(b["u_max"] - b["u_min"], 1e-4)
        vs = max(b["v_max"] - b["v_min"], 1e-4)
        sc = min((bw - 90) / us, (bh - 90) / vs) * 0.88
        um, vm = 0.5 * (b["u_min"] + b["u_max"]), 0.5 * (b["v_min"] + b["v_max"])
        cxp, cyp = bx + bw * 0.5, by + 40 + (bh - 55) * 0.5
        svg.append(f'<rect x="{bx}" y="{by}" width="{bw}" height="{bh}" fill="#0B192C" stroke="#254E70" stroke-width="1.4" rx="6" />')
        svg.append(f'<text x="{bx + 14}" y="{by + 24}" fill="#E2E8F0" font-size="12.5" font-weight="bold">{html.escape(ptitle)}</text>')
        svg.append(f'<text x="{bx + bw - 14}" y="{by + 24}" fill="#7DD3FC" font-size="10.5" text-anchor="end">{us:.2f} x {vs:.2f} mm</text>')
        for poly in vd["hidden"]:
            pstr = " ".join(f"{cxp + (x - um) * sc:.2f},{cyp - (y - vm) * sc:.2f}" for x, y in poly)
            svg.append(f'<polyline points="{pstr}" fill="none" stroke="#475569" stroke-width="0.7" stroke-dasharray="4 3" />')
        for poly in vd["visible"]:
            pstr = " ".join(f"{cxp + (x - um) * sc:.2f},{cyp - (y - vm) * sc:.2f}" for x, y in poly)
            svg.append(f'<polyline points="{pstr}" fill="none" stroke="#F8FAFC" stroke-width="1.4" stroke-linecap="round" />')
    svg.append("</svg>")
    svg_text = "\n".join(svg) + "\n"
    svg_path = out_dir / f"{step_path.stem}_drawing.svg"
    svg_path.write_text(svg_text, encoding="utf-8")

    dxf_bytes = dxf_path.read_bytes()
    report = {
        "ok": True,
        "step_file": str(step_path),
        "dxf_path": str(dxf_path),
        "svg_path": str(svg_path),
        "dxf_size_bytes": len(dxf_bytes),
        "dxf_sha256": hashlib.sha256(dxf_bytes).hexdigest(),
        "svg_sha256": hashlib.sha256(svg_text.encode("utf-8")).hexdigest(),
        "metrology": {
            "bbox_size_mm": size_xyz,
            "volume_mm3": vol,
        },
        "views": {
            vn: {
                "visible_curves": len(vd["visible"]),
                "hidden_curves": len(vd["hidden"]),
                "span_mm": [round(vd["bounds"]["u_max"] - vd["bounds"]["u_min"], 3), round(vd["bounds"]["v_max"] - vd["bounds"]["v_min"], 3)],
            }
            for vn, vd in projected_views.items()
        },
        "errors": [],
    }
    (out_dir / "brep_drawing_manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    args.report_json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Export OpenCASCADE B-Rep (.STEP) to 2D CAD .DXF and .SVG drawings.")
    parser.add_argument("--inner", action="store_true")
    parser.add_argument("--step", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--title", type=str, default="")
    parser.add_argument("--cad-python", type=str, default=None)
    parser.add_argument("--report-json", type=Path, default=None)
    args = parser.parse_args(argv)

    if args.inner:
        return _run_inner_brep_2d(args)

    rep = export_brep_2d_drawing(
        args.step,
        output_dir=args.output_dir,
        title=args.title,
        cad_python=args.cad_python,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
