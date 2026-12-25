"""Deterministic silhouette & orthographic blueprint overlay auditor (pure Python stdlib).

Compares two orthographic PNG views (e.g. Stage 0 reference orthographic view vs
As-Built headless Blender orthographic preview, or two design iterations) by:
  1. Extracting foreground silhouettes relative to border background tone.
  2. Aligning both foreground bounding boxes (aspect-ratio check + normalized IoU).
  3. Rendering a high-contrast red/cyan ghost overlay diff PNG:
       - Neutral bright gray: matched overlap
       - Cyan: present in reference (A) only (missing geometry)
       - Coral-red: present in candidate (B) only (excess / protruding geometry)

Zero third-party dependencies (reuses pure stdlib PNG codec from make_blind_sheet.py).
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

import make_blind_sheet as png_io  # noqa: E402


def _border_bg_color(w: int, h: int, rgb: bytearray) -> tuple[int, int, int]:
    """Estimate background RGB from the four corners of the image."""
    corners = [(0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)]
    rs, gs, bs = [], [], []
    for x, y in corners:
        i = (y * w + x) * 3
        rs.append(rgb[i])
        gs.append(rgb[i + 1])
        bs.append(rgb[i + 2])
    rs.sort()
    gs.sort()
    bs.sort()
    return rs[1], gs[1], bs[1]


def extract_silhouette(
    w: int,
    h: int,
    rgb: bytearray,
    *,
    bg_threshold: int = 18,
) -> tuple[bytearray, tuple[int, int, int, int] | None, int]:
    """Return 1-byte-per-pixel foreground mask, (min_x, min_y, max_x, max_y), and fg pixel count."""
    bgr, bgg, bgb = _border_bg_color(w, h, rgb)
    mask = bytearray(w * h)
    min_x, min_y = w, h
    max_x, max_y = -1, -1
    count = 0
    for y in range(h):
        row_off = y * w
        for x in range(w):
            pi = (row_off + x) * 3
            diff = abs(rgb[pi] - bgr) + abs(rgb[pi + 1] - bgg) + abs(rgb[pi + 2] - bgb)
            if diff > bg_threshold * 3:
                mask[row_off + x] = 1
                count += 1
                if x < min_x:
                    min_x = x
                if x > max_x:
                    max_x = x
                if y < min_y:
                    min_y = y
                if y > max_y:
                    max_y = y
    if count == 0:
        return mask, None, 0
    return mask, (min_x, min_y, max_x, max_y), count


def _normalize_mask_to_grid(
    mask: bytearray,
    w: int,
    bbox: tuple[int, int, int, int],
    grid_w: int,
    grid_h: int,
) -> bytearray:
    """Resample the foreground bbox region into a canonical grid_w x grid_h binary mask."""
    min_x, min_y, max_x, max_y = bbox
    bw = max(1, max_x - min_x + 1)
    bh = max(1, max_y - min_y + 1)
    out = bytearray(grid_w * grid_h)
    for gy in range(grid_h):
        sy = min_y + min(bh - 1, (gy * bh) // grid_h)
        for gx in range(grid_w):
            sx = min_x + min(bw - 1, (gx * bw) // grid_w)
            out[gy * grid_w + gx] = mask[sy * w + sx]
    return out


def audit_overlay(
    reference_png: Path,
    candidate_png: Path,
    *,
    output_diff_png: Path | None = None,
    bg_threshold: int = 18,
    min_iou: float = 0.65,
    max_aspect_delta: float = 0.15,
    canvas_size: int = 256,
) -> dict[str, Any]:
    """Compare reference and candidate orthographic views and optionally emit a ghost diff PNG."""
    if not reference_png.is_file():
        return {"ok": False, "errors": [{"code": "REFERENCE_NOT_FOUND", "message": f"Missing {reference_png}"}]}
    if not candidate_png.is_file():
        return {"ok": False, "errors": [{"code": "CANDIDATE_NOT_FOUND", "message": f"Missing {candidate_png}"}]}

    rw, rh, rrgb = png_io.read_png_rgb(reference_png)
    cw, ch, crgb = png_io.read_png_rgb(candidate_png)

    rmask, rbbox, rcount = extract_silhouette(rw, rh, rrgb, bg_threshold=bg_threshold)
    cmask, cbbox, ccount = extract_silhouette(cw, ch, crgb, bg_threshold=bg_threshold)

    if rbbox is None or cbbox is None:
        return {
            "ok": False,
            "errors": [
                {
                    "code": "EMPTY_SILHOUETTE",
                    "message": "Could not extract foreground silhouette from reference or candidate PNG.",
                }
            ],
        }

    r_aspect = (rbbox[2] - rbbox[0] + 1) / max(1, rbbox[3] - rbbox[1] + 1)
    c_aspect = (cbbox[2] - cbbox[0] + 1) / max(1, cbbox[3] - cbbox[1] + 1)
    aspect_delta = abs(r_aspect - c_aspect) / max(r_aspect, 1e-6)

    # Fit both silhouettes onto a shared canvas preserving aspect ratio around center
    rnorm = _normalize_mask_to_grid(rmask, rw, rbbox, canvas_size, canvas_size)
    cnorm = _normalize_mask_to_grid(cmask, cw, cbbox, canvas_size, canvas_size)

    inter = 0
    union = 0
    ref_only = 0
    cand_only = 0
    diff_rgb = bytearray([14, 18, 26] * (canvas_size * canvas_size))

    for idx in range(canvas_size * canvas_size):
        ra = rnorm[idx]
        cb = cnorm[idx]
        pi = idx * 3
        if ra and cb:
            inter += 1
            union += 1
            diff_rgb[pi : pi + 3] = bytes((210, 218, 228))  # matched overlap
        elif ra and not cb:
            union += 1
            ref_only += 1
            diff_rgb[pi : pi + 3] = bytes((56, 189, 248))  # cyan = missing in candidate
        elif cb and not ra:
            union += 1
            cand_only += 1
            diff_rgb[pi : pi + 3] = bytes((248, 113, 113))  # coral-red = excess in candidate

    iou = inter / max(1, union)

    if output_diff_png is not None:
        png_io.write_png_rgb(output_diff_png, canvas_size, canvas_size, diff_rgb)

    issues: list[dict[str, Any]] = []
    if iou < min_iou:
        issues.append(
            {
                "code": "SILHOUETTE_IOU_LOW",
                "iou": round(iou, 4),
                "min_iou": min_iou,
                "message": f"Normalized silhouette IoU {iou:.4f} is below threshold {min_iou:.4f}",
            }
        )
    if aspect_delta > max_aspect_delta:
        issues.append(
            {
                "code": "ASPECT_RATIO_MISMATCH",
                "reference_aspect": round(r_aspect, 4),
                "candidate_aspect": round(c_aspect, 4),
                "relative_delta": round(aspect_delta, 4),
                "max_aspect_delta": max_aspect_delta,
                "message": f"Bounding aspect ratio diverged by {aspect_delta * 100:.1f}% (> {max_aspect_delta * 100:.1f}%)",
            }
        )

    return {
        "ok": len(issues) == 0,
        "reference_png": str(reference_png),
        "candidate_png": str(candidate_png),
        "output_diff_png": str(output_diff_png) if output_diff_png else None,
        "metrics": {
            "silhouette_iou": round(iou, 4),
            "reference_aspect": round(r_aspect, 4),
            "candidate_aspect": round(c_aspect, 4),
            "aspect_relative_delta": round(aspect_delta, 4),
            "reference_fg_ratio": round(rcount / max(1, rw * rh), 4),
            "candidate_fg_ratio": round(ccount / max(1, cw * ch), 4),
            "missing_area_ratio": round(ref_only / max(1, union), 4),
            "excess_area_ratio": round(cand_only / max(1, union), 4),
        },
        "issues": issues,
        "errors": [],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit orthographic silhouette alignment between reference and candidate PNGs.")
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output-diff", type=Path, default=None)
    parser.add_argument("--min-iou", type=float, default=0.65)
    parser.add_argument("--max-aspect-delta", type=float, default=0.15)
    parser.add_argument("--bg-threshold", type=int, default=18)
    args = parser.parse_args(argv)

    rep = audit_overlay(
        args.reference,
        args.candidate,
        output_diff_png=args.output_diff,
        bg_threshold=args.bg_threshold,
        min_iou=args.min_iou,
        max_aspect_delta=args.max_aspect_delta,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
