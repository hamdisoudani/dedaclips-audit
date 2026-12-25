import json
import subprocess
from pathlib import Path

ep = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep17_ferrari_fuel_sensor\audio")
SPEED = 1.10
FPS = 24

tmp = ep / "_ep17_fast.wav"
subprocess.run(
    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(ep / "ep17_master_audio.wav"), "-af", f"atempo={SPEED}", "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(tmp)],
    check=True,
)
p1 = subprocess.run(
    ["ffmpeg", "-y", "-hide_banner", "-i", str(tmp), "-af", "loudnorm=I=-13.9:TP=-1.0:LRA=7:print_format=json", "-f", "null", "-"],
    capture_output=True, text=True, check=True,
)
st = json.loads(p1.stderr[p1.stderr.rfind("{") : p1.stderr.rfind("}") + 1])
ln = (
    f"loudnorm=I=-13.9:TP=-1.0:LRA=7:"
    f"measured_I={st['input_i']}:measured_TP={st['input_tp']}:"
    f"measured_LRA={st['input_lra']}:measured_thresh={st['input_thresh']}:"
    f"offset={st['target_offset']}:linear=true"
)
subprocess.run(
    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(tmp), "-af", ln, "-ar", "48000", "-ac", "2", "-c:a", "pcm_s16le", str(ep / "ep17_master_audio.wav")],
    check=True,
)
tmp.unlink(missing_ok=True)

# Rescale shot_schedule.json cleanly to exact 24fps integer frame boundaries
sched = json.loads((ep / "shot_schedule.json").read_text(encoding="utf-8"))
new_shots = []
cur_f = 0
for s in sched["shots"]:
    nf = max(24, int(round(s["duration_frames"] / SPEED)))
    ns = dict(s)
    ns["start_frame"] = cur_f
    ns["end_frame"] = cur_f + nf
    ns["duration_frames"] = nf
    ns["start_sec"] = round(cur_f / FPS, 4)
    ns["end_sec"] = round((cur_f + nf) / FPS, 4)
    ns["duration_sec"] = round(nf / FPS, 4)
    new_shots.append(ns)
    cur_f += nf
sched["shots"] = new_shots
sched["total_frames"] = cur_f
sched["total_sec"] = round(cur_f / FPS, 4)
sched["max_internal_silence_ms"] = round(sched["max_internal_silence_ms"] / SPEED, 1)
(ep / "shot_schedule.json").write_text(json.dumps(sched, indent=2), encoding="utf-8")

# Rescale captions.json timestamps
caps = json.loads((ep / "captions.json").read_text(encoding="utf-8"))
for c, ns in zip(caps, new_shots):
    c["start_frame"] = ns["start_frame"]
    c["end_frame"] = ns["end_frame"]
    for w in c["words"]:
        w["start"] = round(w["start"] / SPEED, 3)
        w["end"] = round(w["end"] / SPEED, 3)
        w["frame"] = int(round(w["start"] * FPS))
(ep / "captions.json").write_text(json.dumps(caps, indent=2), encoding="utf-8")

print(f"Tightened to {sched['total_sec']}s ({cur_f}f @ {FPS}fps)")
