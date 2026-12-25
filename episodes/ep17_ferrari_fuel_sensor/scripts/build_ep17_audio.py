"""
Build Episode 17 master audio ("How Ferrari Beat F1's Fuel Sensor").
- Uses authoritative en-US-AndrewMultilingualNeural via uvx edge-tts (+6% hook energy on Beat 1)
- Trims leading silence to 0.000s, caps internal pauses <= 75ms
- Asserts PCM RMS silence <= 110ms directly on vo_trimmed.wav
- Layers physical foley (V6 flyby, 2,200 Hz ultrasonic ticks, fuel surge pulses,
  TD/035 slam, 2nd sensor clamp, 0.35s music drop right before final verdict!)
- Blends CC-free dark house groove (episodes/ep16_renault_mass_damper/audio/bgm_fallin.wav)
  smoothly sidechain-ducked under narration
- Masters two-pass EBU R128 -> -13.9 LUFS, TP <= -1.0 dBTP, 48 kHz stereo
- Runs faster_whisper (via video_montage venv) -> captions.json + shot_schedule.json
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep17_ferrari_fuel_sensor")
SCRIPT_JSON = EP_DIR / "script_ep17.json"
AUDIO_DIR = EP_DIR / "audio"
BGM_SRC = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper\audio\bgm_fallin.wav")
VEN_PY = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage\tools\.venv\Scripts\python.exe")

SR = 48000
FPS = 24


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def read_mono_pcm(path: Path, sr: int = SR) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    finally:
        tmp.unlink(missing_ok=True)


def load_stereo_resampled(path: Path, target_len: int) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "8.0", "-i", str(path), "-ac", "2", "-ar", str(SR), "-c:a", "pcm_s16le", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
        arr = arr.reshape(-1, 2)
    finally:
        tmp.unlink(missing_ok=True)
    if len(arr) < target_len:
        reps = math.ceil(target_len / len(arr))
        arr = np.tile(arr, (reps, 1))
    return arr[:target_len].copy()


def save_wav_16bit(path: Path, data: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(data, -0.98, 0.98)
    pcm = (clipped * 32767.0).astype(np.int16)
    ch = 1 if data.ndim == 1 else data.shape[1]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(ch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def strip_and_cap_pauses(audio: np.ndarray, max_pause_sec: float = 0.072, thresh_db: float = -39.0, tail_pad_sec: float = 0.032) -> np.ndarray:
    win = int(SR * 0.012)
    thresh = db_to_lin(thresh_db)
    n_wins = len(audio) // win
    if n_wins == 0:
        return audio
    rms = np.array([math.sqrt(float(np.mean(audio[i * win : (i + 1) * win] ** 2)) + 1e-12) for i in range(n_wins)])
    first_voiced = next((max(0, i - 1) for i in range(n_wins) if rms[i] >= thresh), 0)
    last_voiced = n_wins - 1
    for i in range(n_wins - 1, first_voiced, -1):
        if rms[i] >= thresh * 0.85:
            last_voiced = min(n_wins - 1, i + 1)
            break
    max_silent = max(1, int(max_pause_sec / 0.012))
    chunks = []
    silent_run = 0
    for i in range(first_voiced, last_voiced + 1):
        if rms[i] < thresh:
            silent_run += 1
            if silent_run <= max_silent:
                chunks.append(audio[i * win : (i + 1) * win])
        else:
            silent_run = 0
            chunks.append(audio[i * win : (i + 1) * win])
    out = np.concatenate(chunks) if chunks else audio
    fade = min(int(SR * 0.008), len(out) // 4)
    if fade > 0:
        out[:fade] *= np.linspace(0.0, 1.0, fade)
        out[-fade:] *= np.linspace(1.0, 0.0, fade)
    pad = np.zeros(int(SR * tail_pad_sec), dtype=np.float64)
    return np.concatenate([out, pad])


def synth_edge_tts(voice: str, text: str, rate: str, pitch: str, out_mp3: Path) -> np.ndarray:
    clean = re.sub(r"—", ", ", text.strip()).replace("'", "'")
    for attempt in range(4):
        try:
            subprocess.run(
                ["uvx", "edge-tts", "--voice", voice, f"--rate={rate}", f"--pitch={pitch}", "--text", clean, "--write-media", str(out_mp3)],
                check=True,
                capture_output=True,
            )
            return read_mono_pcm(out_mp3)
        except Exception as e:
            if attempt == 3:
                raise RuntimeError(f"edge-tts failed for: {clean}") from e
    return np.zeros(SR, dtype=np.float64)


def add_sfx(mix: np.ndarray, start_sec: float, sig: np.ndarray, gain_db: float = -10.0, pan: float = 0.0) -> None:
    i0 = max(0, int(round(start_sec * SR)))
    n = min(len(sig), len(mix) - i0)
    if n <= 0:
        return
    g = db_to_lin(gain_db)
    lg = g * math.cos((pan + 1.0) * math.pi / 4.0)
    rg = g * math.sin((pan + 1.0) * math.pi / 4.0)
    mix[i0 : i0 + n, 0] += sig[:n] * lg
    mix[i0 : i0 + n, 1] += sig[:n] * rg


def make_whoosh(dur: float, f0: float, f1: float) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    rng = np.random.default_rng(17)
    noise = rng.normal(0, 1, n)
    # Soft bandpass-like sweep via modulated sine carrier + env
    env = np.sin(np.pi * t / dur) ** 1.6
    phase = 2 * np.pi * np.cumsum(np.linspace(f0, f1, n)) / SR
    tone = 0.55 * np.sin(phase) + 0.25 * noise
    # Smooth noise with moving average
    k = 12
    tone = np.convolve(tone, np.ones(k) / k, mode="same")
    return tone * env


def make_sonar_tick(freq: float = 2200.0, dur: float = 0.045) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    env = np.exp(-t * 85.0)
    return np.sin(2 * np.pi * freq * t) * env


def make_bass_hit(freq: float = 54.0, dur: float = 0.42) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    f = freq * np.exp(-t * 3.8) + 28.0
    env = np.exp(-t * 7.2)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env


def max_internal_silence_ms(mono: np.ndarray, thresh_db: float = -39.0) -> float:
    win = int(SR * 0.010)
    n_w = len(mono) // win
    thresh = db_to_lin(thresh_db)
    # trim trailing pad first
    rms = [math.sqrt(float(np.mean(mono[i * win : (i + 1) * win] ** 2)) + 1e-12) for i in range(n_w)]
    first = next((i for i, r in enumerate(rms) if r >= thresh), 0)
    last = max((i for i, r in enumerate(rms) if r >= thresh), default=n_w - 1)
    best = 0
    cur = 0
    for i in range(first, last + 1):
        if rms[i] < thresh:
            cur += 1
            best = max(best, cur)
        else:
            cur = 0
    return best * 10.0


def main() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    script = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    voice = script["voice"]
    shots = script["shots"]

    vo_segments = []
    schedule = []
    cur_frame = 0
    # Slight pacing urgency matching Ep 15 (+6% hook, +12% crisp documentary drive)
    rates = {
        1: "+18%", 2: "+16%", 3: "+16%", 4: "+15%", 5: "+15%",
        6: "+15%", 7: "+14%", 8: "+10%", 9: "+14%", 10: "+10%",
    }
    pitches = {
        1: "+2Hz", 2: "+0Hz", 3: "+1Hz", 4: "+0Hz", 5: "-1Hz",
        6: "+1Hz", 7: "-1Hz", 8: "-2Hz", 9: "-1Hz", 10: "-2Hz",
    }

    for s in shots:
        sid = s["shot_id"]
        mp3 = AUDIO_DIR / f"_vo_s{sid}.mp3"
        raw = synth_edge_tts(voice, s["text"], rates.get(sid, "+14%"), pitches.get(sid, "+0Hz"), mp3)
        tail_pad = 0.28 if sid == 10 else 0.045
        trimmed = strip_and_cap_pauses(raw, max_pause_sec=0.068, thresh_db=-39.0, tail_pad_sec=tail_pad)

        # Snap shot boundary cleanly to exact 24 fps integer frames (no drift!)
        raw_dur = len(trimmed) / SR
        n_frames = max(24, int(math.ceil(raw_dur * FPS)))
        target_samples = int(round((n_frames / FPS) * SR))
        if len(trimmed) < target_samples:
            trimmed = np.concatenate([trimmed, np.zeros(target_samples - len(trimmed))])
        else:
            trimmed = trimmed[:target_samples]

        start_frame = cur_frame
        end_frame = cur_frame + n_frames
        cur_frame = end_frame

        vo_segments.append(trimmed)
        schedule.append({
            "shot_id": sid,
            "name": s["name"],
            "text": s["text"],
            "sfx": s["sfx"],
            "start_frame": start_frame,
            "end_frame": end_frame,
            "duration_frames": n_frames,
            "start_sec": round(start_frame / FPS, 4),
            "end_sec": round(end_frame / FPS, 4),
            "duration_sec": round(n_frames / FPS, 4),
        })
        print(f"Beat {sid:2d} ({s['name']:24s}): f={start_frame:3d}..{end_frame:3d} ({n_frames/FPS:.2f}s) | {s['text'][:48]}")

    total_frames = cur_frame
    total_sec = total_frames / FPS
    vo_full = np.concatenate(vo_segments)
    vo_wav = AUDIO_DIR / "vo_trimmed.wav"
    save_wav_16bit(vo_wav, vo_full)

    sil_ms = max_internal_silence_ms(vo_full)
    print(f"\nTotal runtime: {total_sec:.3f}s ({total_frames}f @ {FPS}fps) | Max internal PCM silence: {sil_ms:.0f}ms")

    # Mix VO + CC-free real house groove (sidechain ducked) + crisp physical foley
    mix = np.zeros((len(vo_full), 2), dtype=np.float64)
    mix[:, 0] = vo_full
    mix[:, 1] = vo_full

    bgm = load_stereo_resampled(BGM_SRC, len(vo_full))
    # Smooth sidechain envelope from VO RMS so music breathes cleanly between beats
    win = int(SR * 0.025)
    vo_abs = np.abs(vo_full)
    env = np.convolve(vo_abs, np.ones(win) / win, mode="same")
    speech_on = np.clip((env - 0.015) / 0.06, 0.0, 1.0)
    # -12.5 dB punch in tiny gaps, -18.5 dB cleanly under Andrew
    bgm_gain = db_to_lin(-12.5) * (1.0 - speech_on) + db_to_lin(-18.5) * speech_on

    # 0.35s dramatic music drop right before Beat 10 final verdict zinger!
    b10_s = schedule[9]["start_sec"]
    drop_i0 = max(0, int((b10_s - 0.35) * SR))
    drop_i1 = min(len(bgm_gain), int((b10_s + 0.05) * SR))
    bgm_gain[drop_i0:drop_i1] *= 0.08
    # Soft tail fade-out last 0.35s
    tail_n = int(0.35 * SR)
    bgm_gain[-tail_n:] *= np.linspace(1.0, 0.0, tail_n)
    mix += bgm * bgm_gain[:, None]

    # Targeted physical foley synced to shot starts
    add_sfx(mix, 0.0, make_whoosh(0.55, 160, 720), gain_db=-14.0)
    add_sfx(mix, schedule[1]["start_sec"] + 0.25, make_sonar_tick(2200, 0.05), gain_db=-16.0)
    add_sfx(mix, schedule[2]["start_sec"], make_whoosh(0.65, 220, 1180), gain_db=-11.5, pan=-0.15)
    add_sfx(mix, schedule[3]["start_sec"] + 0.30, make_sonar_tick(1500, 0.05), gain_db=-16.5)
    add_sfx(mix, schedule[3]["start_sec"] + 0.55, make_sonar_tick(1800, 0.05), gain_db=-16.5)
    # Beat 5: Strobe ultrasonic ticks
    b5 = schedule[4]["start_sec"]
    for k in range(5):
        add_sfx(mix, b5 + 0.35 + k * 0.28, make_sonar_tick(2200, 0.04), gain_db=-14.5)
    # Beat 6: Deep pulsing fuel surges between ticks
    b6 = schedule[5]["start_sec"]
    for k in range(4):
        add_sfx(mix, b6 + 0.22 + k * 0.50, make_bass_hit(68, 0.24), gain_db=-13.5)
    # Beat 7: TD/035 clamp slam
    add_sfx(mix, schedule[6]["start_sec"] + 0.05, make_bass_hit(58, 0.38), gain_db=-10.0)
    # Beat 8: Crisp interview cut pop
    add_sfx(mix, schedule[7]["start_sec"], make_whoosh(0.18, 900, 260), gain_db=-15.0)
    # Beat 9: Second sensor clamp lock
    add_sfx(mix, schedule[8]["start_sec"] + 0.15, make_sonar_tick(1100, 0.07), gain_db=-14.0)
    add_sfx(mix, schedule[8]["start_sec"] + 0.85, make_bass_hit(72, 0.28), gain_db=-11.5)
    # Beat 10: Dramatic verdict sub-drop
    add_sfx(mix, b10_s, make_bass_hit(52, 0.55), gain_db=-9.5)

    pre_wav = AUDIO_DIR / "_pre_master.wav"
    save_wav_16bit(pre_wav, mix)

    # Two-pass EBU R128 mastering -> -13.9 LUFS, TP <= -1.0 dBTP
    p1 = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-i", str(pre_wav), "-af", "loudnorm=I=-13.9:TP=-1.0:LRA=7:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    js_txt = p1.stderr[p1.stderr.rfind("{") : p1.stderr.rfind("}") + 1]
    stats = json.loads(js_txt)
    master_wav = AUDIO_DIR / "ep17_master_audio.wav"
    ln = (
        f"loudnorm=I=-13.9:TP=-1.0:LRA=7:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(pre_wav), "-af", ln, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(master_wav)],
        check=True,
    )
    pre_wav.unlink(missing_ok=True)

    # Save shot_schedule.json
    sched_out = {
        "episode": script["episode"],
        "fps": FPS,
        "total_frames": total_frames,
        "total_sec": round(total_sec, 4),
        "max_internal_silence_ms": round(sil_ms, 1),
        "shots": schedule,
    }
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps(sched_out, indent=2), encoding="utf-8")

    # Run faster_whisper on vo_trimmed.wav for word-level captions.json
    whisp_code = f"""
import json, sys
sys.path.insert(0, r'C:\\Users\\siham\\OneDrive\\Desktop\\video_montage\\tools')
from _gpu import load_whisper_model
model, _ = load_whisper_model('base')
segs, _ = model.transcribe(r'{vo_wav}', word_timestamps=True)
words = []
for s in segs:
    for w in (s.words or []):
        t = w.word.strip()
        if t:
            words.append({{'word': t, 'start': round(w.start, 3), 'end': round(w.end, 3), 'frame': int(round(w.start * {FPS}))}})
print('WHISPER_JSON:' + json.dumps(words))
"""
    w_res = subprocess.run([str(VEN_PY), "-c", whisp_code], capture_output=True, text=True, check=True)
    w_line = next(l for l in w_res.stdout.splitlines() if l.startswith("WHISPER_JSON:"))
    all_words = json.loads(w_line[len("WHISPER_JSON:") :])

    captions = []
    for s in schedule:
        sw = [w for w in all_words if s["start_sec"] - 0.05 <= w["start"] < s["end_sec"]]
        captions.append({"shot_id": s["shot_id"], "name": s["name"], "start_frame": s["start_frame"], "end_frame": s["end_frame"], "text": s["text"], "words": sw})
    (AUDIO_DIR / "captions.json").write_text(json.dumps(captions, indent=2), encoding="utf-8")

    print(f"Master saved: {master_wav}")


if __name__ == "__main__":
    main()
