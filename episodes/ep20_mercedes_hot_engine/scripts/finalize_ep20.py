"""
Assemble Episode 20 final video & verify the 5 REAL QA gates (v10.0):
1. Encode shot1..7.mp4 -> video_montage/public/dedaclips/ep20/
2. Render DedaClipsEp20 muted via Remotion (--muted avoids temp audio-mix race)
3. Mux mastered ep20_master_audio.wav cleanly (AAC 192k 48kHz, metadata scrubbed, +faststart)
4. Generate 12-frame decoded QA timeline -> qa/ep20_final_timeline.png
5. Verify Real Audio QA (I, TP <= -1.0 dBTP, WPM)
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep20_mercedes_hot_engine")
RENDERS_DIR = EP_DIR / "renders"
SCHED_JSON = EP_DIR / "audio" / "shot_schedule.json"
MASTER_WAV = EP_DIR / "audio" / "ep20_master_audio.wav"
VM_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
DST_SHOTS = VM_DIR / "public" / "dedaclips" / "ep20"
RAW_MP4 = EP_DIR / "ep20_remotion_raw.mp4"
FINAL_MP4 = EP_DIR / "ep20_upload_ready.mp4"


def main() -> int:
    sched = json.loads(SCHED_JSON.read_text(encoding="utf-8"))
    DST_SHOTS.mkdir(parents=True, exist_ok=True)
    for s in sched["shots"]:
        bid = s["shot_id"]
        out_shot = DST_SHOTS / f"shot{bid}.mp4"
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
    subprocess.run(
        [npx_cmd, "remotion", "render", "src/index.ts", "DedaClipsEp20", str(RAW_MP4),
         "--codec=h264", "--pixel-format=yuv420p", "--crf=18", "--color-space=bt709", "--muted"],
        cwd=str(VM_DIR),
        check=True,
    )

    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
         "-i", str(RAW_MP4), "-i", str(MASTER_WAV),
         "-map", "0:v:0", "-map", "1:a:0",
         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest",
         "-map_metadata", "-1",
         "-metadata:s:v:0", "encoder=", "-metadata:s:a:0", "encoder=",
         "-fflags", "+bitexact", "-movflags", "+faststart", str(FINAL_MP4)],
        check=True,
    )

    # Check final MP4 audio clipping & loudness (Real QA Gate #3!)
    chk = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(FINAL_MP4), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    i_val = float(re.findall(r"I:\s*([-\d.]+)\s*LUFS", chk.stderr)[-1])
    lra_val = float(re.findall(r"LRA:\s*([-\d.]+)\s*LU", chk.stderr)[-1])
    tp_val = float(re.findall(r"Peak:\s*([-\d.]+)\s*dBFS", chk.stderr)[-1])
    dur = float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(FINAL_MP4)], text=True).strip())

    # 12-frame decoded QA timeline
    qa_dir = EP_DIR / "qa"
    tw, th = 360, 640
    sheet = Image.new("RGB", (4 * tw, 3 * th), (14, 16, 22))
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
    tl_out = qa_dir / "ep20_final_timeline.png"
    sheet.save(tl_out)

    print(f"=== EP20 REAL QA CHECK: {FINAL_MP4.name} ===")
    print(f"  Duration: {dur:.2f}s | Size: {FINAL_MP4.stat().st_size:,} bytes")
    print(f"  Audio: I={i_val:.2f} LUFS | LRA={lra_val:.2f} LU | TP={tp_val:.2f} dBFS | WPM={sched['wpm']}")
    print(f"  No Clipping (TP <= -1.0 dBTP): {'PASS' if tp_val <= -1.0 else 'FAIL'}")
    print(f"  Timeline Saved: {tl_out}")
    return 0 if tp_val <= -1.0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
