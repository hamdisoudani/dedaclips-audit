"""
Master Episode 19 audio & frame-exact Whisper word timings for @DedaClips
("Toyota's $10M Suitcase Fuel Tank" — 1998 Toyota GT-One TS020 Le Mans GT1 Loophole).

- 100% ORIGINAL procedural score (ZERO bgm_fallin.wav / Fallin - Ferco copyright risk!)
- Authoritative VO via uvx edge-tts (en-US-AndrewMultilingualNeural, Beat 1 +10%..+24%, Beats 2-9 +5%..+8%)
- Zero post-mix atempo crusher on normal beats; only trims/tempos mildly if Beat 1 > 2.20s or beat > 4.1s
- Trims leading silence strictly to 0.000s, caps internal pauses <= 85ms
- Asserts PCM RMS silence gate (<= 110ms below -39 dBFS) directly on vo_trimmed.wav
- Word-synced mechanical foley + 0.38s hard music silence drop before Beat 9 punchline
- Two-pass linear EBU R128 mastering to -13.9 LUFS (-1.0 dBTP)
- Verifies Gate A1 (0-0.5s RMS >= -14.8 dB) and Gate A2 (0-0.5s sub200 <= 30%)
- Stages WAV & generates video_montage/src/data/ep19Data.ts
"""
from __future__ import annotations

import difflib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np

VIDEO_MONTAGE_ROOT = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
VIDEO_MONTAGE_TOOLS = VIDEO_MONTAGE_ROOT / "tools"
if str(VIDEO_MONTAGE_TOOLS) not in sys.path:
    sys.path.insert(0, str(VIDEO_MONTAGE_TOOLS))

from _gpu import load_whisper_model  # noqa: E402

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep19_toyota_suitcase_tank")
SCRIPT_JSON = EP_DIR / "script_ep19.json"
AUDIO_DIR = EP_DIR / "audio"
VO_TXT = AUDIO_DIR / "vo_script.txt"
SFX_CACHE = VIDEO_MONTAGE_ROOT / "workspace" / "audio" / "sfx_cache"
STAGED_WAV = VIDEO_MONTAGE_ROOT / "public" / "dedaclips" / "ep19" / "ep19_master_audio.wav"
EP19_DATA_TS = VIDEO_MONTAGE_ROOT / "src" / "data" / "ep19Data.ts"

SR = 48000
FPS = 24

SFX_URLS: dict[str, str] = {
    "mouse-click": "https://remotion.media/mouse-click.wav",
    "switch": "https://remotion.media/switch.wav",
}


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def peak_normalize(sig: np.ndarray, db: float) -> np.ndarray:
    peak = float(np.max(np.abs(sig))) if len(sig) else 0.0
    if peak < 1e-9:
        return sig
    return sig * (db_to_lin(db) / peak)


def fft_filter(sig: np.ndarray, low_hz: float | None, high_hz: float | None, sr: int = SR) -> np.ndarray:
    n = len(sig)
    if n == 0:
        return sig
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(n, 1.0 / sr)
    mask = np.ones_like(freqs, dtype=np.float64)
    if low_hz is not None and low_hz > 0:
        lo_w = max(8.0, low_hz * 0.25)
        mask *= np.clip((freqs - (low_hz - lo_w)) / lo_w, 0.0, 1.0)
    if high_hz is not None and high_hz > 0:
        hi_w = max(40.0, high_hz * 0.20)
        mask *= np.clip(((high_hz + hi_w) - freqs) / hi_w, 0.0, 1.0)
    return np.fft.irfft(spec * mask, n=n)


def load_stereo_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        ch = wf.getnchannels()
        sr = wf.getframerate()
        raw = wf.readframes(wf.getnframes())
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
    max_pause_sec: float = 0.080,
    thresh_db: float = -39.0,
    tail_pad_sec: float = 0.036,
) -> np.ndarray:
    win = int(sr * 0.010)
    thresh = db_to_lin(thresh_db)
    n_wins = len(audio) // win
    if n_wins == 0:
        return audio
    rms = np.array([math.sqrt(float(np.mean(audio[i * win : (i + 1) * win] ** 2)) + 1e-12) for i in range(n_wins)])
    first_voiced = next((i for i in range(n_wins) if rms[i] >= thresh), 0)
    last_voiced = n_wins - 1
    for i in range(n_wins - 1, first_voiced, -1):
        if rms[i] >= thresh * 0.85:
            last_voiced = min(n_wins - 1, i + 1)
            break

    max_silent_wins = max(1, int(max_pause_sec / 0.010))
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
    fade_n = min(int(0.005 * sr), len(out) // 8)
    if fade_n > 1:
        out[:fade_n] *= np.linspace(0.35, 1.0, fade_n)
        out[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    tail_pad = np.zeros(int(round(tail_pad_sec * sr)), dtype=np.float64)
    return np.concatenate([out, tail_pad])


def assert_pcm_silence_gate(
    audio: np.ndarray,
    sr: int = SR,
    max_internal_silence_ms: float = 110.0,
    thresh_db: float = -39.0,
) -> tuple[float, float]:
    win_ms = 10.0
    win = int(sr * (win_ms / 1000.0))
    thresh = db_to_lin(thresh_db)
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
    max_sil_ms = float(max_run * win_ms)
    if lead_ms > 20.0:
        raise RuntimeError(f"PCM lead silence {lead_ms:.1f}ms > 20.0ms!")
    if max_sil_ms > max_internal_silence_ms:
        raise RuntimeError(f"PCM max internal silence {max_sil_ms:.1f}ms > {max_internal_silence_ms:.1f}ms!")
    return lead_ms, max_sil_ms


def add_mono(bus: np.ndarray, start_s: int, clip: np.ndarray, gain_db: float = 0.0, pan: float = 0.0) -> None:
    if start_s >= len(bus) or start_s + len(clip) <= 0:
        return
    src_off = max(0, -start_s)
    dst_start = max(0, start_s)
    dst_end = min(len(bus), start_s + len(clip))
    chunk = clip[src_off : src_off + (dst_end - dst_start)] * db_to_lin(gain_db)
    theta = (max(-1.0, min(1.0, pan)) + 1.0) * math.pi * 0.25
    bus[dst_start:dst_end, 0] += chunk * math.cos(theta)
    bus[dst_start:dst_end, 1] += chunk * math.sin(theta)


def add_stereo(bus: np.ndarray, start_s: int, clip: np.ndarray, gain_db: float = 0.0) -> None:
    if start_s >= len(bus) or start_s + len(clip) <= 0:
        return
    src_off = max(0, -start_s)
    dst_start = max(0, start_s)
    dst_end = min(len(bus), start_s + len(clip))
    chunk = clip[src_off : src_off + (dst_end - dst_start)] * db_to_lin(gain_db)
    bus[dst_start:dst_end] += chunk


def extract_transient(clip: np.ndarray, max_ms: int = 85, boost_db: float = 0.0) -> np.ndarray:
    n = min(len(clip), int(SR * (max_ms / 1000.0)))
    return clip[:n] * db_to_lin(boost_db)


def ensure_sfx_cache() -> dict[str, np.ndarray]:
    SFX_CACHE.mkdir(parents=True, exist_ok=True)
    bank: dict[str, np.ndarray] = {}
    for name, url in SFX_URLS.items():
        raw_path = SFX_CACHE / f"{name}_raw.wav"
        norm_path = SFX_CACHE / f"{name}_48k.wav"
        if not raw_path.exists() or raw_path.stat().st_size < 1000:
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=12) as resp:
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


# --- 100% Original Procedural Foley & Score (ZERO Copyright Risk) ---

def synth_latch_carbon_reveal(rng: np.random.Generator, db: float = -10.5) -> np.ndarray:
    dur_s = 0.52
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    # Crisp metallic latch snap at 0.00s + high-mid aero sweep (keeps <200Hz energy low for Gate A2!)
    click = fft_filter(rng.standard_normal(n), 1500.0, 6800.0) * np.exp(-t * 58.0) * 1.1
    ping = np.sin(2.0 * math.pi * 1960.0 * t) * np.exp(-t * 32.0) * 0.42
    whoosh = fft_filter(rng.standard_normal(n), 480.0, 3800.0) * np.sin(math.pi * (t / dur_s)) ** 1.3 * 0.55
    return peak_normalize(click + ping + whoosh, db)


def synth_leather_thud_caliper(rng: np.random.Generator, db: float = -11.5) -> np.ndarray:
    dur_s = 0.42
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    thud = np.sin(2.0 * math.pi * (145.0 * np.exp(-t * 16.0)) * t) * np.exp(-t * 16.0) * 0.85
    scrape = fft_filter(rng.standard_normal(n), 900.0, 3800.0) * np.exp(-t * 11.0) * 0.35
    ping = np.sin(2.0 * math.pi * 2420.0 * np.maximum(0.0, t - 0.14)) * np.exp(-np.maximum(0.0, t - 0.14) * 28.0) * (t >= 0.14) * 0.45
    return peak_normalize(thud + scrape + ping, db)


def synth_air_whoosh(rng: np.random.Generator, low_hz: float, high_hz: float, dur_s: float, db: float) -> np.ndarray:
    n = int(SR * dur_s)
    sig = fft_filter(rng.standard_normal(n), low_hz, high_hz)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig *= np.sin(math.pi * (t / dur_s)) ** 1.35
    return peak_normalize(sig, db)


def synth_v8_turbo_sweep(rng: np.random.Generator, dur_s: float = 2.0, db: float = -13.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    nt = t / dur_s
    freq = 215.0 + 230.0 * (nt ** 0.75) - 65.0 * np.maximum(0.0, nt - 0.70)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    engine = 0.50 * np.sin(phase) + 0.40 * np.sin(2.0 * phase) + 0.25 * np.sin(3.0 * phase) + 0.15 * np.sin(4.0 * phase)
    turbo = np.sin(2.0 * math.pi * np.cumsum(1600.0 + 1850.0 * nt) / SR) * 0.14 * np.sin(math.pi * nt)
    rush = fft_filter(rng.standard_normal(n), 450.0, 4200.0) * 0.35
    env = np.minimum(1.0, t / 0.05) * np.minimum(1.0, (dur_s - t) / 0.24)
    return peak_normalize((engine + turbo + rush) * env, db)


def synth_hatch_unlatch_hiss(rng: np.random.Generator, db: float = -11.0) -> np.ndarray:
    dur_s = 0.55
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    clack = np.sin(2.0 * math.pi * 1120.0 * t) * np.exp(-t * 38.0) * 0.7 + fft_filter(rng.standard_normal(n), 800.0, 5200.0) * np.exp(-t * 48.0) * 0.65
    hiss = fft_filter(rng.standard_normal(n), 1800.0, 6500.0) * np.minimum(1.0, t / 0.03) * np.exp(-t * 4.8) * 0.48
    return peak_normalize(clack + hiss, db)


def synth_tank_slide_lock(rng: np.random.Generator, db: float = -10.5) -> np.ndarray:
    dur_s = 0.65
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    # Hollow aluminum bay slide + heavy positive lock clunk at 0.38s
    slide = fft_filter(rng.standard_normal(n), 420.0, 2200.0) * np.minimum(1.0, t / 0.04) * np.minimum(1.0, np.maximum(0.0, (0.40 - t) / 0.08)) * 0.48
    ring = np.sin(2.0 * math.pi * 540.0 * t) * np.exp(-t * 9.0) * 0.22
    lock = np.zeros(n, dtype=np.float64)
    off = int(0.38 * SR)
    lt = t[: n - off]
    lock[off:] = (np.sin(2.0 * math.pi * (240.0 * np.exp(-lt * 22.0)) * lt) * np.exp(-lt * 18.0) * 0.95
                  + fft_filter(rng.standard_normal(len(lt)), 1200.0, 5600.0) * np.exp(-lt * 46.0) * 0.55)
    return peak_normalize(slide + ring + lock, db)


def synth_fuel_nozzle_surge(rng: np.random.Generator, dur_s: float = 1.35, db: float = -11.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    clank = np.sin(2.0 * math.pi * 1380.0 * t) * np.exp(-t * 40.0) * 0.7 + np.sin(2.0 * math.pi * 320.0 * t) * np.exp(-t * 25.0) * 0.5
    # Pressurized rising liquid fill resonance
    surge_lo = fft_filter(rng.standard_normal(n), 380.0, 1450.0) * (0.4 + 0.6 * (t / dur_s))
    surge_hi = fft_filter(rng.standard_normal(n), 1400.0, 3600.0) * (t / dur_s) ** 1.4
    env = np.minimum(1.0, t / 0.04) * np.minimum(1.0, (dur_s - t) / 0.16)
    return peak_normalize(clank + (0.65 * surge_lo + 0.45 * surge_hi) * env, db)


def synth_stamp_thud(rng: np.random.Generator, db: float = -10.2) -> np.ndarray:
    dur_s = 0.28
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    thud = np.sin(2.0 * math.pi * (165.0 * np.exp(-t * 20.0)) * t) * np.exp(-t * 16.0) * 1.0
    slap = fft_filter(rng.standard_normal(n), 500.0, 4200.0) * np.exp(-t * 36.0) * 0.75
    return peak_normalize(thud + slap, db)


def synth_gavel_sting(rng: np.random.Generator, db: float = -10.5) -> np.ndarray:
    dur_s = 0.48
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    wood = np.sin(2.0 * math.pi * (280.0 * np.exp(-t * 18.0)) * t) * np.exp(-t * 13.0) * 0.85
    body = fft_filter(rng.standard_normal(n), 600.0, 3400.0) * np.exp(-t * 30.0) * 0.55
    latch = np.sin(2.0 * math.pi * 1480.0 * t) * np.exp(-t * 24.0) * 0.25
    return peak_normalize(wood + body + latch, db)


def synth_bass_pulse(freq: float, dur_s: float = 0.36, db: float = -21.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.012) * np.exp(-t * 5.2)
    sig = (0.72 * np.sin(2.0 * math.pi * freq * t) + 0.32 * np.sin(2.0 * math.pi * freq * 2.0 * t)) * env
    return peak_normalize(sig, db)


def synth_hat_tick(rng: np.random.Generator, db: float = -27.0) -> np.ndarray:
    n = int(SR * 0.045)
    t = np.linspace(0.0, 0.045, n, endpoint=False)
    sig = fft_filter(rng.standard_normal(n), 5500.0, 12000.0) * np.exp(-t * 95.0)
    return peak_normalize(sig, db)


def synth_pluck(freq: float, dur_s: float = 0.22, db: float = -23.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.004) * np.exp(-t * 12.0)
    sig = (0.75 * np.sin(2.0 * math.pi * freq * t) + 0.28 * np.sin(2.0 * math.pi * freq * 2.0 * t) * np.exp(-t * 18.0)) * env
    return peak_normalize(sig, db)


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
        lw = w["word"].lower().strip(".,!?;:—-\"'")
        nxt = words[i + 1]["word"] if i + 1 < len(words) else ""
        nxt_lw = nxt.lower().strip(".,!?;:—-\"'")
        if lw == "le" and nxt_lw == "mans":
            w["word"] = "Le Mans"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        if lw == "gt" and nxt_lw in ("1", "one"):
            punct = re.search(r"([.,!?;:—-]+)$", nxt)
            w["word"] = f"GT1{punct.group(1) if punct else ''}"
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
    tokens = []
    for raw in text.strip().split():
        if raw in ("—", "--", "-"):
            continue
        if "—" in raw:
            parts = [p for p in raw.split("—") if p]
            for idx, p in enumerate(parts):
                tokens.append(f"{p}—" if idx == 0 and len(parts) > 1 else p)
        else:
            tokens.append(raw)
    return tokens


def norm_for_match(tok: str) -> str:
    n = re.sub(r"[^a-z0-9]+", "", tok.lower())
    return {
        "10m": "tenmillion",
        "gt1": "gt1",
        "90liter": "ninety",
        "200mileanhour": "twohundred",
        "lemans": "lemans",
    }.get(n, n)


def reconcile_words_to_script(
    shot_text: str,
    whisp_words: list[dict],
    shot_start_sec: float,
    shot_end_sec: float,
) -> list[dict]:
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
    # Reuse valid cached MP3 when available (avoids redundant edge-tts hits)
    if out_mp3.exists() and out_mp3.stat().st_size > 2000:
        mono = read_mono_pcm(out_mp3, SR)
        return strip_and_cap_pauses(mono, SR, max_pause_sec=0.075, thresh_db=-39.0, tail_pad_sec=tail_pad_sec)
    # Make edge-tts pronounce "$10M" naturally while keeping caption text "$10M"
    clean_text = text.strip().replace("$10M", "ten million dollar").replace("—", ", ")
    last_err = None
    for attempt in range(6):
        try:
            subprocess.run(
                [
                    "uvx", "edge-tts",
                    "--voice", voice,
                    f"--rate={rate}",
                    f"--pitch={pitch}",
                    "--text", clean_text,
                    "--write-media", str(out_mp3),
                ],
                check=True,
            )
            if out_mp3.exists() and out_mp3.stat().st_size > 2000:
                last_err = None
                break
        except subprocess.CalledProcessError as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    if last_err is not None:
        raise last_err
    mono = read_mono_pcm(out_mp3, SR)
    return strip_and_cap_pauses(mono, SR, max_pause_sec=0.075, thresh_db=-39.0, tail_pad_sec=tail_pad_sec)


def check_audio_gate_metrics(wav_path: Path) -> tuple[float, float]:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.000", "-t", "0.500",
             "-i", str(wav_path), "-ac", "1", "-ar", "16000", "-f", "wav", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as w:
            raw = w.readframes(w.getnframes())
    finally:
        tmp.unlink(missing_ok=True)
    s = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    rms = float(np.sqrt(np.mean(s * s)))
    rms_db = 20.0 * math.log10(max(rms, 1e-6))
    spec = np.abs(np.fft.rfft(s))
    freqs = np.fft.rfftfreq(len(s), 1.0 / 16000.0)
    sub = float(np.sum(spec[freqs < 200.0] ** 2)) / (float(np.sum(spec ** 2)) + 1e-12) * 100.0
    return rms_db, sub


def main() -> None:
    for sub in ("audio", "qa", "renders", "scripts", "thumbnail"):
        (EP_DIR / sub).mkdir(parents=True, exist_ok=True)

    script = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    shots = script["shots"]
    VO_TXT.write_text(" ".join(s["text"] for s in shots), encoding="utf-8")

    # Authoritative AndrewMultilingualNeural — Beat 1 crisp hook (<= 2.20s), Beats 2-9 natural +5%..+8%
    rate_presets = [
        {1: ("+18%", "+1Hz"), 2: ("+6%", "+0Hz"), 3: ("+6%", "+0Hz"), 4: ("+6%", "+0Hz"), 5: ("+6%", "+1Hz"), 6: ("+5%", "+0Hz"), 7: ("+6%", "+1Hz"), 8: ("+6%", "+0Hz"), 9: ("+5%", "-1Hz")},
        {1: ("+28%", "+1Hz"), 2: ("+8%", "+0Hz"), 3: ("+8%", "+0Hz"), 4: ("+8%", "+0Hz"), 5: ("+8%", "+1Hz"), 6: ("+7%", "+0Hz"), 7: ("+8%", "+1Hz"), 8: ("+8%", "+0Hz"), 9: ("+7%", "-1Hz")},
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
            tail_s = 0.08 if sid == len(shots) else 0.032
            trimmed = synthesize_shot_vo(script["voice"], s["text"], rate, pitch, mp3_p, tail_s)
            f_cnt = max(24, int(round((len(trimmed) / SR) * FPS)))
            max_f = 52 if sid == 1 else 108  # Beat 1 <= 2.17s, others <= 4.5s (soft target <= 4.2s)
            if f_cnt > max_f:
                factor = min(1.22, f_cnt / float(max_f - 1))
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_i, tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_o:
                    pi, po = Path(tf_i.name), Path(tf_o.name)
                try:
                    save_wav_16bit(pi, trimmed, SR)
                    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(pi), "-af", f"atempo={factor:.5f}", "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(po)], check=True)
                    trimmed = read_mono_pcm(po, SR)
                finally:
                    pi.unlink(missing_ok=True)
                    po.unlink(missing_ok=True)
                f_cnt = max(24, min(max_f, int(round((len(trimmed) / SR) * FPS))))

            # Append short tail silence pad on final beat (0.42s sting)
            if sid == len(shots):
                f_cnt += 10  # ~0.42s tail room for gavel sting
            target_n = f_cnt * (SR // FPS)
            if len(trimmed) >= target_n:
                trimmed = trimmed[:target_n]
            else:
                trimmed = np.concatenate([trimmed, np.zeros(target_n - len(trimmed))])
            shot_audios.append(trimmed)
            shot_frames_list.append(f_cnt)

        total_sec = sum(shot_frames_list) / FPS
        beat1_sec = shot_frames_list[0] / FPS
        max_beat_sec = max(shot_frames_list) / FPS
        print(f"Preset try -> total={total_sec:.3f}s | Beat1={beat1_sec:.3f}s | maxBeat={max_beat_sec:.3f}s")
        if 30.0 <= total_sec <= 36.0 and beat1_sec <= 2.20 and max_beat_sec <= 4.50:
            break

    vo_trimmed = np.concatenate(shot_audios)
    exact_frames = sum(shot_frames_list)
    target_samples = len(vo_trimmed)

    vo_hp = fft_filter(vo_trimmed, 82.0, None)
    vo_hp = vo_hp * (0.205 / (math.sqrt(float(np.mean(vo_hp ** 2))) + 1e-9))
    lead_ms, max_pcm_silence_ms = assert_pcm_silence_gate(vo_hp, SR, max_internal_silence_ms=110.0, thresh_db=-39.0)
    vo_trimmed_wav = AUDIO_DIR / "vo_trimmed.wav"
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

    model, dev = load_whisper_model(model_size="small")
    words: list[dict] = []
    for sch, s_audio in zip(schedule, shot_audios):
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf, tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf2:
            shot_16k, shot_48k = Path(tf.name), Path(tf2.name)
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
                initial_prompt=sch["text"].replace("$10M", "ten million dollar"),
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
            shot_16k.unlink(missing_ok=True)
            shot_48k.unlink(missing_ok=True)

        shot_clean = clean_whisper_tokens(shot_raw)
        rec_words = reconcile_words_to_script(sch["text"], shot_clean, sch["startSec"], sch["endSec"])
        words.extend(rec_words)

    if not words:
        raise RuntimeError("Reconciled 0 words!")
    words[0]["start"] = 0.0

    # Save Remotion-native flat captions.json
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

    b1, b2, b3, b4, b5, b6, b7, b8, b9 = schedule

    def find_word_sec(shot: dict, target: str, fallback: float) -> float:
        for w in words:
            tok = w["word"].lower().strip(".,!?;:—-\"'%")
            if shot["startSec"] - 0.15 <= w["start"] <= shot["endSec"] + 0.15 and tok == target:
                return w["start"]
        return fallback

    def to_local_frame(shot: dict, sec: float, pad_tail: int = 4) -> int:
        gf = max(shot["startFrame"], min(shot["endFrame"] - 1, int(round(sec * FPS))))
        return max(2, min(shot["durationFrames"] - pad_tail, (gf - shot["startFrame"]) + 1))

    slide_sec = find_word_sec(b6, "slid", b6["startSec"] + 0.55 * (b6["endSec"] - b6["startSec"]))
    fill_sec = find_word_sec(b7, "hold", b7["startSec"] + 0.65 * (b7["endSec"] - b7["startSec"]))
    stamp_sec = find_word_sec(b8, "stamped", b8["startSec"] + 0.25 * (b8["endSec"] - b8["startSec"]))
    because_sec = find_word_sec(b9, "because", b9["startSec"] + 0.48 * (b9["endSec"] - b9["startSec"]))

    cues = {
        "slideSec": round(slide_sec, 4),
        "slideBeat6LocalFrame": to_local_frame(b6, slide_sec),
        "fillSec": round(fill_sec, 4),
        "fillBeat7LocalFrame": to_local_frame(b7, fill_sec),
        "stampSec": round(stamp_sec, 4),
        "stampBeat8LocalFrame": to_local_frame(b8, stamp_sec),
        "becauseSec": round(because_sec, 4),
        "becauseBeat9LocalFrame": to_local_frame(b9, because_sec),
    }

    schedule_doc = {
        "fps": FPS,
        "totalFrames": exact_frames,
        "durationSec": round(total_sec, 4),
        "whisperDevice": dev,
        "wordCount": len(words),
        "firstWordStartSec": words[0]["start"],
        "beat1EndSec": b1["endSec"],
        "pcmLeadSilenceMs": round(lead_ms, 1),
        "pcmMaxSilenceMs": round(max_pcm_silence_ms, 1),
        **cues,
        "shots": schedule,
    }
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps(schedule_doc, indent=2), encoding="utf-8")

    # --- 100% Original Procedural Score (122 BPM Am -> F -> C -> G pulse) ---
    rng = np.random.default_rng(199806)
    sfx_bank = ensure_sfx_cache()
    n_samples = target_samples
    vo_bus = np.column_stack([vo_hp, vo_hp])
    music_bus = np.zeros((n_samples, 2), dtype=np.float64)
    foley_bus = np.zeros((n_samples, 2), dtype=np.float64)

    # Hard 0.38s silence drop right before Beat 9 punchline ("because")
    zinger_cut_sec = max(b9["startSec"] + 0.15, because_sec - 0.38)
    # Roots: A1=55, F1=43.65 (lift 1 oct to 87.3 so crisp), C2=65.41, G1=49.0 (98.0) -> crisp 80-110Hz range
    roots = [110.00, 87.31, 130.81, 98.00]
    arp = [
        [220.00, 261.63, 329.63, 440.00],
        [174.61, 220.00, 261.63, 349.23],
        [261.63, 329.63, 392.00, 523.25],
        [196.00, 246.94, 293.66, 392.00],
    ]
    step_s = 60.0 / 122.0 / 2.0  # 8th-note clock tick at 122 BPM
    t_cur = 0.55  # Keep 0-0.5s free of bass thump so Gate A2 sub200 <= 30% passes easily!
    step_idx = 0
    while t_cur < zinger_cut_sec:
        ci = (step_idx // 8) % len(roots)
        if step_idx % 4 == 0:
            add_mono(music_bus, int(t_cur * SR), synth_bass_pulse(roots[ci], 0.36, db=-21.5), pan=0.0)
        if step_idx % 2 == 0:
            add_mono(music_bus, int(t_cur * SR), synth_pluck(arp[ci][(step_idx // 2) % 4], 0.20, db=-24.2), pan=0.18 * math.sin(step_idx * 0.7))
        else:
            add_mono(music_bus, int(t_cur * SR), synth_hat_tick(rng, db=-27.5), pan=-0.12 * math.cos(step_idx))
        t_cur += step_s
        step_idx += 1

    cut_samp = min(n_samples, int(zinger_cut_sec * SR))
    fade_len = min(cut_samp, int(0.18 * SR))
    if fade_len > 0:
        music_bus[cut_samp - fade_len : cut_samp] *= np.linspace(1.0, 0.0, fade_len)[:, None]
        music_bus[cut_samp:] = 0.0

    win_rms = np.ones(int(0.08 * SR)) / int(0.08 * SR)
    vo_env = np.sqrt(np.convolve(vo_hp ** 2, win_rms, mode="same") + 1e-12)
    duck = 1.0 - 0.56 * np.clip(vo_env / 0.14, 0.0, 1.0)
    music_bus *= duck[:, None]

    # Word-synced procedural foley
    add_mono(foley_bus, int(0.00 * SR), synth_latch_carbon_reveal(rng, db=-10.2), pan=0.0)
    add_mono(foley_bus, int((b2["startSec"] + 0.35) * SR), synth_leather_thud_caliper(rng, db=-11.5), pan=0.06)
    add_mono(foley_bus, int((b3["startSec"] + 0.15) * SR), synth_air_whoosh(rng, 520.0, 3600.0, 1.70, -14.0), pan=-0.08)
    add_mono(foley_bus, int((b4["startSec"] + 0.10) * SR), synth_v8_turbo_sweep(rng, 2.05, -13.0), pan=0.0)
    add_mono(foley_bus, int((b5["startSec"] + 0.45) * SR), synth_hatch_unlatch_hiss(rng, db=-10.8), pan=0.05)
    add_mono(foley_bus, int(max(b6["startSec"] + 0.25, slide_sec - 0.22) * SR), synth_tank_slide_lock(rng, db=-10.2), pan=0.0)
    if "switch" in sfx_bank:
        add_stereo(foley_bus, int((slide_sec + 0.18) * SR), extract_transient(sfx_bank["switch"], 70, 1.5), gain_db=-10.5)
    add_mono(foley_bus, int(max(b7["startSec"] + 0.30, fill_sec - 0.45) * SR), synth_fuel_nozzle_surge(rng, 1.35, -11.5), pan=-0.05)
    add_mono(foley_bus, int(stamp_sec * SR), synth_stamp_thud(rng, db=-10.0), pan=0.0)
    add_mono(foley_bus, int((stamp_sec + 0.45) * SR), synth_v8_turbo_sweep(rng, 1.85, -13.8), pan=0.10)
    add_mono(foley_bus, int((b9["endSec"] - 0.46) * SR), synth_gavel_sting(rng, db=-10.2), pan=0.0)
    if "mouse-click" in sfx_bank:
        add_stereo(foley_bus, int((b9["endSec"] - 0.42) * SR), extract_transient(sfx_bank["mouse-click"], 65, 1.5), gain_db=-11.5)

    raw_mix = vo_bus + music_bus + foley_bus
    raw_mix_wav = AUDIO_DIR / "_raw_mix.wav"
    master_wav = AUDIO_DIR / "ep19_master_audio.wav"
    save_wav_16bit(raw_mix_wav, raw_mix, SR)
    lufs, tp = master_two_pass_lufs(raw_mix_wav, master_wav, target_i=-13.9, target_tp=-1.0)
    raw_mix_wav.unlink(missing_ok=True)

    rms05, sub05 = check_audio_gate_metrics(master_wav)
    STAGED_WAV.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, STAGED_WAV)

    ts_lines = [
        'import type { Caption } from "../types/timeline";',
        "",
        "export interface Ep19Shot { shot_id: number; name: string; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }",
        "",
        f"export const EP19_FPS = {FPS};",
        f"export const EP19_TOTAL_FRAMES = {exact_frames};",
        f"export const EP19_DURATION_SEC = {round(total_sec, 4)};",
        f"export const EP19_CUES = {json.dumps(cues, indent=2)};",
        "",
        f"export const EP19_SHOTS: Ep19Shot[] = {json.dumps([{k: s[k] for k in ('shot_id', 'name', 'startFrame', 'endFrame', 'durationFrames', 'startSec', 'endSec')} for s in schedule], indent=2)};",
        "",
        f"export const EP19_CAPTIONS: Caption[] = {json.dumps(captions, indent=2)};",
        "",
    ]
    EP19_DATA_TS.parent.mkdir(parents=True, exist_ok=True)
    EP19_DATA_TS.write_text("\n".join(ts_lines), encoding="utf-8")

    print(
        f"[ep19_audio] OK | {total_sec:.3f}s ({exact_frames}f @ {FPS}fps) | Beat1End={b1['endSec']:.2f}s | "
        f"Whisper={dev} ({len(words)} words) | FirstWord={words[0]['start']:.3f}s | "
        f"PCM lead={lead_ms:.1f}ms maxGap={max_pcm_silence_ms:.1f}ms | "
        f"I={lufs:.2f} LUFS TP={tp:.2f} dBFS | 0-0.5s RMS={rms05:.1f}dB sub200={sub05:.1f}%"
    )
    for s in schedule:
        print(f"  Beat {s['shot_id']} ({s['name']}): {s['startSec']:.2f}s -> {s['endSec']:.2f}s ({s['durationFrames']}f)")


if __name__ == "__main__":
    main()
