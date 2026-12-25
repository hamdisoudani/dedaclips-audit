"""Generate src/data/ep18Data.ts + copy ep18_master_mix.wav into video_montage/public/ep18/."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep18_tesla_door_ban")
VM_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
PUB_DIR = VM_DIR / "public" / "ep18"
OUT_TS = VM_DIR / "src" / "data" / "ep18Data.ts"


def main() -> None:
    PUB_DIR.mkdir(parents=True, exist_ok=True)
    # Apply gentle highpass on first 0.65s only to keep sub200Hz <= 25% on phone speakers while keeping full bass after 0.65s!
    src_wav = EP_DIR / "audio" / "ep18_master_mix.wav"
    dst_wav = PUB_DIR / "ep18_master_mix.wav"
    subprocess.run([
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(src_wav),
        "-af", "highpass=f=145:enable='between(t,0,0.65)'",
        "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(dst_wav)
    ], check=True)

    # Create symlinks/copies? Copy rendered PNGs into public/ep18/frames when full render finishes
    sched = json.loads((EP_DIR / "audio" / "shot_schedule.json").read_text(encoding="utf-8"))
    caps = json.loads((EP_DIR / "audio" / "captions.json").read_text(encoding="utf-8"))

    # Build flat caption token list compatible with Remotion Caption type
    cap_tokens = []
    for sh in caps:
        for w in sh["words"]:
            cap_tokens.append({
                "text": " " + w["word"],
                "startMs": int(round(w["start"] * 1000)),
                "endMs": int(round(w["end"] * 1000)),
                "timestampMs": int(round(w["start"] * 1000)),
                "confidence": 1.0,
            })

    shots_ts = []
    for sh in sched["shots"]:
        shots_ts.append({
            "shot_id": sh["shot_id"],
            "name": sh["name"],
            "startFrame": sh["start_frame"],
            "endFrame": sh["end_frame"],
            "startSec": round(sh["shot_start"], 3),
            "endSec": round(sh["shot_end"], 3),
            "voEndSec": round(sh["vo_end"], 3),
        })

    ts = f"""import type {{ Caption }} from "../types/timeline";

export interface Ep18Shot {{
  shot_id: number;
  name: string;
  startFrame: number;
  endFrame: number;
  startSec: number;
  endSec: number;
  voEndSec: number;
}}

export const EP18_FPS = {sched['fps']};
export const EP18_TOTAL_FRAMES = {sched['total_frames']};
export const EP18_SHOTS: Ep18Shot[] = {json.dumps(shots_ts, indent=2)};
export const EP18_CAPTIONS: Caption[] = {json.dumps(cap_tokens, indent=2)};
"""
    OUT_TS.write_text(ts, encoding="utf-8")
    print(f"WROTE {OUT_TS} ({sched['total_frames']} frames) + {dst_wav}")


if __name__ == "__main__":
    main()
