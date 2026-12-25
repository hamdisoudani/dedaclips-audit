"""
Master Episode 10 audio & frame-exact Whisper word timings for @JustDedaClips.
- Generates VO via uvx edge-tts (en-US-AndrewMultilingualNeural, +10% rate)
- Pure numpy + wave + ffmpeg (no scipy)
- Imports _gpu.load_whisper_model from C:/Users/siham/OneDrive/Desktop/video_montage/tools
- Strips leading silence so Word 1 starts at 0.000s, caps internal pauses <= 95ms
- Masters VO + bespoke IEX foley + tension pulse bed (drops before final zinger) to -14.0 LUFS (-1.0 dBTP)
- Stages WAV to video_montage/public/dedaclips/ep10/ and writes src/data/ep10Data.ts
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import wave
from pathlib import Path

import numpy as np

VIDEO_MONTAGE_ROOT = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
VIDEO_MONTAGE_TOOLS = VIDEO_MONTAGE_ROOT / "tools"
if str(VIDEO_MONTAGE_TOOLS) not in sys.path:
    sys.path.insert(0, str(VIDEO_MONTAGE_TOOLS))

from _gpu import load_whisper_model  # noqa: E402

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep10_iex_speed_bump")
SCRIPT_JSON = EP_DIR / "script_ep10.json"
AUDIO_DIR = EP_DIR / "audio"
VO_TXT = AUDIO_DIR / "vo_script.txt"
VO_RAW = AUDIO_DIR / "vo_raw.mp3"
SFX_CACHE = VIDEO_MONTAGE_ROOT / "workspace" / "audio" / "sfx_cache"
STAGED_WAV = VIDEO_MONTAGE_ROOT / "public" / "dedaclips" / "ep10" / "ep10_master_audio.wav"
EP10_DATA_TS = VIDEO_MONTAGE_ROOT / "src" / "data" / "ep10Data.ts"

SR = 48000
FPS = 24

SFX_URLS: dict[str, str] = {
    "mouse-click": "https://remotion.media/mouse-click.wav",
    "switch": "https://remotion.media/switch.wav",
    "page-turn": "https://remotion.media/page-turn.wav",
}


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def load_stereo_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        n = wf.getnframes()
        raw = wf.readframes(n)
    if sr != SR:
        raise RuntimeError(f"Expected {SR} Hz WAV, got {sr} Hz ({path})")
    arr = np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    if ch == 1:
        return np.column_stack([arr, arr])
    return arr.reshape(-1, ch)[:, :2]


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
        if tmp.exists():
            tmp.unlink()


def strip_and_cap_pauses(audio: np.ndarray, sr: int = SR, max_pause_sec: float = 0.095, thresh_db: float = -39.0) -> np.ndarray:
    win = int(sr * 0.012)
    thresh = 10.0 ** (thresh_db / 20.0)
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

    max_silent_wins = max(1, int(max_pause_sec / 0.012))
    chunks: list[np.ndarray] = []
    silent_run = 0
    for i in range(first_voiced, last_voiced + 1):
        if rms[i] < thresh:
            silent_run += 1
            if silent_run <= max_silent_wins:
                chunks.append(audio[i * win : (i + 1) * win])
        else:
            silent_run = 0
            chunks.append(audio[i * win : (i + 1) * win])
    out = np.concatenate(chunks) if chunks else audio
    fade_n = min(int(0.006 * sr), len(out) // 8)
    if fade_n > 1:
        out[:fade_n] *= np.linspace(0.25, 1.0, fade_n)
        out[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    tail_pad = np.zeros(int(round(0.25 * sr)), dtype=np.float64)
    return np.concatenate([out, tail_pad])


def fft_filter(sig: np.ndarray, low_hz: float | None, high_hz: float | None) -> np.ndarray:
    is_1d = sig.ndim == 1
    arr = sig[:, None] if is_1d else sig
    n = arr.shape[0]
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    mask = np.ones_like(freqs)
    if low_hz is not None and low_hz > 0:
        mask *= 1.0 / (1.0 + (low_hz / np.maximum(freqs, 1e-6)) ** 6)
    if high_hz is not None and high_hz > 0:
        mask *= 1.0 / (1.0 + (freqs / high_hz) ** 6)
    spec = np.fft.rfft(arr, axis=0) * mask[:, None]
    out = np.fft.irfft(spec, n=n, axis=0)
    return out[:, 0] if is_1d else out


def peak_normalize(sig: np.ndarray, target_db: float) -> np.ndarray:
    pk = float(np.max(np.abs(sig))) + 1e-12
    return sig * (db_to_lin(target_db) / pk)


def extract_transient(sig: np.ndarray, dur_ms: float, pre_ms: float = 2.0) -> np.ndarray:
    mono = np.mean(np.abs(sig), axis=1)
    peak_val = float(np.max(mono)) + 1e-12
    above = np.where(mono >= peak_val * 0.12)[0]
    onset = int(above[0]) if len(above) > 0 else 0
    start = max(0, onset - int(round((pre_ms / 1000.0) * SR)))
    length = max(64, int(round((dur_ms / 1000.0) * SR)))
    chunk = sig[start : start + length].copy()
    if len(chunk) < length:
        chunk = np.pad(chunk, ((0, length - len(chunk)), (0, 0)))
    fi = min(len(chunk) // 4, int(0.002 * SR))
    fo = min(len(chunk) // 2, int(0.010 * SR))
    if fi > 1:
        chunk[:fi] *= np.linspace(0.0, 1.0, fi)[:, None]
    if fo > 1:
        t_out = np.linspace(0.0, math.pi * 0.5, fo)
        chunk[-fo:] *= (np.cos(t_out) ** 2)[:, None]
    return chunk


def add_mono(bus: np.ndarray, start_s: int, mono: np.ndarray, pan: float = 0.0) -> None:
    if start_s >= len(bus) or start_s + len(mono) <= 0:
        return
    src_off = max(0, -start_s)
    dst_start = max(0, start_s)
    dst_end = min(len(bus), start_s + len(mono))
    chunk = mono[src_off : src_off + (dst_end - dst_start)]
    theta = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi * 0.25
    bus[dst_start:dst_end, 0] += chunk * math.cos(theta)
    bus[dst_start:dst_end, 1] += chunk * math.sin(theta)


def add_stereo(bus: np.ndarray, start_s: int, clip: np.ndarray, gain_db: float = 0.0, pan: float = 0.0) -> None:
    if start_s >= len(bus) or start_s + len(clip) <= 0:
        return
    src_off = max(0, -start_s)
    dst_start = max(0, start_s)
    dst_end = min(len(bus), start_s + len(clip))
    chunk = clip[src_off : src_off + (dst_end - dst_start)] * db_to_lin(gain_db)
    p = max(-1.0, min(1.0, pan))
    gl = math.sqrt(max(0.0, 1.0 - p)) if p > 0 else 1.0
    gr = math.sqrt(max(0.0, 1.0 + p)) if p < 0 else 1.0
    bus[dst_start:dst_end, 0] += chunk[:, 0] * gl
    bus[dst_start:dst_end, 1] += chunk[:, 1] * gr


def ensure_sfx_cache() -> dict[str, np.ndarray]:
    SFX_CACHE.mkdir(parents=True, exist_ok=True)
    bank: dict[str, np.ndarray] = {}
    for name, url in SFX_URLS.items():
        raw_path = SFX_CACHE / f"{name}_raw.wav"
        norm_path = SFX_CACHE / f"{name}_48k.wav"
        if not raw_path.exists() or raw_path.stat().st_size < 1000:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=15) as resp:
                    raw_path.write_bytes(resp.read())
            except Exception:
                continue
        if not norm_path.exists() or norm_path.stat().st_size < 1000:
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_path), "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(norm_path)],
                check=True,
            )
        bank[name] = load_stereo_wav(norm_path)
    return bank


def synth_air_whoosh(rng: np.random.Generator, low_hz: float, high_hz: float, dur_s: float, db: float) -> np.ndarray:
    n = int(SR * dur_s)
    sig = fft_filter(rng.standard_normal(n), low_hz, high_hz)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig *= np.sin(math.pi * (t / dur_s)) ** 1.5
    return peak_normalize(sig, db)


def synth_electric_zip(rng: np.random.Generator, dur_s: float = 0.34, db: float = -13.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sweep = np.sin(2.0 * math.pi * (520.0 + 1850.0 * (t / dur_s)) * t)
    hiss = fft_filter(rng.standard_normal(n), 2200.0, 8500.0) * 0.4
    env = np.minimum(1.0, t / 0.015) * np.exp(-t * 7.5)
    return peak_normalize((0.7 * sweep + hiss) * env, db)


def synth_stamp_thud(rng: np.random.Generator, db: float = -9.0) -> np.ndarray:
    dur_s = 0.40
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    body = np.sin(2.0 * math.pi * (115.0 * np.exp(-t * 12.0)) * t) * np.exp(-t * 11.5)
    metallic = (np.sin(2.0 * math.pi * 660.0 * t) + 0.45 * np.sin(2.0 * math.pi * 1220.0 * t)) * np.exp(-t * 26.0)
    transient = fft_filter(rng.standard_normal(n), 180.0, 2200.0) * np.exp(-t * 40.0)
    return peak_normalize(0.8 * body + 0.35 * metallic + 0.4 * transient, db)


def synth_thunder_crash(rng: np.random.Generator, db: float = -11.0) -> np.ndarray:
    dur_s = 1.05
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    rumble = fft_filter(rng.standard_normal(n), 38.0, 240.0) * np.exp(-t * 2.5)
    rock = fft_filter(rng.standard_normal(n), 320.0, 2800.0) * np.minimum(1.0, t / 0.03) * np.exp(-t * 5.0)
    return peak_normalize(0.88 * rumble + 0.45 * rock, db)


def synth_coil_sweep(db: float = -14.0) -> np.ndarray:
    dur_s = 0.55
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig = np.sin(2.0 * math.pi * (440.0 + 980.0 * np.sin(math.pi * t / dur_s)) * t)
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 5.5)
    return peak_normalize(sig * env, db)


def synth_sparkle_ding(db: float = -12.5) -> np.ndarray:
    dur_s = 0.65
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig = (np.sin(2.0 * math.pi * 1760.0 * t) + 0.55 * np.sin(2.0 * math.pi * 2637.0 * t) + 0.25 * np.sin(2.0 * math.pi * 3520.0 * t)) * np.exp(-t * 7.5)
    return peak_normalize(sig, db)


def synth_pluck(freq: float, dur_s: float = 0.32, db: float = -21.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.004) * np.exp(-t * 10.5)
    sig = (0.78 * np.sin(2.0 * math.pi * freq * t) + 0.26 * np.sin(2.0 * math.pi * freq * 2.0 * t) * np.exp(-t * 18.0)) * env
    return peak_normalize(sig, db)


def synth_bass_pulse(freq: float, dur_s: float = 0.52, db: float = -19.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.015) * np.exp(-t * 4.4)
    sig = (0.85 * np.sin(2.0 * math.pi * freq * t) + 0.25 * np.sin(2.0 * math.pi * freq * 2.0 * t)) * env
    return peak_normalize(sig, db)


def align_shots_to_words(shots: list[dict], words: list[dict], total_sec: float) -> list[dict]:
    norm_tokens = [re.sub(r"[^a-z0-9]+", "", w["word"].lower()) for w in words]
    shot_word_lists = [re.findall(r"[A-Za-z0-9']+", s["text"]) for s in shots]
    total_script_words = sum(len(wl) for wl in shot_word_lists)

    boundaries = [0.0]
    cum_words = 0
    cursor = 0
    for si in range(len(shots) - 1):
        cum_words += len(shot_word_lists[si])
        est_idx = min(len(words) - 2, max(cursor + 3, int(round((cum_words / total_script_words) * len(words))) - 1))
        last_tok = re.sub(r"[^a-z0-9]+", "", shot_word_lists[si][-1].lower())
        best_idx = est_idx
        for delta in range(-6, 7):
            cand = est_idx + delta
            if 0 <= cand < len(norm_tokens) - 1 and norm_tokens[cand] == last_tok:
                best_idx = cand
                break
        cursor = best_idx + 1
        cut_t = 0.5 * (words[best_idx]["end"] + words[best_idx + 1]["start"])
        boundaries.append(cut_t)
    boundaries.append(total_sec)

    frame_bounds = [0]
    total_frames = int(round(total_sec * FPS))
    for b in boundaries[1:-1]:
        f = max(frame_bounds[-1] + 24, min(total_frames - 24, int(round(b * FPS))))
        frame_bounds.append(f)
    frame_bounds.append(total_frames)

    schedule = []
    for i, s in enumerate(shots):
        sf = frame_bounds[i]
        ef = frame_bounds[i + 1]
        schedule.append({
            "shot_id": s["shot_id"],
            "name": s["name"],
            "text": s["text"],
            "sfx": s["sfx"],
            "startFrame": sf,
            "endFrame": ef,
            "durationFrames": ef - sf,
            "startSec": round(sf / FPS, 4),
            "endSec": round(ef / FPS, 4),
        })
    return schedule


def master_two_pass_lufs(raw_wav: Path, out_wav: Path, target_i: float = -14.0, target_tp: float = -1.0) -> tuple[float, float]:
    p1 = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(raw_wav), "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA=8:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", p1.stderr)
    if not m:
        raise RuntimeError(f"Could not parse loudnorm pass-1 stats:\n{p1.stderr}")
    s = json.loads(m.group(0))
    af = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA=8:"
        f"measured_I={s['input_i']}:measured_TP={s['input_tp']}:"
        f"measured_LRA={s['input_lra']}:measured_thresh={s['input_thresh']}:"
        f"offset={s['target_offset']}:linear=true"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_wav), "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    chk = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out_wav), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    lufs_m = re.findall(r"I:\s*([-\d.]+)\s*LUFS", chk.stderr)
    tp_m = re.findall(r"Peak:\s*([-\d.]+)\s*dBFS", chk.stderr)
    return (float(lufs_m[-1]) if lufs_m else target_i, float(tp_m[-1]) if tp_m else target_tp)


def clean_whisper_tokens(words: list[dict]) -> list[dict]:
    """Deterministic cleanup for acronyms/numbers split or misheard by Whisper."""
    cleaned: list[dict] = []
    i = 0
    while i < len(words):
        w = words[i].copy()
        lw = w["word"].lower().strip(".,!?;:-")
        nxt = words[i + 1]["word"] if i + 1 < len(words) else ""
        nxt_lw = nxt.lower().strip(".,!?;:-")

        # Merge "I E X" or "I.E.X." -> "IEX"
        if lw in ("i", "i.e.x", "iex") and i + 2 < len(words) and nxt_lw == "e" and words[i + 2]["word"].lower().strip(".,!?;:") == "x":
            suf = "," if "," in words[i + 2]["word"] else ("." if "." in words[i + 2]["word"] else "")
            w["word"] = f"IEX{suf}"
            w["end"] = words[i + 2]["end"]
            cleaned.append(w)
            i += 3
            continue
        if lw in ("i.e.x", "iex"):
            suf = "," if "," in w["word"] else ("." if w["word"].endswith(".") and w["word"].count(".") > 3 else "")
            w["word"] = f"IEX{suf}"
        elif lw == "s" and i + 2 < len(words) and nxt_lw == "e" and words[i + 2]["word"].lower().strip(".,!?;:") == "c":
            suf = "," if "," in words[i + 2]["word"] else ""
            w["word"] = f"SEC{suf}"
            w["end"] = words[i + 2]["end"]
            cleaned.append(w)
            i += 3
            continue
        elif lw in ("s.e.c", "sec"):
            w["word"] = "SEC"
        elif lw == "trading" and nxt_lw in ("firm", "firms"):
            w["word"] = "trading"
            w2 = words[i + 1].copy()
            w2["word"] = "firms"
            cleaned.extend([w, w2])
            i += 2
            continue
        elif lw == "ultra" and nxt_lw in ("fastbot", "fastbots"):
            w["word"] = "ultra-fast"
            w2 = words[i + 1].copy()
            w2["word"] = "bots"
            cleaned.extend([w, w2])
            i += 2
            continue
        elif lw == "rebel":
            w["word"] = "rebel"
        elif lw == "microsecond":
            w["word"] = "microsecond"
        elif lw == "second" and cleaned and cleaned[-1]["word"].lower().endswith("split"):
            w["word"] = "second"
        elif lw == "front" and nxt_lw.startswith("running"):
            suf = "." if "." in nxt else ("," if "," in nxt else "")
            w["word"] = f"front-running{suf}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "micro" and nxt_lw.startswith("second"):
            w["word"] = "microsecond"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "milli" and nxt_lw.startswith("second"):
            w["word"] = "milliseconds"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "wall" and nxt_lw.startswith("street"):
            suf = "'s" if nxt.lower().endswith("'s") else ("," if "," in nxt else "")
            w["word"] = "Wall"
            w2 = words[i + 1].copy()
            w2["word"] = f"Street{suf}"
            cleaned.extend([w, w2])
            i += 2
            continue
        cleaned.append(w)
        i += 1
    return cleaned


def main() -> None:
    for sub in ("audio", "plates", "qa", "scripts", "thumbnail"):
        (EP_DIR / sub).mkdir(parents=True, exist_ok=True)

    script = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    # Spell out I.E.X. and S.E.C. cleanly for TTS pronunciation
    tts_parts = []
    for s in script["shots"]:
        t = s["text"].replace("IEX", "I.E.X.").replace("SEC", "S.E.C.")
        tts_parts.append(t)
    VO_TXT.write_text(" ".join(tts_parts), encoding="utf-8")

    # 1. Generate raw voiceover with edge-tts
    subprocess.run(
        [
            "uvx",
            "edge-tts",
            "--voice",
            script["voice"],
            "--rate=+10%",
            "-f",
            str(VO_TXT),
            "--write-media",
            str(VO_RAW),
        ],
        check=True,
    )

    # 2. Trim leading silence to 0.000s, cap internal gaps <= 95ms, snap to 24fps grid
    mono_raw = read_mono_pcm(VO_RAW, SR)
    vo_trimmed = strip_and_cap_pauses(mono_raw, SR, max_pause_sec=0.095, thresh_db=-39.0)
    exact_frames = max(1, int(round((len(vo_trimmed) / SR) * FPS)))
    target_samples = int(round((exact_frames / FPS) * SR))
    if len(vo_trimmed) >= target_samples:
        vo_trimmed = vo_trimmed[:target_samples]
    else:
        vo_trimmed = np.concatenate([vo_trimmed, np.zeros(target_samples - len(vo_trimmed))])
    total_sec = exact_frames / FPS

    vo_hp = fft_filter(vo_trimmed, 78.0, None)
    vo_hp = vo_hp * (0.205 / (math.sqrt(float(np.mean(vo_hp ** 2))) + 1e-9))
    vo_trimmed_wav = AUDIO_DIR / "vo_trimmed.wav"
    save_wav_16bit(vo_trimmed_wav, vo_hp, SR)

    # 3. Extract Whisper word timestamps (16kHz temp wav)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        vo_16k = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(vo_trimmed_wav), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(vo_16k)],
            check=True,
        )
        model, dev = load_whisper_model(model_size="small")
        segs, _ = model.transcribe(str(vo_16k), language="en", word_timestamps=True, condition_on_previous_text=False)
        words = []
        for seg in segs:
            for w in seg.words or []:
                tok = w.word.strip()
                if tok:
                    words.append({
                        "word": tok,
                        "start": round(max(0.0, w.start), 3),
                        "end": round(min(total_sec, max(w.start + 0.04, w.end)), 3),
                        "prob": round(float(w.probability), 3),
                    })
    finally:
        if vo_16k.exists():
            vo_16k.unlink()

    if not words:
        raise RuntimeError("Whisper extracted 0 words from vo_trimmed.wav")
    words[0]["start"] = 0.0
    words = clean_whisper_tokens(words)

    captions = []
    for i, w in enumerate(words):
        captions.append({
            "text": w["word"] if i == 0 else f" {w['word']}",
            "startMs": int(round(w["start"] * 1000)),
            "endMs": int(round(w["end"] * 1000)),
            "timestampMs": int(round(((w["start"] + w["end"]) * 0.5) * 1000)),
            "confidence": w["prob"],
        })
    (AUDIO_DIR / "captions.json").write_text(json.dumps(captions, indent=2), encoding="utf-8")

    # 4. Align Shots 1-6 to real spoken boundaries
    schedule = align_shots_to_words(script["shots"], words, total_sec)
    schedule_doc = {
        "fps": FPS,
        "totalFrames": exact_frames,
        "durationSec": round(total_sec, 4),
        "whisperDevice": dev,
        "wordCount": len(words),
        "firstWordStartSec": words[0]["start"],
        "shots": schedule,
    }
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps(schedule_doc, indent=2), encoding="utf-8")

    # 5. Build Stereo Pulse Music Bed + Synced Tech/Heist Foley
    rng = np.random.default_rng(2016)
    sfx_bank = ensure_sfx_cache()
    n_samples = target_samples
    vo_bus = np.column_stack([vo_hp, vo_hp])
    music_bus = np.zeros((n_samples, 2), dtype=np.float64)
    foley_bus = np.zeros((n_samples, 2), dtype=np.float64)

    # Drop music cleanly 0.30s before final zinger ("and got beaten...")
    zinger_cut_sec = schedule[5]["startSec"] + 2.1
    for w in words:
        if w["start"] >= schedule[5]["startSec"] and "beaten" in w["word"].lower():
            zinger_cut_sec = max(schedule[5]["startSec"] + 1.0, w["start"] - 0.55)
            break

    # Energetic fintech/heist pulse bed (Em -> C -> G -> B7)
    roots = [82.41, 65.41, 98.00, 61.74]
    arp = [
        [329.63, 392.00, 493.88, 659.25],
        [261.63, 329.63, 392.00, 523.25],
        [392.00, 493.88, 587.33, 783.99],
        [246.94, 311.13, 369.99, 493.88],
    ]
    step_s = 0.38
    t_cur = 0.0
    step_idx = 0
    while t_cur < zinger_cut_sec:
        chord_idx = (step_idx // 4) % len(roots)
        if step_idx % 4 == 0:
            add_mono(music_bus, int(t_cur * SR), synth_bass_pulse(roots[chord_idx], 0.50, db=-20.5), pan=0.0)
        note_f = arp[chord_idx][step_idx % 4]
        add_mono(music_bus, int(t_cur * SR), synth_pluck(note_f, 0.28, db=-23.5), pan=0.18 * math.sin(step_idx * 0.9))
        t_cur += step_s
        step_idx += 1

    cut_samp = min(n_samples, int(zinger_cut_sec * SR))
    fade_len = min(cut_samp, int(0.30 * SR))
    if fade_len > 0:
        music_bus[cut_samp - fade_len : cut_samp] *= np.linspace(1.0, 0.0, fade_len)[:, None]
        music_bus[cut_samp:] = 0.0

    win_rms = np.ones(int(0.08 * SR)) / int(0.08 * SR)
    vo_env = np.sqrt(np.convolve(vo_hp ** 2, win_rms, mode="same") + 1e-12)
    duck = 1.0 - 0.52 * np.clip(vo_env / 0.14, 0.0, 1.0)
    music_bus *= duck[:, None]

    # Synced Foley Cues per Shot
    s1, s2, s3, s4, s5, s6 = schedule
    # Shot 1: metallic latch + electric zip
    if "switch" in sfx_bank:
        add_stereo(foley_bus, int(0.04 * SR), extract_transient(sfx_bank["switch"], 65, 2.0), gain_db=-11.5)
    add_mono(foley_bus, int((s1["startSec"] + 0.45 * (s1["endSec"] - s1["startSec"])) * SR), synth_electric_zip(rng, 0.34, -13.0), pan=0.12)
    # Shot 2: mountain blast rumble + laser sweep
    add_mono(foley_bus, int((s2["startSec"] + 0.08) * SR), synth_air_whoosh(rng, 200, 1500, 0.30, -16.0), pan=0.0)
    add_mono(foley_bus, int((s2["startSec"] + 0.40 * (s2["endSec"] - s2["startSec"])) * SR), synth_thunder_crash(rng, db=-12.0), pan=-0.1)
    # Shot 3: crisp buy mouse-click + shark supersonic whoosh
    if "mouse-click" in sfx_bank:
        add_stereo(foley_bus, int((s3["startSec"] + 0.75) * SR), extract_transient(sfx_bank["mouse-click"], 75, 2.0), gain_db=-10.0, pan=-0.15)
    add_mono(foley_bus, int((s3["startSec"] + 1.45) * SR), synth_air_whoosh(rng, 450, 2600, 0.36, -14.5), pan=0.25)
    add_mono(foley_bus, int((s3["endSec"] - 0.9) * SR), synth_electric_zip(rng, 0.25, -14.5), pan=-0.2)
    # Shot 4: orange coil resonance sweep + 350us badge ding
    if "switch" in sfx_bank:
        add_stereo(foley_bus, int((s4["startSec"] + 0.04) * SR), extract_transient(sfx_bank["switch"], 60, 2.0), gain_db=-11.0)
    add_mono(foley_bus, int((s4["startSec"] + 1.8) * SR), synth_coil_sweep(db=-14.0), pan=0.0)
    add_mono(foley_bus, int((s4["endSec"] - 1.2) * SR), synth_sparkle_ding(db=-15.0), pan=0.15)
    # Shot 5: gavel slam + SEC approval chime
    add_mono(foley_bus, int((s5["startSec"] + 0.06) * SR), synth_stamp_thud(rng, db=-9.5), pan=-0.15)
    add_mono(foley_bus, int((s5["endSec"] - 1.25) * SR), synth_stamp_thud(rng, db=-10.0), pan=0.1)
    # Shot 6: drop-out silence before punchline + final zinger sparkle ding
    add_mono(foley_bus, int((s6["startSec"] + 0.05) * SR), synth_air_whoosh(rng, 220, 1600, 0.28, -16.0), pan=0.0)
    add_mono(foley_bus, int((total_sec - 0.40) * SR), synth_sparkle_ding(db=-13.0), pan=0.18)

    raw_mix = vo_bus + music_bus + foley_bus
    raw_mix_wav = AUDIO_DIR / "_raw_mix.wav"
    master_wav = AUDIO_DIR / "ep10_master_audio.wav"
    save_wav_16bit(raw_mix_wav, raw_mix, SR)
    lufs, tp = master_two_pass_lufs(raw_mix_wav, master_wav, target_i=-14.0, target_tp=-1.0)
    if raw_mix_wav.exists():
        raw_mix_wav.unlink()

    # Stage WAV & write ep10Data.ts cleanly
    STAGED_WAV.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, STAGED_WAV)

    ts_lines = [
        'import type { Caption } from "../types/timeline";',
        "",
        "export interface Ep10Shot { shot_id: number; name: string; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }",
        "",
        f"export const EP10_FPS = {FPS};",
        f"export const EP10_TOTAL_FRAMES = {exact_frames};",
        f"export const EP10_DURATION_SEC = {round(total_sec, 4)};",
        "",
        f"export const EP10_SHOTS: Ep10Shot[] = {json.dumps([{k: s[k] for k in ('shot_id', 'name', 'startFrame', 'endFrame', 'durationFrames', 'startSec', 'endSec')} for s in schedule], indent=2)};",
        "",
        f"export const EP10_CAPTIONS: Caption[] = {json.dumps(captions, indent=2)};",
        "",
    ]
    EP10_DATA_TS.write_text("\n".join(ts_lines), encoding="utf-8")

    print(f"[ep10_audio] OK | {total_sec:.3f}s ({exact_frames}f @ {FPS}fps) | Whisper={dev} ({len(words)} words) | I={lufs:.2f} LUFS | TP={tp:.2f} dBFS")
    for s in schedule:
        print(f"  Shot {s['shot_id']} ({s['name']}): {s['startSec']:.2f}s -> {s['endSec']:.2f}s ({s['durationFrames']}f)")


if __name__ == "__main__":
    main()
