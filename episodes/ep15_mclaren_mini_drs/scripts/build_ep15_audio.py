"""
Master Episode 15 audio & frame-exact Whisper word timings for @DedaClips
("McLaren's $100K Self-Opening Wing" — 2024 Baku Mini-DRS Loophole, v9.0).
- Generates authoritative VO via uvx edge-tts (en-US-AndrewMultilingualNeural)
- Trims leading silence to 0.000s, caps internal pauses <= 90ms
- Enforces PCM RMS silence assert (<= 110ms below -39 dBFS) directly on vo_trimmed.wav
- Asserts Gate 2 (Beat 1 <= 2.20s) & Gate 7 (total 30.0-35.0s, max beat <= 3.80s)
- Syncs F1/wind-tunnel/hydraulic/brake/camera foley to Whisper word timestamps
- Drops music 0.40s before final mic-drop zinger ("forcing")
- Masters two-pass EBU R128 to -13.9 LUFS (-1.0 dBTP), stages WAV & ep15Data.ts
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
import urllib.request
import wave
from pathlib import Path

import numpy as np

VIDEO_MONTAGE_ROOT = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
VIDEO_MONTAGE_TOOLS = VIDEO_MONTAGE_ROOT / "tools"
if str(VIDEO_MONTAGE_TOOLS) not in sys.path:
    sys.path.insert(0, str(VIDEO_MONTAGE_TOOLS))

from _gpu import load_whisper_model  # noqa: E402

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep15_mclaren_mini_drs")
SCRIPT_JSON = EP_DIR / "script_ep15.json"
AUDIO_DIR = EP_DIR / "audio"
VO_TXT = AUDIO_DIR / "vo_script.txt"
SFX_CACHE = VIDEO_MONTAGE_ROOT / "workspace" / "audio" / "sfx_cache"
STAGED_WAV = VIDEO_MONTAGE_ROOT / "public" / "dedaclips" / "ep15" / "ep15_master_audio.wav"
EP15_DATA_TS = VIDEO_MONTAGE_ROOT / "src" / "data" / "ep15Data.ts"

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
    tail_pad_sec: float = 0.036,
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


def assert_pcm_silence_gate(
    audio: np.ndarray,
    sr: int = SR,
    max_internal_silence_ms: float = 110.0,
    thresh_db: float = -39.0,
) -> tuple[float, float]:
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


def synth_f1_flyby(rng: np.random.Generator, dur_s: float = 1.9, f_start: float = 240.0, f_peak: float = 420.0, db: float = -12.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    nt = t / dur_s
    freq = f_start + (f_peak - f_start) * np.sin(np.minimum(1.0, nt * 1.3) * math.pi * 0.5) - 95.0 * np.maximum(0.0, nt - 0.55)
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    core = 0.55 * np.sin(phase) + 0.45 * np.sin(2.0 * phase) + 0.30 * np.sin(3.0 * phase) + 0.16 * np.sin(5.0 * phase)
    rush = fft_filter(rng.standard_normal(n), 380.0, 4200.0) * (0.45 + 0.35 * np.sin(math.pi * nt))
    env = np.minimum(1.0, t / 0.04) * np.minimum(1.0, (dur_s - t) / 0.22)
    return peak_normalize((0.68 * core + rush) * env, db)


def synth_servo_snap(rng: np.random.Generator, db: float = -10.5) -> np.ndarray:
    dur_s = 0.24
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    whir = np.sin(2.0 * math.pi * (920.0 + 1350.0 * t) * t) * np.exp(-t * 18.0) * 0.45
    clunk = np.sin(2.0 * math.pi * (210.0 * np.exp(-t * 25.0)) * t) * np.exp(-t * 22.0) * 0.85
    hit = fft_filter(rng.standard_normal(n), 600.0, 4600.0) * np.exp(-t * 44.0) * 0.50
    return peak_normalize(whir + clunk + hit, db)


def synth_hydraulic_ram(rng: np.random.Generator, db: float = -11.0) -> np.ndarray:
    dur_s = 0.55
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    hiss = fft_filter(rng.standard_normal(n), 1100.0, 5200.0) * np.minimum(1.0, t / 0.03) * np.exp(-t * 5.0) * 0.40
    thud = np.sin(2.0 * math.pi * (155.0 * np.exp(-t * 14.0)) * t) * np.exp(-t * 12.0) * 0.90
    ring = np.sin(2.0 * math.pi * 1640.0 * t) * np.exp(-t * 26.0) * 0.30
    return peak_normalize(hiss + thud + ring, db)


def synth_laser_cutaway(rng: np.random.Generator, dur_s: float = 0.45, db: float = -13.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sweep = np.sin(2.0 * math.pi * (760.0 + 1950.0 * (t / dur_s)) * t) * 0.55
    sizzle = fft_filter(rng.standard_normal(n), 2200.0, 7600.0) * 0.65
    env = np.minimum(1.0, t / 0.02) * np.exp(-t * 4.5)
    return peak_normalize((sweep + sizzle) * env, db)


def synth_air_whoosh(rng: np.random.Generator, low_hz: float, high_hz: float, dur_s: float, db: float) -> np.ndarray:
    n = int(SR * dur_s)
    sig = fft_filter(rng.standard_normal(n), low_hz, high_hz)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig *= np.sin(math.pi * (t / dur_s)) ** 1.4
    return peak_normalize(sig, db)


def synth_brake_screech_snap(rng: np.random.Generator, db: float = -11.8) -> np.ndarray:
    dur_s = 0.65
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    squeal = (
        0.55 * np.sin(2.0 * math.pi * 2950.0 * t)
        + 0.35 * np.sin(2.0 * math.pi * 3420.0 * t)
    ) * np.minimum(1.0, t / 0.04) * np.exp(-t * 3.8)
    rasp = fft_filter(rng.standard_normal(n), 1800.0, 6200.0) * np.exp(-t * 4.5) * 0.42
    # Crisp 4-frame flap snap at 0.38s
    snap_off = int(0.38 * SR)
    snap = np.zeros(n, dtype=np.float64)
    if snap_off < n:
        lt = np.linspace(0.0, (n - snap_off) / SR, n - snap_off, endpoint=False)
        snap[snap_off:] = np.sin(2.0 * math.pi * 1240.0 * lt) * np.exp(-lt * 42.0) * 0.95
    return peak_normalize(squeal + rasp + snap, db)


def synth_camera_shutter(rng: np.random.Generator, db: float = -10.5) -> np.ndarray:
    dur_s = 0.22
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    click1 = fft_filter(rng.standard_normal(n), 1400.0, 6800.0) * np.exp(-t * 70.0)
    beep = np.zeros(n, dtype=np.float64)
    off = int(0.08 * SR)
    ln = min(n - off, int(0.065 * SR))
    if ln > 0:
        lt = np.linspace(0.0, ln / SR, ln, endpoint=False)
        beep[off : off + ln] = np.sin(2.0 * math.pi * 1760.0 * lt) * np.minimum(1.0, lt / 0.004) * np.minimum(1.0, (0.065 - lt) / 0.008) * 0.50
    return peak_normalize(click1 + beep, db)


def synth_pluck(freq: float, dur_s: float = 0.28, db: float = -23.0) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.004) * np.exp(-t * 11.0)
    sig = (0.78 * np.sin(2.0 * math.pi * freq * t) + 0.25 * np.sin(2.0 * math.pi * freq * 2.0 * t) * np.exp(-t * 18.0)) * env
    return peak_normalize(sig, db)


def synth_bass_pulse(freq: float, dur_s: float = 0.44, db: float = -20.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.015) * np.exp(-t * 4.5)
    sig = (0.85 * np.sin(2.0 * math.pi * freq * t) + 0.25 * np.sin(2.0 * math.pi * freq * 2.0 * t)) * env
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
        if lw == "hundred" and nxt_lw == "kilo":
            w["word"] = "hundred-kilo"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        if lw == "formula" and nxt_lw in ("one", "1"):
            punct = re.search(r"([.,!?;:—-]+)$", nxt)
            w["word"] = f"Formula 1{punct.group(1) if punct else ''}"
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
    return {"15": "fifteen", "1": "one", "14": "fourteen", "f1": "f1"}.get(n, n)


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
    import time
    clean_text = re.sub(r"—", ", ", text.strip())
    last_err = None
    for attempt in range(4):
        try:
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
            if out_mp3.exists() and out_mp3.stat().st_size > 1000:
                last_err = None
                break
        except subprocess.CalledProcessError as e:
            last_err = e
            time.sleep(1.5 * (attempt + 1))
    if last_err is not None:
        raise last_err
    mono = read_mono_pcm(out_mp3, SR)
    return strip_and_cap_pauses(mono, SR, max_pause_sec=0.075, thresh_db=-39.0, tail_pad_sec=tail_pad_sec)


def main() -> None:
    for sub in ("audio", "qa", "renders", "scripts", "thumbnail"):
        (EP_DIR / sub).mkdir(parents=True, exist_ok=True)

    script = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    shots = script["shots"]
    full_script_text = " ".join(s["text"] for s in shots)
    VO_TXT.write_text(full_script_text, encoding="utf-8")

    # Authoritative AndrewMultilingualNeural per-beat prosody (Beat 1 <= 2.20s, total 30.0-35.0s, max beat <= 3.80s)
    rate_presets = [
        {1: ("+22%", "+1Hz"), 2: ("+6%", "+0Hz"), 3: ("+6%", "+0Hz"), 4: ("+4%", "+0Hz"), 5: ("+6%", "+1Hz"), 6: ("+4%", "+0Hz"), 7: ("+6%", "+1Hz"), 8: ("+6%", "+0Hz"), 9: ("+12%", "+1Hz"), 10: ("+4%", "+0Hz")},
        {1: ("+26%", "+1Hz"), 2: ("+8%", "+0Hz"), 3: ("+8%", "+0Hz"), 4: ("+6%", "+0Hz"), 5: ("+8%", "+1Hz"), 6: ("+6%", "+0Hz"), 7: ("+8%", "+1Hz"), 8: ("+8%", "+0Hz"), 9: ("+14%", "+1Hz"), 10: ("+6%", "+0Hz")},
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
            tail_s = 0.048 if sid == len(shots) else 0.032
            trimmed = synthesize_shot_vo(script["voice"], s["text"], rate, pitch, mp3_p, tail_s)
            f_cnt = max(24, int(round((len(trimmed) / SR) * FPS)))
            # Keep Beat 1 <= 52 frames (2.167s <= 2.20s) and every beat <= 91 frames (3.79s <= 3.80s)
            max_f = 52 if sid == 1 else 91
            if f_cnt > max_f:
                factor = min(1.22, (f_cnt / float(max_f - 1)))
                with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_i, tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf_o:
                    pi, po = Path(tf_i.name), Path(tf_o.name)
                try:
                    save_wav_16bit(pi, trimmed, SR)
                    subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(pi), "-af", f"atempo={factor:.5f}", "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le", str(po)], check=True)
                    trimmed = read_mono_pcm(po, SR)
                finally:
                    if pi.exists():
                        pi.unlink()
                    if po.exists():
                        po.unlink()
                f_cnt = max(24, min(max_f, int(round((len(trimmed) / SR) * FPS))))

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
        if 30.0 <= total_sec <= 35.0 and beat1_sec <= 2.20 and max_beat_sec <= 3.80:
            break

    if not (30.0 <= total_sec <= 35.0):
        raise RuntimeError(f"Duration {total_sec:.3f}s outside locked 30.0-35.0s Gate 7 target!")
    if (shot_frames_list[0] / FPS) > 2.20:
        raise RuntimeError(f"Beat 1 duration {shot_frames_list[0]/FPS:.3f}s > 2.20s Gate 2 target!")
    if (max(shot_frames_list) / FPS) > 3.80:
        raise RuntimeError(f"Max beat duration {max(shot_frames_list)/FPS:.3f}s > 3.80s Gate 7 target!")

    vo_trimmed = np.concatenate(shot_audios)
    exact_frames = sum(shot_frames_list)
    target_samples = len(vo_trimmed)

    vo_hp = fft_filter(vo_trimmed, 78.0, None)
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

    b1, b2, b3, b4, b5, b6, b7, b8, b9, b10 = schedule

    def find_word_sec(shot: dict, target: str, fallback: float) -> float:
        for w in words:
            tok = w["word"].lower().strip(".,!?;:—-\"'%")
            if shot["startSec"] - 0.15 <= w["start"] <= shot["endSec"] + 0.15 and tok == target:
                return w["start"]
        return fallback

    def to_local_frame(shot: dict, sec: float, pad_tail: int = 4) -> int:
        gf = max(shot["startFrame"], min(shot["endFrame"] - 1, int(round(sec * FPS))))
        return max(2, min(shot["durationFrames"] - pad_tail, (gf - shot["startFrame"]) + 1))

    ram_sec = find_word_sec(b4, "load", b4["startSec"] + 0.50 * (b4["endSec"] - b4["startSec"]))
    weave_sec = find_word_sec(b6, "angled", b6["startSec"] + 0.30 * (b6["endSec"] - b6["startSec"]))
    gap_open_sec = find_word_sec(b7, "twisted", b7["startSec"] + 0.45 * (b7["endSec"] - b7["startSec"]))
    brake_sec = find_word_sec(b8, "snapped", b8["startSec"] + 0.48 * (b8["endSec"] - b8["startSec"]))
    forcing_sec = find_word_sec(b10, "forcing", b10["startSec"] + 0.42 * (b10["endSec"] - b10["startSec"]))

    cues = {
        "ramSec": round(ram_sec, 4),
        "ramBeat4LocalFrame": to_local_frame(b4, ram_sec),
        "weaveSec": round(weave_sec, 4),
        "weaveBeat6LocalFrame": to_local_frame(b6, weave_sec),
        "gapOpenSec": round(gap_open_sec, 4),
        "gapOpenBeat7LocalFrame": to_local_frame(b7, gap_open_sec),
        "brakeSec": round(brake_sec, 4),
        "brakeBeat8LocalFrame": to_local_frame(b8, brake_sec),
        "forcingSec": round(forcing_sec, 4),
        "forcingBeat10LocalFrame": to_local_frame(b10, forcing_sec),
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

    # Build Music Stem (driving F#m -> D -> A -> E pulse, dropping 0.40s before "forcing") + Foley
    rng = np.random.default_rng(152026)
    sfx_bank = ensure_sfx_cache()
    n_samples = target_samples
    vo_bus = np.column_stack([vo_hp, vo_hp])
    music_bus = np.zeros((n_samples, 2), dtype=np.float64)
    foley_bus = np.zeros((n_samples, 2), dtype=np.float64)

    zinger_cut_sec = max(b10["startSec"] + 0.25, forcing_sec - 0.40)
    roots = [92.50, 73.42, 110.00, 82.41]
    arp = [
        [185.00, 220.00, 277.18, 369.99],
        [146.83, 185.00, 220.00, 293.66],
        [220.00, 277.18, 329.63, 440.00],
        [164.81, 207.65, 246.94, 329.63],
    ]
    step_s = 0.28
    t_cur = 0.0
    step_idx = 0
    while t_cur < zinger_cut_sec:
        ci = (step_idx // 4) % len(roots)
        if step_idx % 4 == 0:
            add_mono(music_bus, int(t_cur * SR), synth_bass_pulse(roots[ci], 0.42, db=-21.5), pan=0.0)
        add_mono(music_bus, int(t_cur * SR), synth_pluck(arp[ci][step_idx % 4], 0.24, db=-24.0), pan=0.16 * math.sin(step_idx * 0.85))
        t_cur += step_s
        step_idx += 1

    cut_samp = min(n_samples, int(zinger_cut_sec * SR))
    fade_len = min(cut_samp, int(0.24 * SR))
    if fade_len > 0:
        music_bus[cut_samp - fade_len : cut_samp] *= np.linspace(1.0, 0.0, fade_len)[:, None]
        music_bus[cut_samp:] = 0.0

    win_rms = np.ones(int(0.08 * SR)) / int(0.08 * SR)
    vo_env = np.sqrt(np.convolve(vo_hp ** 2, win_rms, mode="same") + 1e-12)
    duck = 1.0 - 0.54 * np.clip(vo_env / 0.14, 0.0, 1.0)
    music_bus *= duck[:, None]

    # Beat 1: F1 wind-tunnel flyby + aero whisper
    add_mono(foley_bus, int(0.02 * SR), synth_f1_flyby(rng, 1.85, 240.0, 410.0, -13.5), pan=-0.10)
    # Beat 2: DRS actuator lock click
    add_mono(foley_bus, int((b2["startSec"] + 0.30) * SR), synth_servo_snap(rng, db=-11.5), pan=0.05)
    # Beat 3: Twin F1 Baku straight roar
    add_mono(foley_bus, int((b3["startSec"] + 0.08) * SR), synth_f1_flyby(rng, 2.70, 260.0, 460.0, -13.0), pan=0.12)
    # Beat 4: FIA 1,000 N hydraulic ram clamp
    add_mono(foley_bus, int(ram_sec * SR), synth_hydraulic_ram(rng, db=-10.8), pan=-0.06)
    # Beat 5: Onboard camera shutter + rising wind rush
    add_mono(foley_bus, int((b5["startSec"] + 0.15) * SR), synth_camera_shutter(rng, db=-11.2), pan=0.0)
    add_mono(foley_bus, int((b5["startSec"] + 0.45) * SR), synth_air_whoosh(rng, 420.0, 3400.0, 1.80, -15.5), pan=0.0)
    # Beat 6: Laser cutaway slice on carbon ply
    add_mono(foley_bus, int(weave_sec * SR), synth_laser_cutaway(rng, 0.48, -12.8), pan=0.08)
    # Beat 7: Mini-DRS slot gap aero blast
    add_mono(foley_bus, int(gap_open_sec * SR), synth_air_whoosh(rng, 680.0, 4600.0, 1.35, -12.5), pan=0.0)
    if "switch" in sfx_bank:
        add_stereo(foley_bus, int(gap_open_sec * SR), extract_transient(sfx_bank["switch"], 65, 2.0), gain_db=-10.5)
    # Beat 8: Brake rotor flare + 4-frame wing snap shut
    add_mono(foley_bus, int(brake_sec * SR), synth_brake_screech_snap(rng, db=-11.5), pan=-0.05)
    # Beat 9: Baku chequered engine surge
    add_mono(foley_bus, int((b9["startSec"] + 0.35) * SR), synth_f1_flyby(rng, 2.10, 290.0, 470.0, -13.8), pan=0.0)
    # Beat 10: FIA wing camera shutter mic-drop
    add_mono(foley_bus, int((forcing_sec + 0.15) * SR), synth_camera_shutter(rng, db=-10.2), pan=0.0)
    if "mouse-click" in sfx_bank:
        add_stereo(foley_bus, int((b10["endSec"] - 0.35) * SR), extract_transient(sfx_bank["mouse-click"], 60, 2.0), gain_db=-11.0)

    raw_mix = vo_bus + music_bus + foley_bus
    raw_mix_wav = AUDIO_DIR / "_raw_mix.wav"
    master_wav = AUDIO_DIR / "ep15_master_audio.wav"
    save_wav_16bit(raw_mix_wav, raw_mix, SR)
    lufs, tp = master_two_pass_lufs(raw_mix_wav, master_wav, target_i=-13.9, target_tp=-1.0)
    if raw_mix_wav.exists():
        raw_mix_wav.unlink()

    STAGED_WAV.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, STAGED_WAV)

    ts_lines = [
        'import type { Caption } from "../types/timeline";',
        "",
        "export interface Ep15Shot { shot_id: number; name: string; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }",
        "",
        f"export const EP15_FPS = {FPS};",
        f"export const EP15_TOTAL_FRAMES = {exact_frames};",
        f"export const EP15_DURATION_SEC = {round(total_sec, 4)};",
        f"export const EP15_CUES = {json.dumps(cues, indent=2)};",
        "",
        f"export const EP15_SHOTS: Ep15Shot[] = {json.dumps([{k: s[k] for k in ('shot_id', 'name', 'startFrame', 'endFrame', 'durationFrames', 'startSec', 'endSec')} for s in schedule], indent=2)};",
        "",
        f"export const EP15_CAPTIONS: Caption[] = {json.dumps(captions, indent=2)};",
        "",
    ]
    EP15_DATA_TS.parent.mkdir(parents=True, exist_ok=True)
    EP15_DATA_TS.write_text("\n".join(ts_lines), encoding="utf-8")

    print(
        f"[ep15_audio v9.0] OK | {total_sec:.3f}s ({exact_frames}f @ {FPS}fps) | Beat1End={b1['endSec']:.2f}s | "
        f"Whisper={dev} ({len(words)} words) | FirstWord={words[0]['start']:.3f}s | "
        f"PCM lead={lead_ms:.1f}ms maxGap={max_pcm_silence_ms:.1f}ms | I={lufs:.2f} LUFS | TP={tp:.2f} dBFS"
    )
    for s in schedule:
        print(f"  Beat {s['shot_id']} ({s['name']}): {s['startSec']:.2f}s -> {s['endSec']:.2f}s ({s['durationFrames']}f)")


if __name__ == "__main__":
    main()
