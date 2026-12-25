import json
from pathlib import Path

ep_audio = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep17_ferrari_fuel_sensor\audio")
sched = json.loads((ep_audio / "shot_schedule.json").read_text(encoding="utf-8"))
caps = json.loads((ep_audio / "captions.json").read_text(encoding="utf-8"))

lines = [
    f"export const EP17_FPS = {sched['fps']};",
    f"export const EP17_TOTAL_FRAMES = {sched['total_frames']};",
    "",
    "export interface Ep17Shot {",
    "  shot_id: number;",
    "  name: string;",
    "  startFrame: number;",
    "  endFrame: number;",
    "  durationFrames: number;",
    "  startSec: number;",
    "  endSec: number;",
    "}",
    "",
    "export interface Ep17Word {",
    "  text: string;",
    "  startMs: number;",
    "  endMs: number;",
    "  shotId: number;",
    "}",
    "",
    "export const EP17_SHOTS: Ep17Shot[] = [",
]
for s in sched["shots"]:
    lines.append(
        f'  {{ shot_id: {s["shot_id"]}, name: "{s["name"]}", startFrame: {s["start_frame"]}, endFrame: {s["end_frame"]}, durationFrames: {s["duration_frames"]}, startSec: {s["start_sec"]}, endSec: {s["end_sec"]} }},'
    )
lines.extend([
    "];",
    "",
    "export const EP17_WORDS: Ep17Word[] = [",
])
for c in caps:
    sid = c["shot_id"]
    for w in c["words"]:
        txt = w["word"].strip().replace("\\", "").replace('"', '\\"')
        st = int(round(w["start"] * 1000))
        en = int(round(w["end"] * 1000))
        lines.append(f'  {{ text: "{txt}", startMs: {st}, endMs: {en}, shotId: {sid} }},')
lines.append("];")
lines.append("")

out = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage\src\data\ep17Data.ts")
out.write_text("\n".join(lines), encoding="utf-8")
print(f"Wrote {out} | shots={len(sched['shots'])} | total_frames={sched['total_frames']} | total_sec={sched['total_sec']}")
for s in sched["shots"]:
    print(f"  Beat {s['shot_id']:2d}: f={s['start_frame']:3d}..{s['end_frame']:3d} ({s['duration_frames']:2d}f)")
