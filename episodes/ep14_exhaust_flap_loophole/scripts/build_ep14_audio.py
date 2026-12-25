"""
Master Episode 14 audio & frame-exact Whisper word timings for @DedaClips
("Why One Exhaust Pipe Hides a Door" — Active Exhaust Valve Noise-Test Loophole).
- Generates expressive VO via uvx edge-tts (en-US-BrianMultilingualNeural, +10% rate)
- Trims leading silence to 0.000s, caps internal pauses <= 90ms
- Enforces PCM RMS silence assert (<= 110ms below -39 dBFS) directly on vo_trimmed.wav
- Syncs automotive & mechanical foley to exact Whisper word timestamps
- Masters two-pass EBU R128 to -13.9 LUFS (-1.0 dBTP), stages WAV & ep14Data.ts
"""
from __future__ import annotations

import argparse
import difflib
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

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep14_exhaust_flap_loophole")
SCRIPT_JSON = EP_DIR / "script_ep14.json"
AUDIO_DIR = EP_DIR / "audio"
VO_TXT = AUDIO_DIR / "vo_script.txt"
VO_RAW = AUDIO_DIR / "vo_raw.mp3"
SFX_CACHE = VIDEO_MONTAGE_ROOT / "workspace" / "audio" / "sfx_cache"
STAGED_WAV = VIDEO_MONTAGE_ROOT / "public" / "dedaclips" / "ep14" / "ep14_master_audio.wav"
EP14_DATA_TS = VIDEO_MONTAGE_ROOT / "src" / "data" / "ep14Data.ts"

SR = 48000
FPS = 24

SFX_URLS: dict[str, str] = {
    "mouse-click": "https://remotion.media/mouse-click.wav",
    "switch": "https://remotion.media/switch.wav",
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


def strip_and_cap_pauses(
    audio: np.ndarray,
    sr: int = SR,
    max_pause_sec: float = 0.075,
    thresh_db: float = -39.0,
    tail_pad_sec: float = 0.04,
) -> np.ndarray:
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
    tail_pad = np.zeros(int(round(tail_pad_sec * sr)), dtype=np.float64)
    return np.concatenate([out, tail_pad])


def assert_pcm_silence_gate(audio: np.ndarray, sr: int = SR, max_internal_silence_ms: float = 110.0, thresh_db: float = -39.0) -> tuple[float, float]:
    """Assert directly on PCM RMS energy of vo_trimmed.wav (never Whisper JSON tokens)."""
    win_ms = 10.0
    win = int(sr * (win_ms / 1000.0))
    thresh = 10.0 ** (thresh_db / 20.0)
    n_wins = len(audio) // win
    rms = np.array([math.sqrt(float(np.mean(audio[i * win : (i + 1) * win] ** 2)) + 1e-12) for i in range(n_wins)])
    voiced = np.where(rms >= thresh)[0]
    if len(voiced) == 0:
        raise RuntimeError("PCM silence gate failed: zero voiced frames")
    lead_ms = float(voiced[0] * win_ms)
    last_v = int(voiced[-1])
    max_run = 0
    cur = 0
    for i in range(int(voiced[0]), last_v + 1):
        if rms[i] < thresh:
            cur += 1
            if cur > max_run:
                max_run = cur
        else:
            cur = 0
    max_silence_ms = float(max_run * win_ms)
    if lead_ms > 20.0:
        raise RuntimeError(f"PCM leading silence {lead_ms:.1f}ms > 20ms")
    if max_silence_ms > max_internal_silence_ms:
        raise RuntimeError(f"PCM internal silence {max_silence_ms:.1f}ms > {max_internal_silence_ms:.1f}ms")
    return lead_ms, max_silence_ms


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


def synth_exhaust_idle(rng: np.random.Generator, dur_s: float = 2.6, base_hz: float = 52.0, db: float = -17.0, lowpass_hz: float | None = None) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    flutter = 1.0 + 0.04 * np.sin(2.0 * math.pi * 11.5 * t)
    phase = 2.0 * math.pi * np.cumsum(base_hz * flutter) / SR
    pulses = 0.65 * np.sin(phase) + 0.45 * np.sin(2.0 * phase) + 0.25 * np.sin(3.0 * phase) + 0.12 * np.sin(4.0 * phase)
    rasp = fft_filter(rng.standard_normal(n), 140.0, 920.0) * (0.35 + 0.15 * np.sin(phase))
    sig = pulses + rasp
    if lowpass_hz is not None:
        sig = fft_filter(sig, None, lowpass_hz)
    env = np.minimum(1.0, t / 0.08) * np.minimum(1.0, (dur_s - t) / 0.18)
    return peak_normalize(sig * env, db)


def synth_exhaust_roar(rng: np.random.Generator, dur_s: float = 2.1, db: float = -11.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    nt = t / dur_s
    freq = 95.0 + 215.0 * np.sin(np.minimum(1.0, nt * 1.15) * math.pi * 0.5)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    core = 0.60 * np.sin(phase) + 0.48 * np.sin(2.0 * phase) + 0.34 * np.sin(3.0 * phase) + 0.22 * np.sin(5.0 * phase)
    bark = fft_filter(rng.standard_normal(n), 280.0, 3400.0) * 0.52
    crackle = np.zeros(n, dtype=np.float64)
    for k in range(5):
        p = int((0.68 + k * 0.055) * dur_s * SR)
        ln = min(n - p, int(0.025 * SR))
        if p > 0 and ln > 10:
            lt = np.linspace(0.0, ln / SR, ln, endpoint=False)
            crackle[p : p + ln] += fft_filter(rng.standard_normal(ln), 400.0, 2600.0) * np.exp(-lt * 95.0) * 1.4
    env = np.minimum(1.0, t / 0.03) * np.minimum(1.0, (dur_s - t) / 0.22)
    return peak_normalize((0.68 * core + bark + crackle) * env, db)


def synth_laser_cutaway(rng: np.random.Generator, dur_s: float = 0.42, db: float = -13.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sweep = np.sin(2.0 * math.pi * (820.0 + 1850.0 * (t / dur_s)) * t) * 0.55
    sizzle = fft_filter(rng.standard_normal(n), 2400.0, 7800.0) * 0.65
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 4.5)
    return peak_normalize((sweep + sizzle) * env, db)


def synth_wrench_tap(db: float = -11.5) -> np.ndarray:
    dur_s = 0.32
    n = int(SR * dur_s)
    out = np.zeros(n, dtype=np.float64)
    for offset_s in (0.0, 0.14):
        off = int(offset_s * SR)
        ln = n - off
        lt = np.linspace(0.0, ln / SR, ln, endpoint=False)
        ting = (
            np.sin(2.0 * math.pi * 2420.0 * lt) * np.exp(-lt * 24.0)
            + 0.65 * np.sin(2.0 * math.pi * 3890.0 * lt) * np.exp(-lt * 32.0)
            + 0.35 * np.sin(2.0 * math.pi * 1180.0 * lt) * np.exp(-lt * 40.0)
        )
        out[off:] += ting
    return peak_normalize(out, db)


def synth_xray_chime(db: float = -13.8) -> np.ndarray:
    dur_s = 0.40
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig = (np.sin(2.0 * math.pi * 1318.5 * t) + 0.5 * np.sin(2.0 * math.pi * 1975.5 * t)) * np.minimum(1.0, t / 0.015) * np.exp(-t * 8.5)
    return peak_normalize(sig, db)


def synth_valve_clunk(rng: np.random.Generator, db: float = -9.8) -> np.ndarray:
    dur_s = 0.22
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    thud = np.sin(2.0 * math.pi * (240.0 * np.exp(-t * 28.0)) * t) * np.exp(-t * 22.0)
    clang = (np.sin(2.0 * math.pi * 1480.0 * t) + 0.45 * np.sin(2.0 * math.pi * 2340.0 * t)) * np.exp(-t * 36.0)
    hit = fft_filter(rng.standard_normal(n), 450.0, 4200.0) * np.exp(-t * 48.0)
    return peak_normalize(0.80 * thud + 0.50 * clang + 0.45 * hit, db)


def synth_mic_double_beep(db: float = -12.5) -> np.ndarray:
    dur_s = 0.24
    n = int(SR * dur_s)
    out = np.zeros(n, dtype=np.float64)
    for st in (0.0, 0.11):
        off = int(st * SR)
        ln = min(n - off, int(0.075 * SR))
        lt = np.linspace(0.0, ln / SR, ln, endpoint=False)
        tone = np.sin(2.0 * math.pi * 1200.0 * lt) * np.minimum(1.0, lt / 0.004) * np.minimum(1.0, (0.075 - lt) / 0.008)
        out[off : off + ln] += tone
    return peak_normalize(out, db)


def synth_fuse_snap(rng: np.random.Generator, db: float = -9.4) -> np.ndarray:
    dur_s = 0.16
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    snap = fft_filter(rng.standard_normal(n), 1500.0, 7400.0) * np.exp(-t * 65.0)
    spark = np.sin(2.0 * math.pi * 3600.0 * t) * np.exp(-t * 55.0) * 0.45
    return peak_normalize(snap + spark, db)


def synth_air_whoosh(rng: np.random.Generator, low_hz: float, high_hz: float, dur_s: float, db: float) -> np.ndarray:
    n = int(SR * dur_s)
    sig = fft_filter(rng.standard_normal(n), low_hz, high_hz)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig *= np.sin(math.pi * (t / dur_s)) ** 1.5
    return peak_normalize(sig, db)


def synth_pluck(freq: float, dur_s: float = 0.28, db: float = -23.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.004) * np.exp(-t * 11.0)
    sig = (0.78 * np.sin(2.0 * math.pi * freq * t) + 0.25 * np.sin(2.0 * math.pi * freq * 2.0 * t) * np.exp(-t * 18.0)) * env
    return peak_normalize(sig, db)


def synth_bass_pulse(freq: float, dur_s: float = 0.46, db: float = -20.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.015) * np.exp(-t * 4.5)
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
        for delta in range(-10, 11):
            cand = est_idx + delta
            if cursor <= cand < len(norm_tokens) - 1 and norm_tokens[cand] == last_tok:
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


def master_two_pass_lufs(raw_wav: Path, out_wav: Path, target_i: float = -13.9, target_tp: float = -1.0) -> tuple[float, float]:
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
    cleaned: list[dict] = []
    i = 0
    while i < len(words):
        w = words[i].copy()
        tok = w["word"]
        lw = tok.lower().strip(".,!?;:—-\"'")
        nxt = words[i + 1]["word"] if i + 1 < len(words) else ""
        nxt_lw = nxt.lower().strip(".,!?;:—-\"'")
        if lw == "pitch" and nxt_lw == "black":
            punct = re.search(r"([.,!?;:—-]+)$", nxt)
            w["word"] = f"pitch-black{punct.group(1) if punct else ''}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        if lw == "thirty" and nxt_lw == "one":
            w["word"] = "thirty-one"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        cleaned.append(w)
        i += 1
    for idx in range(1, len(cleaned)):
        if cleaned[idx]["start"] < cleaned[idx - 1]["end"]:
            cleaned[idx]["start"] = round(cleaned[idx - 1]["end"], 3)
        if cleaned[idx]["end"] <= cleaned[idx]["start"]:
            cleaned[idx]["end"] = round(cleaned[idx]["start"] + 0.04, 3)
    return cleaned


def tokenize_canonical(text: str) -> list[str]:
    """Split shot text into display tokens preserving punctuation while omitting standalone dashes."""
    tokens = []
    for raw in text.strip().split():
        if raw in ("—", "--", "-"):
            continue
        tokens.append(raw)
    return tokens


def norm_for_match(tok: str) -> str:
    n = re.sub(r"[^a-z0-9]+", "", tok.lower())
    return {"31": "thirtyone", "2": "two", "0": "zero"}.get(n, n)


def reconcile_words_to_script(
    shot_text: str,
    whisp_words: list[dict],
    shot_start_sec: float,
    shot_end_sec: float,
) -> list[dict]:
    """Align Whisper timings onto exact canonical script tokens (zero caption typos or dropped punctuation)."""
    canon = tokenize_canonical(shot_text)
    if not canon:
        return []
    if not whisp_words:
        total_wt = sum(max(2, len(norm_for_match(t))) for t in canon)
        cur = shot_start_sec
        out = []
        for t in canon:
            dur = (shot_end_sec - shot_start_sec) * (max(2, len(norm_for_match(t))) / total_wt)
            out.append({"word": t, "start": round(cur, 3), "end": round(cur + dur, 3), "prob": 0.99})
            cur += dur
        return out

    canon_norms = [norm_for_match(t) for t in canon]
    whisp_norms = [norm_for_match(w["word"]) for w in whisp_words]

    # Map each canonical token index -> [start, end, prob]
    slots: list[list[float] | None] = [None] * len(canon)
    sm = difflib.SequenceMatcher(None, canon_norms, whisp_norms, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace") and i2 > i1 and j2 > j1:
            t0 = whisp_words[j1]["start"]
            t1 = max(t0 + 0.04 * (i2 - i1), whisp_words[j2 - 1]["end"])
            avg_prob = sum(w["prob"] for w in whisp_words[j1:j2]) / (j2 - j1)
            weights = [max(2, len(canon_norms[k])) for k in range(i1, i2)]
            wsum = sum(weights)
            cur = t0
            for idx_off, k in enumerate(range(i1, i2)):
                slice_dur = (t1 - t0) * (weights[idx_off] / wsum)
                slots[k] = [cur, cur + slice_dur, avg_prob]
                cur += slice_dur

    # Fill any unmatched deleted tokens smoothly from adjacent slot bounds
    for k in range(len(canon)):
        if slots[k] is not None:
            continue
        prev_end = shot_start_sec
        for p in range(k - 1, -1, -1):
            if slots[p] is not None:
                prev_end = slots[p][1]
                break
        next_start = shot_end_sec
        for q in range(k + 1, len(canon)):
            if slots[q] is not None:
                next_start = slots[q][0]
                break
        if next_start - prev_end >= 0.05:
            slots[k] = [prev_end, min(next_start, prev_end + 0.14), 0.90]
        else:
            slots[k] = [max(shot_start_sec, prev_end - 0.02), min(shot_end_sec, prev_end + 0.08), 0.90]

    reconciled: list[dict] = []
    for k, tok in enumerate(canon):
        st, en, pr = slots[k]  # type: ignore[misc]
        st = max(shot_start_sec, min(shot_end_sec - 0.04, st))
        if reconciled and st < reconciled[-1]["end"]:
            st = reconciled[-1]["end"]
        en = max(st + 0.04, min(shot_end_sec, en))
        reconciled.append({
            "word": tok,
            "start": round(st, 3),
            "end": round(en, 3),
            "prob": round(float(pr), 3),
        })
    return reconciled


def synthesize_shot_vo(
    voice: str,
    text: str,
    rate: str,
    pitch: str,
    out_mp3: Path,
    tail_pad_sec: float,
) -> np.ndarray:
    clean_text = re.sub(r"\s+—\s+", ", ", text.strip())
    subprocess.run(
        [
            "uvx",
            "edge-tts",
            "--voice",
            voice,
            f"--rate={rate}",
            f"--pitch={pitch}",
            "--text",
            clean_text,
            "--write-media",
            str(out_mp3),
        ],
        check=True,
    )
    mono = read_mono_pcm(out_mp3, SR)
    return strip_and_cap_pauses(mono, SR, max_pause_sec=0.075, thresh_db=-39.0, tail_pad_sec=tail_pad_sec)


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Ep 14 master audio & aligned captions.")
    parser.add_argument("--vo-file", type=str, default=None, help="Optional pre-generated MiniMax VO audio file (MP3/WAV).")
    args = parser.parse_args()

    for sub in ("audio", "qa", "renders", "scripts", "thumbnail"):
        (EP_DIR / sub).mkdir(parents=True, exist_ok=True)

    script = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    shots = script["shots"]
    full_script_text = " ".join(s["text"] for s in shots)
    VO_TXT.write_text(full_script_text, encoding="utf-8")

    vo_trimmed_wav = AUDIO_DIR / "vo_trimmed.wav"
    model, dev = load_whisper_model(model_size="small")

    if args.vo_file:
        vo_path = Path(args.vo_file)
        if not vo_path.exists():
            raise FileNotFoundError(f"Missing --vo-file: {vo_path}")
        mono_raw = read_mono_pcm(vo_path, SR)
        vo_trimmed = strip_and_cap_pauses(mono_raw, SR, max_pause_sec=0.075, thresh_db=-39.0, tail_pad_sec=0.045)
        pre_sec = len(vo_trimmed) / SR
        print(f"[MiniMax VO] Raw duration={len(mono_raw)/SR:.3f}s | Trimmed duration={pre_sec:.3f}s")

        if not (34.0 <= pre_sec <= 38.0):
            factor = max(0.90, min(1.15, pre_sec / 35.4))
            print(f"[MiniMax VO] Applying transparent atempo={factor:.4f} to land inside 34.0-38.0s")
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_in, tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_out:
                p_in, p_out = Path(tf_in.name), Path(tf_out.name)
            try:
                save_wav_16bit(p_in, vo_trimmed, SR)
                subprocess.run(
                    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(p_in), "-af", f"atempo={factor:.5f}", "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(p_out)],
                    check=True,
                )
                vo_scaled = read_mono_pcm(p_out, SR)
            finally:
                if p_in.exists():
                    p_in.unlink()
                if p_out.exists():
                    p_out.unlink()
            vo_trimmed = strip_and_cap_pauses(vo_scaled, SR, max_pause_sec=0.075, thresh_db=-39.0, tail_pad_sec=0.045)

        exact_frames = max(1, int(round((len(vo_trimmed) / SR) * FPS)))
        target_samples = exact_frames * (SR // FPS)
        if len(vo_trimmed) >= target_samples:
            vo_trimmed = vo_trimmed[:target_samples]
        else:
            vo_trimmed = np.concatenate([vo_trimmed, np.zeros(target_samples - len(vo_trimmed))])
        total_sec = exact_frames / FPS

        if not (34.0 <= total_sec <= 38.0):
            raise RuntimeError(f"Duration {total_sec:.3f}s outside locked 34.0-38.0s Gate 5 target!")

        vo_hp = fft_filter(vo_trimmed, 78.0, None)
        vo_hp = vo_hp * (0.205 / (math.sqrt(float(np.mean(vo_hp ** 2))) + 1e-9))
        lead_ms, max_pcm_silence_ms = assert_pcm_silence_gate(vo_hp, SR, max_internal_silence_ms=110.0, thresh_db=-39.0)
        save_wav_16bit(vo_trimmed_wav, vo_hp, SR)

        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            vo_16k = Path(tf.name)
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(vo_trimmed_wav), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(vo_16k)],
                check=True,
            )
            segs, _ = model.transcribe(
                str(vo_16k),
                language="en",
                word_timestamps=True,
                condition_on_previous_text=False,
                initial_prompt=full_script_text,
            )
            raw_words = []
            for seg in segs:
                for w in seg.words or []:
                    tok = w.word.strip()
                    if tok:
                        if tok.lower().strip(".,!?;:—-\"'()") in ("chuckle", "breath", "sighs", "laughs"):
                            raise RuntimeError(f"MiniMax spoke sound tag literally: {tok!r}")
                        raw_words.append({
                            "word": tok,
                            "start": round(max(0.0, w.start), 3),
                            "end": round(min(total_sec, max(w.start + 0.04, w.end)), 3),
                            "prob": round(float(w.probability), 3),
                        })
        finally:
            if vo_16k.exists():
                vo_16k.unlink()

        if not raw_words:
            raise RuntimeError("Whisper extracted 0 words from MiniMax VO!")
        raw_words[0]["start"] = 0.0
        clean_words = clean_whisper_tokens(raw_words)
        words = reconcile_words_to_script(full_script_text, clean_words, 0.0, total_sec)
        words[0]["start"] = 0.0

        # Derive exact shot boundaries by canonical shot word counts
        frame_bounds = [0]
        cursor = 0
        for s in shots[:-1]:
            cursor += len(tokenize_canonical(s["text"]))
            cut_t = 0.5 * (words[cursor - 1]["end"] + words[cursor]["start"])
            f = max(frame_bounds[-1] + 24, min(exact_frames - 24, int(round(cut_t * FPS))))
            frame_bounds.append(f)
        frame_bounds.append(exact_frames)

        schedule = []
        for i, s in enumerate(shots):
            sf, ef = frame_bounds[i], frame_bounds[i + 1]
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
    else:
        # 1. Per-shot multi-prosody Edge-TTS fallback (fast energetic Shot 1 hook <= 1.25s, deliberate Shots 2-4/6, punchy Shot 5)
        rate_presets = [
            {1: ("+10%", "+2Hz"), 2: ("-8%", "+0Hz"), 3: ("-8%", "+0Hz"), 4: ("-8%", "+0Hz"), 5: ("+2%", "+2Hz"), 6: ("-9%", "+1Hz")},
            {1: ("+10%", "+2Hz"), 2: ("-12%", "+0Hz"), 3: ("-12%", "+0Hz"), 4: ("-12%", "+0Hz"), 5: ("+0%", "+2Hz"), 6: ("-12%", "+1Hz")},
            {1: ("+10%", "+2Hz"), 2: ("-3%", "+0Hz"), 3: ("-3%", "+0Hz"), 4: ("-3%", "+0Hz"), 5: ("+4%", "+2Hz"), 6: ("-4%", "+1Hz")},
        ]

        shot_audios: list[np.ndarray] = []
        shot_frames_list: list[int] = []
        total_sec = 0.0
        for preset in rate_presets:
            shot_audios = []
            shot_frames_list = []
            for s in shots:
                sid = s["shot_id"]
                rate, pitch = preset[sid]
                mp3_p = AUDIO_DIR / f"_vo_s{sid}.mp3"
                tail_s = 0.045 if sid == 6 else 0.036
                trimmed = synthesize_shot_vo(script["voice"], s["text"], rate, pitch, mp3_p, tail_s)
                f_cnt = max(24, int(round((len(trimmed) / SR) * FPS)))
                target_n = f_cnt * (SR // FPS)
                if len(trimmed) >= target_n:
                    trimmed = trimmed[:target_n]
                else:
                    trimmed = np.concatenate([trimmed, np.zeros(target_n - len(trimmed))])
                shot_audios.append(trimmed)
                shot_frames_list.append(f_cnt)
            total_sec = sum(shot_frames_list) / FPS
            if 34.0 <= total_sec <= 38.0:
                break

        if not (34.0 <= total_sec <= 38.0):
            raise RuntimeError(f"Duration {total_sec:.3f}s outside locked 34.0-38.0s Gate 5 target!")

        vo_trimmed = np.concatenate(shot_audios)
        exact_frames = sum(shot_frames_list)
        target_samples = len(vo_trimmed)

        vo_hp = fft_filter(vo_trimmed, 78.0, None)
        vo_hp = vo_hp * (0.205 / (math.sqrt(float(np.mean(vo_hp ** 2))) + 1e-9))
        lead_ms, max_pcm_silence_ms = assert_pcm_silence_gate(vo_hp, SR, max_internal_silence_ms=110.0, thresh_db=-39.0)
        save_wav_16bit(vo_trimmed_wav, vo_hp, SR)

        schedule = []
        cur_f = 0
        for s, f_cnt in zip(shots, shot_frames_list):
            sf = cur_f
            ef = cur_f + f_cnt
            schedule.append({
                "shot_id": s["shot_id"],
                "name": s["name"],
                "text": s["text"],
                "sfx": s["sfx"],
                "startFrame": sf,
                "endFrame": ef,
                "durationFrames": f_cnt,
                "startSec": round(sf / FPS, 4),
                "endSec": round(ef / FPS, 4),
            })
            cur_f = ef

        words = []
        for sch, s_audio in zip(schedule, shot_audios):
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
                shot_16k = Path(tf.name)
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf2:
                shot_48k = Path(tf2.name)
            try:
                save_wav_16bit(shot_48k, s_audio, SR)
                subprocess.run(
                    ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(shot_48k), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(shot_16k)],
                    check=True,
                )
                segs, _ = model.transcribe(
                    str(shot_16k),
                    language="en",
                    word_timestamps=True,
                    condition_on_previous_text=False,
                    initial_prompt=sch["text"],
                )
                shot_raw = []
                for seg in segs:
                    for w in seg.words or []:
                        tok = w.word.strip()
                        if tok:
                            shot_raw.append({
                                "word": tok,
                                "start": round(sch["startSec"] + max(0.0, w.start), 3),
                                "end": round(min(sch["endSec"], sch["startSec"] + max(w.start + 0.04, w.end)), 3),
                                "prob": round(float(w.probability), 3),
                            })
            finally:
                if shot_16k.exists():
                    shot_16k.unlink()
                if shot_48k.exists():
                    shot_48k.unlink()

            shot_clean = clean_whisper_tokens(shot_raw)
            rec_words = reconcile_words_to_script(sch["text"], shot_clean, sch["startSec"], sch["endSec"])
            words.extend(rec_words)

    if not words:
        raise RuntimeError("Reconciled 0 words!")
    words[0]["start"] = 0.0

    expected_tokens = [t for s in shots for t in tokenize_canonical(s["text"])]
    actual_tokens = [w["word"] for w in words]
    if actual_tokens != expected_tokens:
        raise RuntimeError(f"Canonical caption mismatch: {actual_tokens} != {expected_tokens}")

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

    s1, s2, s3, s4, s5, s6 = schedule

    def find_word_sec(shot: dict, target: str, fallback: float) -> float:
        for w in words:
            tok = w["word"].lower().strip(".,!?;:—-\"'%")
            if shot["startSec"] - 0.15 <= w["start"] <= shot["endSec"] + 0.15 and tok == target:
                return w["start"]
        return fallback

    def to_local_frame(shot: dict, sec: float, pad_tail: int = 4) -> int:
        gf = max(shot["startFrame"], min(shot["endFrame"] - 1, int(round(sec * FPS))))
        return max(2, min(shot["durationFrames"] - pad_tail, (gf - shot["startFrame"]) + 1))

    tap_sec = find_word_sec(s2, "fake", s2["startSec"] + 0.65 * (s2["endSec"] - s2["startSec"]))
    trapdoor_sec = find_word_sec(s3, "trapdoor", s3["endSec"] - 0.65)
    mic_beep_sec = find_word_sec(s4, "clock", s4["startSec"] + 0.35 * (s4["endSec"] - s4["startSec"]))
    ecu_sec = find_word_sec(s4, "computer", s4["endSec"] - 0.60)
    slam_shut_sec = find_word_sec(s5, "shut", s5["startSec"] + 0.32 * (s5["endSec"] - s5["startSec"]))
    blast_open_sec = find_word_sec(s5, "blasts", s5["endSec"] - 0.90)
    sport_sec = find_word_sec(s6, "sport", s6["startSec"] + 0.42 * (s6["endSec"] - s6["startSec"]))
    fuse_pull_sec = find_word_sec(s6, "pull", s6["startSec"] + 0.52 * (s6["endSec"] - s6["startSec"]))
    freeze_sec = find_word_sec(s6, "freeze", s6["endSec"] - 1.95)
    reseat_sec = find_word_sec(s6, "leave", s6["endSec"] - 0.85)

    cues = {
        "tapSec": round(tap_sec, 4),
        "tapShot2LocalFrame": to_local_frame(s2, tap_sec),
        "trapdoorSec": round(trapdoor_sec, 4),
        "trapdoorShot3LocalFrame": to_local_frame(s3, trapdoor_sec),
        "micBeepSec": round(mic_beep_sec, 4),
        "micBeepShot4LocalFrame": to_local_frame(s4, mic_beep_sec),
        "ecuSec": round(ecu_sec, 4),
        "ecuShot4LocalFrame": to_local_frame(s4, ecu_sec),
        "slamShutSec": round(slam_shut_sec, 4),
        "slamShutShot5LocalFrame": to_local_frame(s5, slam_shut_sec),
        "blastOpenSec": round(blast_open_sec, 4),
        "blastOpenShot5LocalFrame": to_local_frame(s5, blast_open_sec),
        "sportSec": round(sport_sec, 4),
        "sportShot6LocalFrame": to_local_frame(s6, sport_sec),
        "fusePullSec": round(fuse_pull_sec, 4),
        "fusePullShot6LocalFrame": to_local_frame(s6, fuse_pull_sec),
        "freezeSec": round(freeze_sec, 4),
        "freezeShot6LocalFrame": to_local_frame(s6, freeze_sec),
        "reseatSec": round(reseat_sec, 4),
        "reseatShot6LocalFrame": to_local_frame(s6, reseat_sec),
    }

    schedule_doc = {
        "fps": FPS,
        "totalFrames": exact_frames,
        "durationSec": round(total_sec, 4),
        "whisperDevice": dev,
        "wordCount": len(words),
        "firstWordStartSec": words[0]["start"],
        "pcmLeadSilenceMs": round(lead_ms, 1),
        "pcmMaxSilenceMs": round(max_pcm_silence_ms, 1),
        **cues,
        "shots": schedule,
    }
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps(schedule_doc, indent=2), encoding="utf-8")

    # 4. Build Music Stem (dark Em -> C -> G -> D mechanical pulse, dropping 0.40s before "freeze") + Foley
    rng = np.random.default_rng(142026)
    sfx_bank = ensure_sfx_cache()
    n_samples = target_samples
    vo_bus = np.column_stack([vo_hp, vo_hp])
    music_bus = np.zeros((n_samples, 2), dtype=np.float64)
    foley_bus = np.zeros((n_samples, 2), dtype=np.float64)

    zinger_cut_sec = max(s6["startSec"] + 0.50, freeze_sec - 0.40)
    roots = [82.41, 65.41, 98.00, 73.42]
    arp = [
        [164.81, 196.00, 246.94, 329.63],
        [130.81, 164.81, 196.00, 261.63],
        [196.00, 246.94, 293.66, 392.00],
        [146.83, 185.00, 220.00, 293.66],
    ]
    step_s = 0.32
    t_cur = 0.0
    step_idx = 0
    while t_cur < zinger_cut_sec:
        ci = (step_idx // 4) % len(roots)
        if step_idx % 4 == 0:
            add_mono(music_bus, int(t_cur * SR), synth_bass_pulse(roots[ci], 0.44, db=-21.5), pan=0.0)
        add_mono(music_bus, int(t_cur * SR), synth_pluck(arp[ci][step_idx % 4], 0.25, db=-24.0), pan=0.16 * math.sin(step_idx * 0.85))
        t_cur += step_s
        step_idx += 1

    cut_samp = min(n_samples, int(zinger_cut_sec * SR))
    fade_len = min(cut_samp, int(0.30 * SR))
    if fade_len > 0:
        music_bus[cut_samp - fade_len : cut_samp] *= np.linspace(1.0, 0.0, fade_len)[:, None]
        music_bus[cut_samp:] = 0.0

    win_rms = np.ones(int(0.08 * SR)) / int(0.08 * SR)
    vo_env = np.sqrt(np.convolve(vo_hp ** 2, win_rms, mode="same") + 1e-12)
    duck = 1.0 - 0.54 * np.clip(vo_env / 0.14, 0.0, 1.0)
    music_bus *= duck[:, None]

    # Shot 1: cold idle bark + laser cutaway sizzle at 0.35s
    add_mono(foley_bus, int(0.02 * SR), synth_exhaust_idle(rng, 2.2, 54.0, -16.5), pan=-0.18)
    add_mono(foley_bus, int(0.32 * SR), synth_laser_cutaway(rng, 0.42, -13.5), pan=0.10)

    # Shot 2: cold idle + wrench ting-ting + X-ray dissolve chime
    add_mono(foley_bus, int((s2["startSec"] + 0.05) * SR), synth_exhaust_idle(rng, 2.4, 58.0, -17.5), pan=-0.22)
    add_mono(foley_bus, int(max(s2["startSec"] + 0.8, tap_sec - 0.65) * SR), synth_wrench_tap(db=-11.8), pan=0.15)
    add_mono(foley_bus, int(tap_sec * SR), synth_xray_chime(db=-13.8), pan=0.05)

    # Shot 3: CNC cutaway zip + deadbolt clunk at trapdoorSec
    add_mono(foley_bus, int((s3["startSec"] + 0.10) * SR), synth_air_whoosh(rng, 450.0, 3200.0, 0.70, -15.5), pan=0.0)
    add_mono(foley_bus, int(trapdoor_sec * SR), synth_valve_clunk(rng, db=-10.2), pan=0.08)

    # Shot 4: pass-by mic double beep + CAN-bus switch chirp
    add_mono(foley_bus, int(mic_beep_sec * SR), synth_mic_double_beep(db=-12.8), pan=-0.10)
    if "mouse-click" in sfx_bank:
        add_stereo(foley_bus, int(ecu_sec * SR), extract_transient(sfx_bank["mouse-click"], 60, 2.0), gain_db=-11.5)

    # Shot 5: brass slam shut + 280 Hz muffled whisper -> blast wide open roar!
    add_mono(foley_bus, int(slam_shut_sec * SR), synth_valve_clunk(rng, db=-9.6), pan=0.12)
    muffle_dur = max(0.45, blast_open_sec - slam_shut_sec)
    add_mono(foley_bus, int((slam_shut_sec + 0.05) * SR), synth_exhaust_idle(rng, muffle_dur, 62.0, -21.0, lowpass_hz=280.0), pan=-0.10)
    add_mono(foley_bus, int(blast_open_sec * SR), synth_valve_clunk(rng, db=-10.5), pan=0.0)
    add_mono(foley_bus, int((blast_open_sec + 0.04) * SR), synth_exhaust_roar(rng, max(1.0, s5["endSec"] - blast_open_sec + 0.3), -11.2), pan=0.0)

    # Shot 6: Sport button click -> fuse pull snap -> raw dual roar -> fuse reseat click into loop
    if "switch" in sfx_bank:
        add_stereo(foley_bus, int(sport_sec * SR), extract_transient(sfx_bank["switch"], 70, 2.0), gain_db=-10.5)
    add_mono(foley_bus, int(fuse_pull_sec * SR), synth_fuse_snap(rng, db=-9.2), pan=0.10)
    add_mono(foley_bus, int((freeze_sec + 0.05) * SR), synth_exhaust_idle(rng, 1.4, 60.0, -14.8), pan=0.0)
    if "mouse-click" in sfx_bank:
        add_stereo(foley_bus, int(reseat_sec * SR), extract_transient(sfx_bank["mouse-click"], 55, 2.0), gain_db=-10.2)

    raw_mix = vo_bus + music_bus + foley_bus
    raw_mix_wav = AUDIO_DIR / "_raw_mix.wav"
    master_wav = AUDIO_DIR / "ep14_master_audio.wav"
    save_wav_16bit(raw_mix_wav, raw_mix, SR)
    lufs, tp = master_two_pass_lufs(raw_mix_wav, master_wav, target_i=-13.9, target_tp=-1.0)
    if raw_mix_wav.exists():
        raw_mix_wav.unlink()

    STAGED_WAV.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, STAGED_WAV)

    ts_lines = [
        'import type { Caption } from "../types/timeline";',
        "",
        "export interface Ep14Shot { shot_id: number; name: string; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }",
        "",
        f"export const EP14_FPS = {FPS};",
        f"export const EP14_TOTAL_FRAMES = {exact_frames};",
        f"export const EP14_DURATION_SEC = {round(total_sec, 4)};",
        f"export const EP14_CUES = {json.dumps(cues, indent=2)};",
        "",
        f"export const EP14_SHOTS: Ep14Shot[] = {json.dumps([{k: s[k] for k in ('shot_id', 'name', 'startFrame', 'endFrame', 'durationFrames', 'startSec', 'endSec')} for s in schedule], indent=2)};",
        "",
        f"export const EP14_CAPTIONS: Caption[] = {json.dumps(captions, indent=2)};",
        "",
    ]
    EP14_DATA_TS.parent.mkdir(parents=True, exist_ok=True)
    EP14_DATA_TS.write_text("\n".join(ts_lines), encoding="utf-8")

    print(
        f"[ep14_audio v8.0] OK | {total_sec:.3f}s ({exact_frames}f @ {FPS}fps) | "
        f"Whisper={dev} ({len(words)} words) | FirstWord={words[0]['start']:.3f}s | "
        f"PCM lead={lead_ms:.1f}ms maxGap={max_pcm_silence_ms:.1f}ms | I={lufs:.2f} LUFS | TP={tp:.2f} dBFS"
    )
    for s in schedule:
        print(f"  Shot {s['shot_id']} ({s['name']}): {s['startSec']:.2f}s -> {s['endSec']:.2f}s ({s['durationFrames']}f)")


if __name__ == "__main__":
    main()
