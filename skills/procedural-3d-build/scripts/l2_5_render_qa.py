"""L2.5 deterministic zero-LLM render framing, exposure & callout QA (pure Python stdlib).

Runs AFTER L2 geometry passes and BEFORE expensive L3 visual LLM blind review to catch
obvious render defects automatically:
  1. Exposure / dark-metal failure (`DARK_FRAME_EXCEEDED`, `BLOWN_OUT_EXCEEDED`).
  2. Framing coverage & border clipping (`SUBJECT_TOO_SMALL`, `SUBJECT_CLIPPED_AT_BORDER`).
  3. Optional deterministic Callout Sheet generator: overlays numbered high-contrast badges
     from `colors:object` or `parts.json` legend so blind judges never misidentify `part_id`.

Zero third-party dependencies.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import audit_blueprint_overlay as overlay_mod  # noqa: E402
import make_blind_sheet as png_io  # noqa: E402

DIGIT_GLYPHS: dict[str, list[str]] = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
}


def inspect_render_png(
    png_path: Path,
    *,
    bg_threshold: int = 16,
    max_dark_ratio: float = 0.85,
    max_blown_ratio: float = 0.25,
    min_subject_coverage: float = 0.06,
    border_margin_px: int = 2,
) -> dict[str, Any]:
    """Inspect a single rendered PNG for exposure, dark-metal, coverage & edge clipping."""
    if not png_path.is_file():
        return {"ok": False, "path": str(png_path), "issues": [{"code": "FILE_NOT_FOUND", "message": f"Missing {png_path}"}]}

    w, h, rgb = png_io.read_png_rgb(png_path)
    total_px = max(1, w * h)
    dark_px = 0
    blown_px = 0
    luma_sum = 0.0

    for i in range(0, len(rgb), 3):
        r, g, b = rgb[i], rgb[i + 1], rgb[i + 2]
        luma = 0.2126 * r + 0.7152 * g + 0.0722 * b
        luma_sum += luma
        if luma <= 12.0:
            dark_px += 1
        elif luma >= 248.0:
            blown_px += 1

    dark_ratio = dark_px / total_px
    blown_ratio = blown_px / total_px
    mean_luma = luma_sum / total_px

    _, bbox, fg_count = overlay_mod.extract_silhouette(w, h, rgb, bg_threshold=bg_threshold)
    fg_ratio = fg_count / total_px

    subject_aspect_ratio = 1.0
    effective_min_coverage = min_subject_coverage
    clipped_edges: list[str] = []
    if bbox is not None:
        min_x, min_y, max_x, max_y = bbox
        bw = max(1, max_x - min_x + 1)
        bh = max(1, max_y - min_y + 1)
        subject_aspect_ratio = max(bw / bh, bh / bw)
        # Wide/tall orthographic subjects (e.g. 3.2:1 low-slung vehicles in square frames)
        # naturally occupy smaller pixel area while filling width/height cleanly.
        if subject_aspect_ratio >= 2.2:
            effective_min_coverage = max(0.025, min_subject_coverage / (subject_aspect_ratio / 1.5))
        if min_x <= border_margin_px:
            clipped_edges.append("left")
        if max_x >= w - 1 - border_margin_px:
            clipped_edges.append("right")
        if min_y <= border_margin_px:
            clipped_edges.append("top")
        if max_y >= h - 1 - border_margin_px:
            clipped_edges.append("bottom")

    issues: list[dict[str, Any]] = []
    if dark_ratio > max_dark_ratio:
        issues.append(
            {
                "code": "DARK_FRAME_EXCEEDED",
                "dark_pixel_ratio": round(dark_ratio, 4),
                "max_dark_ratio": max_dark_ratio,
                "message": f"Frame is overly dark ({dark_ratio * 100:.1f}% near-black pixels); check lighting/metal reflections.",
            }
        )
    if blown_ratio > max_blown_ratio:
        issues.append(
            {
                "code": "BLOWN_OUT_EXCEEDED",
                "blown_pixel_ratio": round(blown_ratio, 4),
                "max_blown_ratio": max_blown_ratio,
                "message": f"Frame is overexposed ({blown_ratio * 100:.1f}% near-white pixels).",
            }
        )
    if bbox is None or fg_ratio < effective_min_coverage:
        issues.append(
            {
                "code": "SUBJECT_TOO_SMALL",
                "subject_coverage": round(fg_ratio, 4),
                "min_subject_coverage": min_subject_coverage,
                "effective_min_subject_coverage": round(effective_min_coverage, 4),
                "subject_aspect_ratio": round(subject_aspect_ratio, 3),
                "message": (
                    f"Foreground subject covers only {fg_ratio * 100:.2f}% of frame "
                    f"(< effective {effective_min_coverage * 100:.2f}%, aspect={subject_aspect_ratio:.2f})."
                ),
            }
        )
    if clipped_edges:
        issues.append(
            {
                "code": "SUBJECT_CLIPPED_AT_BORDER",
                "clipped_edges": clipped_edges,
                "message": f"Foreground silhouette touches image border(s): {', '.join(clipped_edges)}.",
            }
        )

    return {
        "ok": len(issues) == 0,
        "path": str(png_path),
        "dimensions": [w, h],
        "metrics": {
            "mean_luma": round(mean_luma, 2),
            "dark_pixel_ratio": round(dark_ratio, 4),
            "blown_pixel_ratio": round(blown_ratio, 4),
            "subject_coverage": round(fg_ratio, 4),
            "subject_aspect_ratio": round(subject_aspect_ratio, 3),
            "effective_min_subject_coverage": round(effective_min_coverage, 4),
            "subject_bbox": list(bbox) if bbox else None,
            "clipped_edges": clipped_edges,
        },
        "issues": issues,
    }


def _draw_number_badge(canvas: bytearray, cw: int, ch: int, cx: int, cy: int, num_str: str, scale: int = 2) -> None:
    char_w = 5 * scale
    gap = scale
    total_w = len(num_str) * char_w + max(0, len(num_str) - 1) * gap
    pad = 4
    bw = total_w + pad * 2
    bh = 7 * scale + pad * 2
    ox = max(0, min(cw - bw, cx - bw // 2))
    oy = max(0, min(ch - bh, cy - bh // 2))

    for dy in range(bh):
        py = oy + dy
        for dx in range(bw):
            px = ox + dx
            di = (py * cw + px) * 3
            border = dy == 0 or dy == bh - 1 or dx == 0 or dx == bw - 1
            canvas[di : di + 3] = bytes((250, 204, 21) if border else (15, 23, 42))

    cur_x = ox + pad
    for ch_char in num_str:
        glyph = DIGIT_GLYPHS.get(ch_char)
        if glyph:
            for gy, row in enumerate(glyph):
                for gx, bit in enumerate(row):
                    if bit != "1":
                        continue
                    for sy in range(scale):
                        for sx in range(scale):
                            px = cur_x + gx * scale + sx
                            py = oy + pad + gy * scale + sy
                            if 0 <= px < cw and 0 <= py < ch:
                                di = (py * cw + px) * 3
                                canvas[di : di + 3] = bytes((248, 250, 252))
        cur_x += char_w + gap


def generate_callout_sheet(
    base_png: Path,
    *,
    parts_file: Path,
    output_png: Path,
    output_legend_json: Path,
    view: str = "q_front",
) -> dict[str, Any]:
    """Overlay deterministic numbered callout badges from parts.json bounding centers onto base_png."""
    w, h, rgb = png_io.read_png_rgb(base_png)
    parts_data = json.loads(parts_file.read_text(encoding="utf-8"))
    gb = parts_data["global_bounds"]
    gmin, gmax = gb["min"], gb["max"]

    canvas = bytearray(rgb)
    legend: list[dict[str, Any]] = []

    # Project part centers onto 2D view plane using simple orthographic mapping for deterministic badges
    u_idx, v_idx = (0, 2) if view in {"side", "q_front", "q_back"} else ((1, 2) if view in {"front", "back"} else (0, 1))
    u_min, u_max = float(gmin[u_idx]), float(gmax[u_idx])
    v_min, v_max = float(gmin[v_idx]), float(gmax[v_idx])
    u_span = max(u_max - u_min, 1e-6)
    v_span = max(v_max - v_min, 1e-6)

    idx_num = 1
    for sec in parts_data.get("sections", []):
        for part in sec.get("parts", []):
            b = part["bounds"]
            if b["shape"] == "aabb":
                center = [(b["min"][i] + b["max"][i]) * 0.5 for i in range(3)]
            else:
                center = [float(x) for x in b["center"]]
            u_norm = (center[u_idx] - u_min) / u_span
            v_norm = (center[v_idx] - v_min) / v_span
            px = int(round(w * (0.12 + 0.76 * u_norm)))
            py = int(round(h * (0.88 - 0.76 * v_norm)))
            _draw_number_badge(canvas, w, h, px, py, str(idx_num), scale=2)
            legend.append(
                {
                    "badge": idx_num,
                    "section_id": sec["id"],
                    "part_id": part["id"],
                    "name": part["name"],
                    "pixel_xy": [px, py],
                }
            )
            idx_num += 1

    png_io.write_png_rgb(output_png, w, h, canvas)
    output_legend_json.parent.mkdir(parents=True, exist_ok=True)
    output_legend_json.write_text(
        json.dumps({"view": view, "image": output_png.name, "legend": legend}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return {
        "ok": True,
        "output_png": str(output_png),
        "output_legend_json": str(output_legend_json),
        "badge_count": len(legend),
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="L2.5 zero-LLM render QA & semantic callout sheet generator.")
    parser.add_argument("--images", nargs="+", required=True, help="Rendered PNG files or directories to inspect")
    parser.add_argument("--min-coverage", type=float, default=0.06)
    parser.add_argument("--max-dark-ratio", type=float, default=0.85)
    parser.add_argument("--max-blown-ratio", type=float, default=0.25)
    parser.add_argument("--callout-parts", type=Path, default=None, help="Optional parts.json to emit callout sheet on first image")
    parser.add_argument("--callout-out", type=Path, default=None)
    parser.add_argument("--callout-legend", type=Path, default=None)
    parser.add_argument("--callout-view", type=str, default="q_front")
    args = parser.parse_args(argv)

    pngs: list[Path] = []
    for raw in args.images:
        p = Path(raw)
        if p.is_dir():
            pngs.extend(sorted(p.glob("*.png")))
        elif p.is_file():
            pngs.append(p)

    results = [
        inspect_render_png(
            p,
            min_subject_coverage=args.min_coverage,
            max_dark_ratio=args.max_dark_ratio,
            max_blown_ratio=args.max_blown_ratio,
        )
        for p in pngs
    ]
    callout_rep = None
    if args.callout_parts and args.callout_out and args.callout_legend and pngs:
        callout_rep = generate_callout_sheet(
            pngs[0],
            parts_file=args.callout_parts,
            output_png=args.callout_out,
            output_legend_json=args.callout_legend,
            view=args.callout_view,
        )

    ok = bool(results) and all(r["ok"] for r in results)
    report = {
        "ok": ok,
        "images_checked": len(results),
        "results": results,
        "callout": callout_rep,
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
