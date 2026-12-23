"""Deterministic MP4 video assembly from verified rendered frames (compute-render).

Consumes ONLY contract artifacts (`render-job.json` + verified frame sequence in `output_dir`).
Runs `collect_frames.collect_and_verify_frames()` first so missing, corrupt, or resolution-mismatched
frames are never silently muxed into a broken video. Encodes universal H.264 (`yuv420p`, `+faststart`)
via local `ffmpeg` using an explicit concat demuxer list (supports both contiguous and strided ranges).
Zero cross-skill references. Stdlib-only Python.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import collect_frames  # noqa: E402


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def discover_ffmpeg(explicit: str | None = None) -> str | None:
    """Locate ffmpeg executable via explicit path, PATH, or common Windows install paths."""
    if explicit:
        p = Path(explicit)
        if p.is_file():
            return str(p.resolve())
        found = shutil.which(explicit)
        if found:
            return found
        return None

    found = shutil.which("ffmpeg")
    if found:
        return found

    if sys.platform == "win32":
        local_app = Path.home() / "AppData" / "Local" / "Microsoft" / "WinGet" / "Packages"
        if local_app.is_dir():
            for cand in sorted(local_app.glob("Gyan.FFmpeg*/**/ffmpeg.exe"), reverse=True):
                if cand.is_file():
                    return str(cand)
        for root in (Path("C:/ffmpeg/bin/ffmpeg.exe"), Path("C:/Program Files/ffmpeg/bin/ffmpeg.exe")):
            if root.is_file():
                return str(root)
    return None


def _escape_concat_path(path: Path) -> str:
    # FFmpeg concat demuxer expects forward slashes and escaped single quotes
    posix = path.resolve().as_posix()
    return posix.replace("'", "'\\''")


def assemble_video(
    job_file: Path,
    *,
    output_mp4: Path | None = None,
    workspace_root: Path | None = None,
    fps: float = 24.0,
    crf: int = 16,
    preset: str = "medium",
    ffmpeg_bin: str | None = None,
    dry_run: bool = False,
    contracts_dir: Path | None = None,
) -> dict[str, Any]:
    """Verify all frames for render-job.json and assemble a universal H.264 MP4 video."""
    job_file = job_file.resolve()
    if not job_file.is_file():
        return {"ok": False, "errors": [{"code": "JOB_FILE_NOT_FOUND", "path": str(job_file), "message": "render-job.json not found"}]}

    if fps <= 0:
        return {"ok": False, "errors": [{"code": "INVALID_FPS", "path": "fps", "message": f"fps must be > 0, got {fps}"}]}

    # 1. Mandatory frame integrity & completeness gate via collect_frames.py
    col = collect_frames.collect_and_verify_frames(
        job_file,
        workspace_root=workspace_root,
        contracts_dir=contracts_dir,
    )
    if not col.get("ok"):
        return {
            "ok": False,
            "stage": "collect_frames_gate",
            "job_id": col.get("job_id", ""),
            "errors": col.get("errors")
            or [
                {
                    "code": "INCOMPLETE_OR_CORRUPT_FRAMES",
                    "path": str(col.get("output_dir", "")),
                    "message": (
                        f"Frame verification failed: missing={col.get('stats', {}).get('missing_count')}, "
                        f"corrupt={col.get('stats', {}).get('corrupt_count')}, "
                        f"res_mismatch={col.get('stats', {}).get('resolution_mismatch_count')}"
                    ),
                }
            ],
            "frame_verification": col.get("stats", {}),
        }

    frames_list = sorted(col["frames"], key=lambda r: int(r["frame"]))
    if not frames_list:
        return {
            "ok": False,
            "stage": "collect_frames_gate",
            "job_id": col.get("job_id", ""),
            "errors": [{"code": "NO_FRAMES_TO_ASSEMBLE", "path": str(col.get("output_dir", "")), "message": "Zero verified frames found"}],
        }

    frames_dir = Path(col["output_dir"]).resolve()
    job_id = str(col["job_id"])
    target_mp4 = (output_mp4 or (frames_dir.parent / f"{job_id}.mp4")).resolve()
    frame_duration = 1.0 / float(fps)
    duration_seconds = round(len(frames_list) / float(fps), 3)
    expected_res = col.get("expected_resolution", [0, 0])

    ff = discover_ffmpeg(ffmpeg_bin)
    if ff is None and not dry_run:
        return {
            "ok": False,
            "stage": "ffmpeg_discovery",
            "job_id": job_id,
            "errors": [
                {
                    "code": "FFMPEG_NOT_FOUND",
                    "path": str(ffmpeg_bin or "ffmpeg"),
                    "message": "ffmpeg executable not found. Install ffmpeg or pass --ffmpeg-bin <path>.",
                }
            ],
        }

    cmd_preview = [
        ff or "ffmpeg",
        "-y",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        "<concat_list.txt>",
        "-fps_mode",
        "cfr",
        "-r",
        f"{float(fps):g}",
        "-c:v",
        "libx264",
        "-pix_fmt",
        "yuv420p",
        "-crf",
        str(int(crf)),
        "-preset",
        str(preset),
        "-movflags",
        "+faststart",
        str(target_mp4),
    ]

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "job_id": job_id,
            "output_mp4": str(target_mp4),
            "fps": float(fps),
            "frame_count": len(frames_list),
            "duration_seconds": duration_seconds,
            "resolution": expected_res,
            "crf": int(crf),
            "preset": preset,
            "ffmpeg_bin": ff,
            "command_preview": cmd_preview,
            "errors": [],
        }

    # 2. Build deterministic concat demuxer script & run ffmpeg inside guaranteed try/finally cleanup
    scratch = Path(tempfile.mkdtemp(prefix="specbuilder_ffmpeg_"))
    t0 = time.monotonic()
    errors: list[dict[str, Any]] = []
    ffmpeg_version = ""
    try:
        concat_lines: list[str] = []
        for rec in frames_list:
            fp = frames_dir / rec["file"]
            concat_lines.append(f"file '{_escape_concat_path(fp)}'")
            concat_lines.append(f"duration {frame_duration:.9f}")
        # FFmpeg concat demuxer spec requires repeating the last frame without duration
        last_fp = frames_dir / frames_list[-1]["file"]
        concat_lines.append(f"file '{_escape_concat_path(last_fp)}'")

        concat_file = scratch / "frames_concat.txt"
        concat_file.write_text("\n".join(concat_lines) + "\n", encoding="utf-8")

        target_mp4.parent.mkdir(parents=True, exist_ok=True)
        cmd = [
            ff,  # type: ignore[list-item]
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "concat",
            "-safe",
            "0",
            "-i",
            str(concat_file),
            "-fps_mode",
            "cfr",
            "-r",
            f"{float(fps):g}",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-crf",
            str(int(crf)),
            "-preset",
            str(preset),
            "-movflags",
            "+faststart",
            str(target_mp4),
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        if proc.returncode != 0 or not target_mp4.is_file() or target_mp4.stat().st_size == 0:
            errors.append(
                {
                    "code": "FFMPEG_ENCODE_FAILED",
                    "path": str(target_mp4),
                    "message": f"ffmpeg failed (rc={proc.returncode}): {(proc.stderr or proc.stdout).strip()[-1000:]}",
                }
            )
        else:
            ver_proc = subprocess.run([ff, "-version"], capture_output=True, text=True, check=False)  # type: ignore[list-item]
            if ver_proc.returncode == 0 and ver_proc.stdout:
                ffmpeg_version = ver_proc.stdout.splitlines()[0].strip()
    finally:
        if scratch.exists():
            shutil.rmtree(scratch, ignore_errors=True)

    encode_seconds = round(time.monotonic() - t0, 3)
    size_bytes = target_mp4.stat().st_size if target_mp4.is_file() else 0
    mp4_sha = _sha256_file(target_mp4) if (not errors and size_bytes > 0) else ""

    return {
        "ok": len(errors) == 0 and not scratch.exists(),
        "dry_run": False,
        "job_id": job_id,
        "output_mp4": str(target_mp4),
        "size_bytes": size_bytes,
        "size_mb": round(size_bytes / (1024 * 1024), 4),
        "sha256": mp4_sha,
        "fps": float(fps),
        "frame_count": len(frames_list),
        "duration_seconds": duration_seconds,
        "resolution": expected_res,
        "codec": "h264_yuv420p",
        "crf": int(crf),
        "preset": preset,
        "encode_seconds": encode_seconds,
        "ffmpeg_version": ffmpeg_version,
        "workspace_cleaned": not scratch.exists(),
        "errors": errors,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Assemble verified rendered frames into an H.264 MP4 video.")
    parser.add_argument("job_file", type=Path, help="Path to render-job.json")
    parser.add_argument("--output-mp4", type=Path, default=None, help="Output .mp4 path (default: <output_dir>/../<job_id>.mp4)")
    parser.add_argument("--workspace-root", type=Path, default=None)
    parser.add_argument("--fps", type=float, default=24.0, help="Frames per second (default: 24)")
    parser.add_argument("--crf", type=int, default=16, help="x264 CRF quality (lower=sharper, default: 16)")
    parser.add_argument("--preset", type=str, default="medium", help="x264 encoding preset (default: medium)")
    parser.add_argument("--ffmpeg-bin", type=str, default=None, help="Explicit ffmpeg binary path")
    parser.add_argument("--dry-run", action="store_true", help="Verify frames & preview ffmpeg command without encoding")
    parser.add_argument("--report-json", type=Path, default=None, help="Optional JSON report output path")
    parser.add_argument("--contracts-dir", type=Path, default=None)
    args = parser.parse_args(argv)

    rep = assemble_video(
        args.job_file,
        output_mp4=args.output_mp4,
        workspace_root=args.workspace_root,
        fps=args.fps,
        crf=args.crf,
        preset=args.preset,
        ffmpeg_bin=args.ffmpeg_bin,
        dry_run=args.dry_run,
        contracts_dir=args.contracts_dir,
    )
    payload = json.dumps(rep, ensure_ascii=False, indent=2)
    if args.report_json is not None:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        args.report_json.write_text(payload + "\n", encoding="utf-8")
    print(payload)
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
