"""
Assemble Episode 19 final video:
1. Encode rendered PNG beats (beat01..beat09) -> video_montage/public/dedaclips/ep19/shot1..9.mp4
2. Render DedaClipsEp19 via Remotion (1080x1920, 24fps, bt709)
3. Scrub metadata cleanly -> ep19_upload_ready.mp4
4. Build 12-frame QA timeline -> qa/ep19_final_timeline.png
5. Run automated kill-gate verifier -> verify_ep_gates.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep19_toyota_suitcase_tank")
RENDERS_DIR = EP_DIR / "renders"
SCHED_JSON = EP_DIR / "audio" / "shot_schedule.json"
VM_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
DST_SHOTS = VM_DIR / "public" / "dedaclips" / "ep19"
RAW_MP4 = EP_DIR / "ep19_remotion_raw.mp4"
FINAL_MP4 = EP_DIR / "ep19_upload_ready.mp4"
GATE_PY = EP_DIR / "scripts" / "verify_ep_gates.py"


def main() -> int:
    sched = json.loads(SCHED_JSON.read_text(encoding="utf-8"))
    DST_SHOTS.mkdir(parents=True, exist_ok=True)
    # 2. Skip re-encoding shot1..9.mp4 if already encoded accurately
    for s in sched["shots"]:
        bid = s["shot_id"]
        out_shot = DST_SHOTS / f"shot{bid}.mp4"
        if out_shot.exists() and out_shot.stat().st_size > 100000:
            print(f"SKIP_EXISTING {out_shot.name} ({out_shot.stat().st_size} bytes)")
            continue
        bdir = RENDERS_DIR / f"beat{bid:02d}"
        pngs = sorted(bdir.glob("f_*.png"))
        if len(pngs) < s["durationFrames"]:
            print(f"ERROR: Beat {bid} has {len(pngs)} frames, expected {s['durationFrames']}")
            return 1
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-framerate", "24", "-start_number", "0",
             "-i", str(bdir / "f_%04d.png"),
             "-frames:v", str(s["durationFrames"]),
             "-c:v", "libx264", "-crf", "14", "-pix_fmt", "yuv420p",
             "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
             str(out_shot)],
            check=True,
        )
        print(f"ENCODED {out_shot.name} ({s['durationFrames']}f, {out_shot.stat().st_size} bytes)")

    npx_cmd = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    master_wav = EP_DIR / "audio" / "ep19_master_audio.wav"
    subprocess.run(
        [npx_cmd, "remotion", "render", "src/index.ts", "DedaClipsEp19", str(RAW_MP4),
         "--codec=h264", "--pixel-format=yuv420p", "--crf=18", "--color-space=bt709", "--muted"],
        cwd=str(VM_DIR),
        check=True,
    )

    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(RAW_MP4), "-i", str(master_wav),
         "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
         "-map_metadata", "-1",
         "-metadata:s:v:0", "encoder=", "-metadata:s:a:0", "encoder=",
         "-fflags", "+bitexact", "-movflags", "+faststart", str(FINAL_MP4)],
        check=True,
    )
    print(f"SCRUBBED MASTER: {FINAL_MP4} ({FINAL_MP4.stat().st_size} bytes)")

    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(FINAL_MP4)],
        text=True,
    ).strip())
    qa_dir = EP_DIR / "qa"
    qa_dir.mkdir(parents=True, exist_ok=True)
    tw, th = 360, 640
    sheet = Image.new("RGB", (4 * tw, 3 * th), (16, 16, 20))
    d = ImageDraw.Draw(sheet)
    for i in range(12):
        t = min(dur - 0.1, (i + 0.5) * dur / 12.0)
        tmp = qa_dir / f"_tl_{i:02d}.png"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", str(FINAL_MP4), "-frames:v", "1", str(tmp)], check=True)
        im = Image.open(tmp).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        x, y = (i % 4) * tw, (i // 4) * th
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + 90, y + 26], fill=(0, 0, 0))
        d.text((x + 8, y + 6), f"{t:.1f}s", fill=(255, 220, 90))
        tmp.unlink(missing_ok=True)
    tl_out = qa_dir / "ep19_final_timeline.png"
    sheet.save(tl_out)
    print(f"TIMELINE SAVED: {tl_out}")

    res = subprocess.run([sys.executable, str(GATE_PY), str(FINAL_MP4), str(SCHED_JSON)])
    return res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
