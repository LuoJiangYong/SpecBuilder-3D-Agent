"""Leak-proof L3 blind review A/B contact sheet generator (pure Python 3.11+ stdlib).

Stitches pairs of 8-bit RGB/RGBA PNGs side-by-side (`A` left, `B` right) with
deterministic randomized side assignment, crisp neutral divider + corner A/B badges,
and strictly enforces that the answer `key.json` is written OUTSIDE `--out-dir` so
fresh blind judges can never read which side is the candidate.

Zero third-party dependencies (no Pillow required).
"""

from __future__ import annotations

import argparse
import binascii
import json
import random
import struct
import sys
import zlib
from pathlib import Path
from typing import Any

PNG_SIG = b"\x89PNG\r\n\x1a\n"

# 5x7 crisp bitmap glyphs for 'A' and 'B' badges
GLYPHS = {
    "A": [
        "01110",
        "10001",
        "10001",
        "11111",
        "10001",
        "10001",
        "10001",
    ],
    "B": [
        "11110",
        "10001",
        "10001",
        "11110",
        "10001",
        "10001",
        "11110",
    ],
}


def _paeth(a: int, b: int, c: int) -> int:
    p = a + b - c
    pa = abs(p - a)
    pb = abs(p - b)
    pc = abs(p - c)
    if pa <= pb and pa <= pc:
        return a
    if pb <= pc:
        return b
    return c


def read_png_rgb(path: Path) -> tuple[int, int, bytearray]:
    """Decode an 8-bit non-interlaced RGB (color_type=2) or RGBA (6) PNG into RGB bytes."""
    raw = path.read_bytes()
    if not raw.startswith(PNG_SIG):
        raise ValueError(f"Invalid PNG signature: {path}")

    pos = 8
    width = height = bit_depth = color_type = interlace = 0
    idat = bytearray()
    while pos + 8 <= len(raw):
        clen, ctype = struct.unpack(">I4s", raw[pos : pos + 8])
        pos += 8
        cdata = raw[pos : pos + clen]
        pos += clen + 4  # skip CRC
        if ctype == b"IHDR":
            width, height, bit_depth, color_type, _, _, interlace = struct.unpack(">IIBBBBB", cdata)
        elif ctype == b"IDAT":
            idat.extend(cdata)
        elif ctype == b"IEND":
            break

    if bit_depth != 8 or color_type not in (2, 6) or interlace != 0:
        raise ValueError(f"Unsupported PNG format (bit_depth={bit_depth}, color_type={color_type}, interlace={interlace}): {path}")

    bpp = 3 if color_type == 2 else 4
    stride = width * bpp
    decomp = zlib.decompress(bytes(idat))
    if len(decomp) < height * (stride + 1):
        raise ValueError(f"Truncated PNG image data: {path}")

    recon = bytearray(height * stride)
    prev_row = bytearray(stride)
    idx = 0
    for y in range(height):
        ftype = decomp[idx]
        idx += 1
        row = bytearray(decomp[idx : idx + stride])
        idx += stride
        if ftype == 1:  # Sub
            for i in range(bpp, stride):
                row[i] = (row[i] + row[i - bpp]) & 0xFF
        elif ftype == 2:  # Up
            for i in range(stride):
                row[i] = (row[i] + prev_row[i]) & 0xFF
        elif ftype == 3:  # Average
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + ((left + prev_row[i]) >> 1)) & 0xFF
        elif ftype == 4:  # Paeth
            for i in range(stride):
                left = row[i - bpp] if i >= bpp else 0
                up = prev_row[i]
                up_left = prev_row[i - bpp] if i >= bpp else 0
                row[i] = (row[i] + _paeth(left, up, up_left)) & 0xFF
        elif ftype != 0:
            raise ValueError(f"Unknown PNG filter type {ftype}: {path}")
        recon[y * stride : (y + 1) * stride] = row
        prev_row = row

    if bpp == 3:
        return width, height, recon

    # Convert RGBA -> RGB composited on dark neutral background
    rgb = bytearray(width * height * 3)
    out_i = 0
    for i in range(0, len(recon), 4):
        rgb[out_i] = recon[i]
        rgb[out_i + 1] = recon[i + 1]
        rgb[out_i + 2] = recon[i + 2]
        out_i += 3
    return width, height, rgb


def _png_chunk(ctype: bytes, data: bytes) -> bytes:
    crc = binascii.crc32(ctype + data) & 0xFFFFFFFF
    return struct.pack(">I", len(data)) + ctype + data + struct.pack(">I", crc)


def write_png_rgb(path: Path, width: int, height: int, rgb: bytearray) -> None:
    """Encode raw RGB bytes as a valid 8-bit RGB PNG using stdlib zlib."""
    stride = width * 3
    raw_scanlines = bytearray()
    for y in range(height):
        raw_scanlines.append(0)  # Filter None
        raw_scanlines.extend(rgb[y * stride : (y + 1) * stride])
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    idat = zlib.compress(bytes(raw_scanlines), level=6)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(PNG_SIG + _png_chunk(b"IHDR", ihdr) + _png_chunk(b"IDAT", idat) + _png_chunk(b"IEND", b""))


def _resize_nearest(w: int, h: int, rgb: bytearray, new_w: int, new_h: int) -> bytearray:
    if w == new_w and h == new_h:
        return rgb
    out = bytearray(new_w * new_h * 3)
    for y in range(new_h):
        sy = min(h - 1, (y * h) // new_h)
        for x in range(new_w):
            sx = min(w - 1, (x * w) // new_w)
            si = (sy * w + sx) * 3
            di = (y * new_w + x) * 3
            out[di : di + 3] = rgb[si : si + 3]
    return out


def _draw_badge(canvas: bytearray, cw: int, ch: int, ox: int, oy: int, letter: str, scale: int = 3) -> None:
    glyph = GLYPHS[letter]
    bw = 5 * scale + 10
    bh = 7 * scale + 10
    for dy in range(bh):
        py = oy + dy
        if not (0 <= py < ch):
            continue
        for dx in range(bw):
            px = ox + dx
            if not (0 <= px < cw):
                continue
            di = (py * cw + px) * 3
            canvas[di : di + 3] = bytes((18, 24, 38))
    for gy, row in enumerate(glyph):
        for gx, ch_bit in enumerate(row):
            if ch_bit != "1":
                continue
            for sy in range(scale):
                py = oy + 5 + gy * scale + sy
                if not (0 <= py < ch):
                    continue
                for sx in range(scale):
                    px = ox + 5 + gx * scale + sx
                    if not (0 <= px < cw):
                        continue
                    di = (py * cw + px) * 3
                    canvas[di : di + 3] = bytes((248, 250, 252))


def stitch_side_by_side(left_path: Path, right_path: Path, out_path: Path) -> tuple[int, int]:
    """Stitch two PNGs side by side with a 6px neutral divider and A/B badges."""
    lw, lh, lrgb = read_png_rgb(left_path)
    rw, rh, rrgb = read_png_rgb(right_path)
    target_h = min(lh, rh)
    l_new_w = max(1, int(round(lw * target_h / lh)))
    r_new_w = max(1, int(round(rw * target_h / rh)))
    l_scaled = _resize_nearest(lw, lh, lrgb, l_new_w, target_h)
    r_scaled = _resize_nearest(rw, rh, rrgb, r_new_w, target_h)

    gap = 6
    cw = l_new_w + gap + r_new_w
    ch = target_h
    canvas = bytearray([24, 28, 36] * (cw * ch))

    for y in range(ch):
        l_row = l_scaled[y * l_new_w * 3 : (y + 1) * l_new_w * 3]
        r_row = r_scaled[y * r_new_w * 3 : (y + 1) * r_new_w * 3]
        dst_l = y * cw * 3
        canvas[dst_l : dst_l + l_new_w * 3] = l_row
        dst_r = (y * cw + l_new_w + gap) * 3
        canvas[dst_r : dst_r + r_new_w * 3] = r_row

    _draw_badge(canvas, cw, ch, 8, 8, "A")
    _draw_badge(canvas, cw, ch, l_new_w + gap + 8, 8, "B")
    write_png_rgb(out_path, cw, ch, canvas)
    return cw, ch


def build_blind_sheets(
    *,
    candidate_images: list[Path],
    reference_images: list[Path] | None,
    out_dir: Path,
    key_out: Path,
    round_name: str = "round1",
    seed: int = 42,
) -> dict[str, Any]:
    """Create leak-proof blind review PNG sheets and write the secret side key outside out_dir."""
    out_resolved = out_dir.resolve()
    key_resolved = key_out.resolve()

    # Enforce strict anti-leak boundary: key.json MUST NOT live inside out_dir!
    if key_resolved == out_resolved or out_resolved in key_resolved.parents:
        return {
            "ok": False,
            "errors": [
                {
                    "code": "KEY_LEAK_PATH",
                    "path": str(key_out),
                    "message": "Answer key_out must NOT be placed inside out_dir (would leak blind A/B assignment to judges).",
                }
            ],
        }

    if not candidate_images:
        return {"ok": False, "errors": [{"code": "NO_CANDIDATE_IMAGES", "message": "At least one candidate PNG is required"}]}

    out_resolved.mkdir(parents=True, exist_ok=True)
    rng = random.Random(seed)
    sheets: list[dict[str, Any]] = []
    key_entries: list[dict[str, Any]] = []

    if reference_images:
        if len(reference_images) != len(candidate_images):
            return {
                "ok": False,
                "errors": [
                    {
                        "code": "IMAGE_COUNT_MISMATCH",
                        "message": f"Candidate count ({len(candidate_images)}) != reference count ({len(reference_images)})",
                    }
                ],
            }
        for idx, (cand, ref) in enumerate(zip(candidate_images, reference_images), start=1):
            candidate_on_left = rng.choice([True, False])
            left, right = (cand, ref) if candidate_on_left else (ref, cand)
            out_name = f"{round_name}_sheet_{idx:02d}.png"
            out_path = out_resolved / out_name
            w, h = stitch_side_by_side(left, right, out_path)
            sheets.append({"sheet": out_name, "path": str(out_path), "dimensions": [w, h], "mode": "blind_ab"})
            key_entries.append(
                {
                    "sheet": out_name,
                    "candidate_side": "A" if candidate_on_left else "B",
                    "reference_side": "B" if candidate_on_left else "A",
                    "candidate_source": cand.name,
                    "reference_source": ref.name,
                }
            )
    else:
        # Reference-free neutral mode: copy with sanitized neutral names (never leak 'ours' or 'candidate')
        for idx, cand in enumerate(candidate_images, start=1):
            w, h, rgb = read_png_rgb(cand)
            out_name = f"{round_name}_view_{idx:02d}.png"
            out_path = out_resolved / out_name
            write_png_rgb(out_path, w, h, rgb)
            sheets.append({"sheet": out_name, "path": str(out_path), "dimensions": [w, h], "mode": "blind_solo"})
            key_entries.append({"sheet": out_name, "candidate_source": cand.name})

    key_payload = {
        "round": round_name,
        "seed": seed,
        "out_dir": str(out_resolved),
        "entries": key_entries,
    }
    key_resolved.parent.mkdir(parents=True, exist_ok=True)
    key_resolved.write_text(json.dumps(key_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    return {
        "ok": True,
        "round": round_name,
        "sheet_count": len(sheets),
        "out_dir": str(out_resolved),
        "key_out": str(key_resolved),
        "sheets": sheets,
        "errors": [],
    }


def _collect_pngs(paths_or_dir: list[str]) -> list[Path]:
    result: list[Path] = []
    for raw in paths_or_dir:
        p = Path(raw)
        if p.is_dir():
            result.extend(sorted(p.glob("*.png")))
        elif p.is_file():
            result.append(p)
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build leak-proof L3 blind review A/B PNG sheets (pure stdlib).")
    parser.add_argument("--candidate", nargs="+", required=True, help="Candidate PNG files or directory")
    parser.add_argument("--reference", nargs="*", default=None, help="Optional reference PNG files or directory for A/B blind pairing")
    parser.add_argument("--out-dir", type=Path, required=True, help="Neutral output directory given to blind judges")
    parser.add_argument("--key-out", type=Path, required=True, help="Path for answer key.json (MUST be outside --out-dir)")
    parser.add_argument("--round-name", type=str, default="round1")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args(argv)

    cands = _collect_pngs(args.candidate)
    refs = _collect_pngs(args.reference) if args.reference else None
    rep = build_blind_sheets(
        candidate_images=cands,
        reference_images=refs,
        out_dir=args.out_dir,
        key_out=args.key_out,
        round_name=args.round_name,
        seed=args.seed,
    )
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
