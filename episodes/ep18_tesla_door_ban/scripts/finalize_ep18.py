"""
Assemble Episode 18 final video:
1. Flatten rendered PNG frames (beat01..beat09) into video_montage/public/ep18/frames/f_XXXX.png
2. Render DedaClipsEp18 via Remotion (1080x1920, 24fps, bt709, high bitrate)
3. Scrub metadata cleanly -> ep18_upload_ready.mp4
4. Generate 12-frame QA timeline -> qa/ep18_final_timeline.png
5. Run automated kill-gate verifier -> verify_ep_gates.py
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageDraw

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep18_tesla_door_ban")
RENDERS_DIR = EP_DIR / "renders"
VM_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
DST_FRAMES = VM_DIR / "public" / "ep18" / "frames"
RAW_MP4 = EP_DIR / "ep18_remotion_raw.mp4"
FINAL_MP4 = EP_DIR / "ep18_upload_ready.mp4"
CAPS_JSON = EP_DIR / "audio" / "captions.json"
GATE_PY = EP_DIR / "scripts" / "verify_ep_gates.py"


def main() -> int:
    DST_FRAMES.mkdir(parents=True, exist_ok=True)
    # Copy rendered beat frames into flat public folder
    count = 0
    for bdir in sorted(RENDERS_DIR.glob("beat*")):
        for fp in sorted(bdir.glob("f_*.png")):
            shutil.copy2(fp, DST_FRAMES / fp.name)
            count += 1
    print(f"STAGED {count} frames -> {DST_FRAMES}")
    if count < 800:
        print("ERROR: Fewer than 800 rendered frames!")
        return 1

    # Render via Remotion CLI
    npx_cmd = shutil.which("npx.cmd") or shutil.which("npx") or "npx"
    subprocess.run(
        [npx_cmd, "remotion", "render", "src/index.ts", "DedaClipsEp18", str(RAW_MP4),
         "--codec=h264", "--pixel-format=yuv420p", "--crf=18", "--audio-bitrate=192k", "--color-space=bt709"],
        cwd=str(VM_DIR),
        check=True,
    )

    # Metadata scrub + faststart
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(RAW_MP4),
         "-c", "copy", "-map_metadata", "-1",
         "-metadata:s:v:0", "encoder=", "-metadata:s:a:0", "encoder=",
         "-fflags", "+bitexact", "-movflags", "+faststart", str(FINAL_MP4)],
        check=True,
    )
    print(f"SCRUBBED MASTER: {FINAL_MP4} ({FINAL_MP4.stat().st_size} bytes)")

    # Build 12-frame QA timeline from final decoded MP4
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
        im = Image.open(tmp).convert("RGB").resize((tw, th), Image.LANCZOS)
        x, y = (i % 4) * tw, (i // 4) * th
        sheet.paste(im, (x, y))
        d.rectangle([x, y, x + 90, y + 26], fill=(0, 0, 0))
        d.text((x + 8, y + 6), f"{t:.1f}s", fill=(255, 220, 90))
        tmp.unlink(missing_ok=True)
    tl_out = qa_dir / "ep18_final_timeline.png"
    sheet.save(tl_out)
    print(f"TIMELINE SAVED: {tl_out}")

    # Run automated kill-gate verifier
    res = subprocess.run([sys.executable, str(GATE_PY), str(FINAL_MP4), str(CAPS_JSON)])
    return res.returncode


if __name__ == "__main__":
    raise SystemExit(main())
