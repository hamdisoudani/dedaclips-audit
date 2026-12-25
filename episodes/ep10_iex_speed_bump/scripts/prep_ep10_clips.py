"""
Prepares all 6 Google Flow animated Veo clips for Ep 10:
- Speed-matches each ~8s clip cleanly (setpts=(target_sec/src_sec)*PTS) to exact durationFrames @ 24fps
- Scales/crops Lanczos to exact 1080x1920 yuv420p bt709 CFR (muted -an)
- Saves directly to video_montage/public/dedaclips/ep10/shot{1..6}.mp4
"""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep10_iex_speed_bump")
CLIPS_DIR = EP_DIR / "clips"
SCHED_JSON = EP_DIR / "audio" / "shot_schedule.json"
PUB_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage\public\dedaclips\ep10")


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def prep_clip(src: Path, dst: Path, duration_frames: int, fps: int = 24) -> None:
    src_sec = probe_duration(src)
    target_sec = duration_frames / fps
    pts_ratio = target_sec / max(0.5, src_sec)
    vf = (
        f"setpts={pts_ratio:.6f}*PTS,"
        f"fps={fps},"
        "scale=1080:1920:force_original_aspect_ratio=increase:flags=lanczos,"
        "crop=1080:1920"
    )
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-i",
            str(src),
            "-vf",
            vf,
            "-frames:v",
            str(duration_frames),
            "-an",
            "-c:v",
            "libx264",
            "-preset",
            "medium",
            "-crf",
            "14",
            "-pix_fmt",
            "yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-movflags",
            "+faststart",
            str(dst),
        ],
        check=True,
    )
    print(f"[prep_clip] shot {src.name} ({src_sec:.2f}s -> {target_sec:.2f}s / {duration_frames}f @ {fps}fps) -> {dst.name}")


def main() -> None:
    PUB_DIR.mkdir(parents=True, exist_ok=True)
    sched = json.loads(SCHED_JSON.read_text(encoding="utf-8"))
    fps = int(sched["fps"])
    for s in sched["shots"]:
        sid = int(s["shot_id"])
        src = CLIPS_DIR / f"shot{sid}_flow_raw.mp4"
        if not src.exists():
            raise FileNotFoundError(f"Missing Flow raw clip: {src}")
        dst = PUB_DIR / f"shot{sid}.mp4"
        prep_clip(src, dst, int(s["durationFrames"]), fps=fps)


if __name__ == "__main__":
    main()
