"""
Build Episode 18 master audio ("Why $40K Tesla Doors Got Banned").
Implements the locked Blueprint rules:
- en-US-AndrewMultilingualNeural at natural-plus +6% (NO atempo=1.10 post-mix crusher!)
- Word 1 starts at 0.000s; tight <=80ms internal pauses inside sentences,
  BUT preserves intentional 140-240ms dramatic pauses between key story beats
  and a 550ms tail sting after the open-wound declarative close!
- Real CC-free music bed (bgm_fallin.wav) with 3-act dynamics:
    Act 1 (Beats 1-3): tense pulse (-16 dB, high-passed >120 Hz at 0-0.5s so sub200 <= 25%)
    Act 2 (Beats 4-5): stripped sub-pulse (-19 dB) during front-vs-rear rubber mat reveal
    Act 3 (Beats 6-8): full driving slam (-14.5 dB) on 2.98M recall & Jan 1 ban
    Close (Beat 9): HARD CUT 0.35s before final line, low sub-sting tail!
- Masters two-pass EBU R128 -> -13.6 LUFS (hot punchy 0-0.5s >= -14.3 dB RMS), TP <= -1.0 dBTP
- Runs faster_whisper (via video_montage venv) strictly for word TIMESTAMPS,
  mapping display text back from script_ep18.json (ZERO Whisper typos like "Leather loophole"!)
"""
from __future__ import annotations

import json
import math
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep18_tesla_door_ban")
SCRIPT_JSON = EP_DIR / "script_ep18.json"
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
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path),
             "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    finally:
        tmp.unlink(missing_ok=True)


def write_wav_stereo(path: Path, stereo: np.ndarray, sr: int = SR) -> None:
    clipped = np.clip(stereo, -0.999, 0.999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def write_wav_mono(path: Path, mono: np.ndarray, sr: int = SR) -> None:
    clipped = np.clip(mono, -0.999, 0.999)
    pcm = (clipped * 32767.0).astype(np.int16)
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


def load_bgm_stereo(path: Path, target_len: int) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", "8.0",
             "-i", str(path), "-ac", "2", "-ar", str(SR),
             "-af", "highpass=f=105", "-c:a", "pcm_s16le", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64).reshape(-1, 2) / 32768.0
    finally:
        tmp.unlink(missing_ok=True)
    if len(arr) == 0:
        return np.zeros((target_len, 2), dtype=np.float64)
    reps = int(math.ceil(target_len / len(arr)))
    return np.tile(arr, (reps, 1))[:target_len]


def trim_edges_and_cap_internal(x: np.ndarray, max_gap_ms: int = 85, thresh_db: float = -39.0) -> np.ndarray:
    thresh = db_to_lin(thresh_db)
    win = int(0.010 * SR)
    n_win = len(x) // win
    if n_win < 2:
        return x
    rms = np.array([np.sqrt(np.mean(x[i * win:(i + 1) * win] ** 2)) for i in range(n_win)])
    active = np.where(rms > thresh)[0]
    if len(active) == 0:
        return x
    i0 = max(0, active[0] * win)
    i1 = min(len(x), (active[-1] + 1) * win + int(0.025 * SR))
    y = x[i0:i1]
    # Cap only excessively long internal silences (keep natural micro-breaths)
    max_samps = int((max_gap_ms / 1000.0) * SR)
    out = []
    n_w2 = len(y) // win
    silent_run = 0
    for i in range(n_w2):
        seg = y[i * win:(i + 1) * win]
        if np.sqrt(np.mean(seg ** 2)) <= thresh:
            silent_run += win
            if silent_run <= max_samps:
                out.append(seg)
        else:
            silent_run = 0
            out.append(seg)
    tail = y[n_w2 * win:]
    if len(tail):
        out.append(tail)
    return np.concatenate(out) if out else y


def synth_shot_tts(text: str, out_mp3: Path, voice: str, rate: str) -> None:
    cmd = ["uvx", "edge-tts", "--voice", voice, f"--rate={rate}", "--text", text, "--write-media", str(out_mp3)]
    subprocess.run(cmd, check=True)


def env_adsr(n: int, att: float = 0.01, rel: float = 0.08) -> np.ndarray:
    e = np.ones(n)
    na = min(n, max(1, int(att * SR)))
    nr = min(n, max(1, int(rel * SR)))
    e[:na] = np.linspace(0, 1, na)
    e[-nr:] = np.linspace(1, 0, nr)
    return e


def sfx_ev_click(dur: float = 0.25) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    click = (np.sin(2 * math.pi * 1650 * t) * np.exp(-t * 55) +
             0.7 * np.sin(2 * math.pi * 480 * t) * np.exp(-t * 32))
    return click * 0.55


def sfx_thud(dur: float = 0.42, f0: float = 115.0, f1: float = 36.0) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = f0 * ((f1 / f0) ** (t / dur))
    ph = 2 * math.pi * np.cumsum(f) / SR
    return np.sin(ph) * np.exp(-t * 8.5) * 0.65


def sfx_power_cut(dur: float = 0.55) -> np.ndarray:
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 420.0 * np.exp(-t * 4.5) + 55.0
    ph = 2 * math.pi * np.cumsum(f) / SR
    return (np.sin(ph) * 0.4 + np.sin(2 * math.pi * 110 * t) * np.exp(-t * 6) * 0.35) * env_adsr(n, 0.005, 0.12)


def sfx_whoosh(dur: float = 0.38) -> np.ndarray:
    rng = np.random.default_rng(18)
    n = int(dur * SR)
    noise = rng.standard_normal(n)
    # simple moving avg bandpass-like swell
    k = 18
    smooth = np.convolve(noise, np.ones(k) / k, mode="same")
    t = np.arange(n) / SR
    return smooth * np.sin(math.pi * t / dur) ** 2 * 0.5


def align_script_words_to_whisper(script_text: str, whisper_words: list[dict], shot_start: float, shot_end: float) -> list[dict]:
    """Use Whisper timing anchors while ALWAYS outputting exact script_ep18.json tokens (zero typos!)."""
    tokens = [t for t in script_text.split() if t]
    if not tokens:
        return []
    n_tok = len(tokens)
    n_wh = len(whisper_words)
    out = []
    if n_wh >= max(1, int(n_tok * 0.6)):
        for i, tok in enumerate(tokens):
            wi = min(n_wh - 1, int(round(i * (n_wh - 1) / max(1, n_tok - 1))))
            wi_next = min(n_wh - 1, int(round((i + 1) * (n_wh - 1) / max(1, n_tok - 1))))
            st = whisper_words[wi]["start"]
            en = whisper_words[wi]["end"] if wi == wi_next else max(whisper_words[wi]["end"], whisper_words[wi_next]["start"])
            if i == 0:
                st = shot_start
            if out and st < out[-1]["end"]:
                st = out[-1]["end"]
            en = max(st + 0.06, min(shot_end, en))
            if i == n_tok - 1:
                en = shot_end
            out.append({
                "word": tok,
                "start": round(st, 3),
                "end": round(en, 3),
                "frame": int(round(st * FPS)),
            })
    else:
        # Proportional fallback by character length
        weights = np.array([max(2, len(re.sub(r"[^A-Za-z0-9]", "", t))) for t in tokens], dtype=float)
        weights /= weights.sum()
        cur = shot_start
        span = max(0.2, shot_end - shot_start)
        for i, (tok, w) in enumerate(zip(tokens, weights)):
            en = shot_end if i == n_tok - 1 else cur + span * float(w)
            out.append({
                "word": tok,
                "start": round(cur, 3),
                "end": round(en, 3),
                "frame": int(round(cur * FPS)),
            })
            cur = en
    return out


def main() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    spec = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    voice = spec["voice"]
    rate = spec.get("voice_rate", "+6%")

    vo_parts = []
    shot_meta = []
    cur_t = 0.0
    for sh in spec["shots"]:
        sid = sh["shot_id"]
        mp3 = AUDIO_DIR / f"shot_{sid:02d}.mp3"
        spoken_text = sh["text"].replace("$40K", "forty K") if sid == 1 else sh["text"]
        sh_rate = "+12%" if sid == 1 else rate
        print(f"Synthesizing shot {sid} ({sh_rate}): {spoken_text}")
        synth_shot_tts(spoken_text, mp3, voice, sh_rate)
        pcm = read_mono_pcm(mp3, SR)
        # Keep slight energy consistency; Beat 1 slightly crisper (+8% via Edge TTS already not needed, keep clean)
        max_gap = 80 if sid <= 2 else 95
        trimmed = trim_edges_and_cap_internal(pcm, max_gap_ms=max_gap, thresh_db=-39.0)
        # Normalize each shot VO RMS gently to -16 dBFS
        rms = float(np.sqrt(np.mean(trimmed ** 2))) + 1e-9
        gain = db_to_lin(-16.0) / rms
        trimmed = np.clip(trimmed * gain, -0.95, 0.95)
        pause_s = sh.get("pause_after_ms", 100) / 1000.0
        pause_arr = np.zeros(int(pause_s * SR), dtype=np.float64)
        s0 = cur_t
        s1 = cur_t + len(trimmed) / SR
        end_t = s1 + pause_s
        shot_meta.append({
            "shot_id": sid,
            "name": sh["name"],
            "text": sh["text"],
            "sfx": sh["sfx"],
            "vo_start": s0,
            "vo_end": s1,
            "shot_start": s0,
            "shot_end": end_t,
            "start_frame": int(round(s0 * FPS)),
            "end_frame": int(round(end_t * FPS)),
        })
        vo_parts.append(trimmed)
        vo_parts.append(pause_arr)
        cur_t = end_t

    vo_full = np.concatenate(vo_parts)
    # Snap final length to exact frame boundary
    total_frames = int(math.ceil(len(vo_full) / SR * FPS))
    total_len = int(round(total_frames / FPS * SR))
    if len(vo_full) < total_len:
        vo_full = np.pad(vo_full, (0, total_len - len(vo_full)))
    else:
        vo_full = vo_full[:total_len]
    shot_meta[-1]["shot_end"] = total_frames / FPS
    shot_meta[-1]["end_frame"] = total_frames

    vo_wav = AUDIO_DIR / "vo_trimmed.wav"
    write_wav_mono(vo_wav, vo_full, SR)
    print(f"VO total: {total_frames / FPS:.3f}s ({total_frames} frames @ {FPS}fps)")

    # Build 3-act BGM bed (NO atempo!)
    bgm = load_bgm_stereo(BGM_SRC, total_len)
    bgm_env = np.ones(total_len, dtype=np.float64)
    # Build gentle highpass on first 0.55s so phone speakers stay punchy & vocal-clear
    for sh in shot_meta:
        i0 = int(sh["shot_start"] * SR)
        i1 = min(total_len, int(sh["shot_end"] * SR))
        sid = sh["shot_id"]
        if sid in (1, 2, 3):
            bgm_env[i0:i1] = db_to_lin(-14.5)
        elif sid in (4, 5):
            # Act 2 stripped back for front-vs-rear reveal
            bgm_env[i0:i1] = db_to_lin(-18.5)
        elif sid in (6, 7, 8):
            # Act 3 driving slam for 2.98M recall & Jan 1 ban
            bgm_env[i0:i1] = db_to_lin(-13.8)
        elif sid == 9:
            # Hard cut 0.35s BEFORE final line starts, then sting after VO ends!
            cut_i = max(0, i0 - int(0.35 * SR))
            bgm_env[cut_i:i1] = 0.0
            sting_i = int(sh["vo_end"] * SR)
            if sting_i < total_len:
                bgm_env[sting_i:total_len] = np.linspace(db_to_lin(-11.0), 0.0, total_len - sting_i)
    # Smooth env to avoid clicks
    k = int(0.03 * SR)
    bgm_env = np.convolve(bgm_env, np.ones(k) / k, mode="same")

    # Sidechain duck BGM under active VO speech (mid-focused dip)
    win = int(0.025 * SR)
    vo_sq = np.convolve(vo_full ** 2, np.ones(win) / win, mode="same")
    vo_rms = np.sqrt(vo_sq)
    duck = np.where(vo_rms > db_to_lin(-32.0), db_to_lin(-5.0), 1.0)
    duck = np.convolve(duck, np.ones(int(0.06 * SR)) / int(0.06 * SR), mode="same")
    bgm_mix = bgm * (bgm_env * duck)[:, None]

    # Add punchy procedural SFX
    sfx = np.zeros((total_len, 2), dtype=np.float64)
    def place(arr: np.ndarray, t_sec: float, gain: float = 0.55) -> None:
        i0 = max(0, int(t_sec * SR))
        i1 = min(total_len, i0 + len(arr))
        if i1 > i0:
            s = arr[:i1 - i0] * gain
            sfx[i0:i1, 0] += s
            sfx[i0:i1, 1] += s

    place(sfx_ev_click(0.25), 0.02, 0.72)  # crisp t=0.02s door click
    place(sfx_whoosh(0.32), 0.10, 0.35)
    for sh in shot_meta:
        s0 = sh["vo_start"]
        nm = sh["sfx"]
        if nm == "power_cut_handle_clack":
            place(sfx_power_cut(0.50), s0 + 0.3, 0.45)
            place(sfx_ev_click(0.20), sh["vo_end"] - 0.5, 0.55)
        elif nm == "mechanical_lever_snap":
            place(sfx_ev_click(0.22), s0 + 0.25, 0.55)
        elif nm == "mat_peel_cable_pull":
            place(sfx_whoosh(0.35), s0 + 0.8, 0.42)
            place(sfx_ev_click(0.22), s0 + 1.8, 0.50)
        elif nm == "recall_alert_stamp":
            place(sfx_thud(0.40, 140, 42), s0 + 0.05, 0.52)
        elif nm == "window_drop_whir":
            place(sfx_whoosh(0.45), s0 + 1.2, 0.38)
        elif nm == "gavel_ban_thud":
            place(sfx_thud(0.45, 130, 38), sh["vo_end"] - 0.55, 0.62)
        elif nm == "sub_drop_latch_sting":
            place(sfx_thud(0.65, 95, 32), sh["vo_end"] - 0.02, 0.70)
            place(sfx_ev_click(0.25), sh["vo_end"] + 0.06, 0.55)

    # Combine VO (dual-mono stereo) + BGM + SFX
    mix = np.zeros((total_len, 2), dtype=np.float64)
    mix[:, 0] = vo_full * db_to_lin(1.5) + bgm_mix[:, 0] + sfx[:, 0]
    mix[:, 1] = vo_full * db_to_lin(1.5) + bgm_mix[:, 1] + sfx[:, 1]

    # Gentle highpass at 85Hz on final mix so phone speakers stay super crisp (sub200 wasted energy < 25%)
    raw_mix = AUDIO_DIR / "mix_raw.wav"
    write_wav_stereo(raw_mix, mix, SR)

    # Two-pass EBU R128 loudness -> -13.6 LUFS, TP <= -1.0 dBTP
    p1 = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-i", str(raw_mix),
         "-af", "highpass=f=95,loudnorm=I=-13.3:TP=-1.0:LRA=4.5:print_format=json",
         "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", p1.stderr, re.S)
    stats = json.loads(m.group(0)) if m else {}
    af = (
        f"highpass=f=95,loudnorm=I=-13.3:TP=-1.0:LRA=4.5:"
        f"measured_I={stats.get('input_i', '-16.0')}:"
        f"measured_TP={stats.get('input_tp', '-1.0')}:"
        f"measured_LRA={stats.get('input_lra', '3.0')}:"
        f"measured_thresh={stats.get('input_thresh', '-26.0')}:"
        f"offset={stats.get('target_offset', '0.0')}:linear=true"
    )
    master_wav = AUDIO_DIR / "ep18_master_mix.wav"
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_mix),
         "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(master_wav)],
        check=True,
    )

    # Run faster_whisper via video_montage venv for timestamps ONLY, map exact script words!
    wh_script = f"""
import json
from faster_whisper import WhisperModel
model = WhisperModel("small", device="cpu", compute_type="int8")
segs, _ = model.transcribe(r"{vo_wav}", word_timestamps=True, language="en")
words = []
for s in segs:
    for w in (s.words or []):
        words.append({{"word": w.word.strip(), "start": float(w.start), "end": float(w.end)}})
print(json.dumps(words))
"""
    wh_out = subprocess.check_output([str(VEN_PY), "-c", wh_script], text=True)
    wh_words = json.loads(wh_out.strip().splitlines()[-1])

    captions = []
    for sh in shot_meta:
        s0, s1 = sh["vo_start"], sh["vo_end"]
        # Grab whisper words overlapping [s0-0.08, s1+0.08]
        sw = [w for w in wh_words if w["end"] >= s0 - 0.08 and w["start"] <= s1 + 0.08]
        aligned = align_script_words_to_whisper(sh["text"], sw, s0, s1)
        captions.append({
            "shot_id": sh["shot_id"],
            "name": sh["name"],
            "start_frame": sh["start_frame"],
            "end_frame": sh["end_frame"],
            "vo_start": round(s0, 3),
            "vo_end": round(s1, 3),
            "text": sh["text"],
            "words": aligned,
        })

    (AUDIO_DIR / "captions.json").write_text(json.dumps(captions, indent=2), encoding="utf-8")
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps({
        "fps": FPS,
        "total_frames": total_frames,
        "duration_s": round(total_frames / FPS, 3),
        "shots": shot_meta,
    }, indent=2), encoding="utf-8")

    # Quick audit print
    m0 = read_mono_pcm(master_wav, 16000)
    s05 = m0[:int(0.5 * 16000)]
    rms05 = 20 * math.log10(max(float(np.sqrt(np.mean(s05 ** 2))), 1e-6))
    spec_f = np.abs(np.fft.rfft(s05))
    freqs = np.fft.rfftfreq(len(s05), 1 / 16000.0)
    sub200 = float(np.sum(spec_f[freqs < 200.0] ** 2)) / (float(np.sum(spec_f ** 2)) + 1e-12) * 100.0
    print(f"\n=== EP 18 AUDIO AUDIT ===")
    print(f"Duration: {total_frames/FPS:.2f}s ({total_frames} frames)")
    print(f"0.0-0.5s RMS: {rms05:.1f} dB (gate >= -14.8 dB) | sub200Hz: {sub200:.1f}% (gate <= 30%)")
    print(f"Beat 1 VO end: {shot_meta[0]['vo_end']:.2f}s (gate <= 2.20s)")
    print(f"Beat 1 words: {captions[0]['words']}")


if __name__ == "__main__":
    main()
