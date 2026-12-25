"""
Master Episode 13 v2 audio & frame-exact Whisper word timings for @JustDedaClips
("How an F1 Team Hid 140 Pounds of Lead" — 1984 Tyrrell 012 Detroit GP Scandal).
- Generates VO via uvx edge-tts (en-US-AndrewMultilingualNeural, +11% rate)
- Strips leading silence so Word 1 starts at 0.000s, caps internal pauses <= 90ms
- Syncs foley to exact Whisper word timestamps:
  * cutOpenSec ("cut"): metallic blade slice + spilling lead shot
  * scaleSec ("540"): weighbridge beep + pit hose lock
  * blastSec ("blasted"): high-pressure BB stream + scale PASS chime
  * blewSec ("blew"): pressurized overflow burst + 1.45s stereo pellet rain
  * erasedSec ("erased"): music cut 0.40s prior + heavy FIA tribunal slam
- Masters to -14.0 LUFS (-1.0 dBTP), stages WAV & ep13Data.ts to video_montage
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

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep13_tyrrell_lead_tank")
SCRIPT_JSON = EP_DIR / "script_ep13.json"
AUDIO_DIR = EP_DIR / "audio"
VO_TXT = AUDIO_DIR / "vo_script.txt"
VO_RAW = AUDIO_DIR / "vo_raw.mp3"
SFX_CACHE = VIDEO_MONTAGE_ROOT / "workspace" / "audio" / "sfx_cache"
STAGED_WAV = VIDEO_MONTAGE_ROOT / "public" / "dedaclips" / "ep13" / "ep13_master_audio.wav"
EP13_DATA_TS = VIDEO_MONTAGE_ROOT / "src" / "data" / "ep13Data.ts"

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


def strip_and_cap_pauses(audio: np.ndarray, sr: int = SR, max_pause_sec: float = 0.090, thresh_db: float = -39.0) -> np.ndarray:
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
    tail_pad = np.zeros(int(round(0.11 * sr)), dtype=np.float64)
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


def synth_f1_pass(rng: np.random.Generator, dur_s: float = 0.88, db: float = -14.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    norm_t = t / dur_s
    freq = np.where(
        norm_t <= 0.42,
        420.0 + 380.0 * (norm_t / 0.42) ** 1.25,
        800.0 - 430.0 * (np.maximum(0.0, norm_t - 0.42) / 0.58) ** 0.9,
    )
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    roar = 0.60 * np.sin(phase) + 0.36 * np.sin(2.0 * phase) + 0.22 * np.sin(3.0 * phase)
    aero = fft_filter(rng.standard_normal(n), 380.0, 4400.0) * 0.44
    env = np.sin(math.pi * norm_t) ** 1.2
    return peak_normalize((0.68 * roar + aero) * env, db)


def synth_blade_slice(rng: np.random.Generator, db: float = -12.0) -> np.ndarray:
    """Crisp metallic rubber-tank slice + quick water slosh."""
    dur_s = 0.28
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    zing = (np.sin(2.0 * math.pi * (1450.0 + 950.0 * np.exp(-t * 24.0)) * t)) * np.exp(-t * 28.0)
    rip = fft_filter(rng.standard_normal(n), 900.0, 5800.0) * np.exp(-t * 20.0)
    return peak_normalize(0.65 * zing + 0.72 * rip, db)


def synth_scale_beep(db: float = -12.5) -> np.ndarray:
    """Short digital scale warning beep."""
    dur_s = 0.16
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    sig = (np.sin(2.0 * math.pi * 1320.0 * t) + 0.25 * np.sin(2.0 * math.pi * 2640.0 * t)) * np.minimum(1.0, t / 0.004) * np.exp(-t * 16.0)
    return peak_normalize(sig, db)


def synth_scale_ding(db: float = -10.2) -> np.ndarray:
    dur_s = 0.38
    n = int(SR * dur_s)
    out = np.zeros(n, dtype=np.float64)
    for f_hz, start_s in ((1046.5, 0.0), (1567.98, 0.085)):
        off = int(start_s * SR)
        ln = n - off
        lt = np.linspace(0.0, ln / SR, ln, endpoint=False)
        tone = (
            np.sin(2.0 * math.pi * f_hz * lt)
            + 0.38 * np.sin(2.0 * math.pi * (f_hz * 2.0) * lt)
        ) * np.minimum(1.0, lt / 0.003) * np.exp(-lt * 13.5)
        out[off:] += tone
    return peak_normalize(out, db)


def synth_hose_pump(rng: np.random.Generator, dur_s: float = 0.72, db: float = -13.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    lock_clunk = np.sin(2.0 * math.pi * (190.0 * np.exp(-t * 18.0)) * t) * np.exp(-t * 28.0)
    surge = fft_filter(rng.standard_normal(n), 450.0, 2900.0) * (np.sin(math.pi * (t / dur_s)) ** 0.85)
    pulse = 0.25 * np.sin(2.0 * math.pi * 115.0 * t) * np.minimum(1.0, t / 0.04) * np.exp(-np.maximum(0.0, t - 0.15) * 3.5)
    return peak_normalize(0.65 * lock_clunk + 0.75 * surge + pulse, db)


def synth_lead_pellets(rng: np.random.Generator, dur_s: float = 1.45, db: float = -10.8, n_pings: int = 58) -> np.ndarray:
    n = int(SR * dur_s)
    stereo = np.zeros((n, 2), dtype=np.float64)
    for k in range(n_pings):
        base_t = (k / max(1, n_pings - 1)) * (dur_s - 0.08) + float(rng.uniform(-0.02, 0.02))
        off = max(0, min(n - 64, int(base_t * SR)))
        ping_len = min(n - off, int(rng.uniform(0.022, 0.055) * SR))
        lt = np.linspace(0.0, ping_len / SR, ping_len, endpoint=False)
        f1 = float(rng.uniform(2200.0, 6500.0))
        f2 = f1 * float(rng.uniform(1.38, 1.62))
        ping = (
            np.sin(2.0 * math.pi * f1 * lt)
            + 0.45 * np.sin(2.0 * math.pi * f2 * lt)
            + 0.20 * fft_filter(rng.standard_normal(ping_len), 2400.0, 6500.0)
        ) * np.exp(-lt * float(rng.uniform(75.0, 125.0)))
        pan = float(np.clip(-0.45 + 0.90 * (k / max(1, n_pings - 1)) + rng.uniform(-0.18, 0.18), -0.85, 0.85))
        theta = (pan + 1.0) * math.pi * 0.25
        stereo[off : off + ping_len, 0] += ping * math.cos(theta)
        stereo[off : off + ping_len, 1] += ping * math.sin(theta)
    pk = float(np.max(np.abs(stereo))) + 1e-12
    return stereo * (db_to_lin(db) / pk)


def synth_vent_pop(rng: np.random.Generator, db: float = -9.8) -> np.ndarray:
    dur_s = 0.26
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    f_sweep = 120.0 + 300.0 * (1.0 - np.exp(-t * 55.0))
    phase = 2.0 * math.pi * np.cumsum(f_sweep) / SR
    thump = np.sin(phase) * np.exp(-t * 24.0)
    hiss = fft_filter(rng.standard_normal(n), 1800.0, 7200.0) * np.exp(-t * 52.0)
    return peak_normalize(0.80 * thump + 0.65 * hiss, db)


def synth_stamp_thud(rng: np.random.Generator, db: float = -9.0) -> np.ndarray:
    dur_s = 0.44
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    body = np.sin(2.0 * math.pi * (102.0 * np.exp(-t * 12.0)) * t) * np.exp(-t * 10.5)
    metallic = (np.sin(2.0 * math.pi * 620.0 * t) + 0.45 * np.sin(2.0 * math.pi * 1160.0 * t)) * np.exp(-t * 24.0)
    transient = fft_filter(rng.standard_normal(n), 180.0, 2200.0) * np.exp(-t * 38.0)
    return peak_normalize(0.85 * body + 0.35 * metallic + 0.42 * transient, db)


def synth_pluck(freq: float, dur_s: float = 0.32, db: float = -21.5) -> np.ndarray:
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    env = np.minimum(1.0, t / 0.004) * np.exp(-t * 10.5)
    sig = (0.78 * np.sin(2.0 * math.pi * freq * t) + 0.26 * np.sin(2.0 * math.pi * freq * 2.0 * t) * np.exp(-t * 18.0)) * env
    return peak_normalize(sig, db)


def synth_bass_pulse(freq: float, dur_s: float = 0.50, db: float = -19.5) -> np.ndarray:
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
        for delta in range(-12, 13):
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


def _trailing_punct(tok: str) -> str:
    m = re.search(r"([.,!?;:]+)$", tok)
    return m.group(1) if m else ""


def clean_whisper_tokens(words: list[dict]) -> list[dict]:
    """Deterministic cleanup for Tyrrell, Brundle, Detroit, FIA, V8, 540, 27.5%, 140, compounds."""
    cleaned: list[dict] = []
    i = 0
    while i < len(words):
        w = words[i].copy()
        raw_tok = w["word"]
        lw = raw_tok.lower().strip(".,!?;:-")
        nxt = words[i + 1]["word"] if i + 1 < len(words) else ""
        nxt_lw = nxt.lower().strip(".,!?;:-")

        if lw in ("tyrrell", "tyrell", "terrell", "tiril", "tyril", "tiral", "trl", "tyrrell's", "tyrell's", "terrell's", "tyrrells", "tyrells", "trl's"):
            punct = _trailing_punct(raw_tok)
            poss = "'s" in lw or lw.endswith("ls")
            w["word"] = ("Tyrrell's" if poss else "Tyrrell") + punct
        elif lw in ("brundle", "brundell", "brindle", "bundle", "brundles", "brundle's", "brundell's", "brindle's", "bundle's"):
            punct = _trailing_punct(raw_tok)
            poss = "'s" in lw or lw.endswith("les")
            w["word"] = ("Brundle's" if poss else "Brundle") + punct
        elif lw == "detroit":
            w["word"] = f"Detroit{_trailing_punct(raw_tok)}"
        elif lw == "fia" or raw_tok.upper().strip(".,!?;:") in ("F.I.A.", "FIA"):
            w["word"] = f"FIA{_trailing_punct(raw_tok)}"
        elif lw in ("v8", "v-8"):
            w["word"] = f"V8{_trailing_punct(raw_tok)}"
        elif lw == "v" and nxt_lw in ("8", "eight"):
            punct = _trailing_punct(nxt)
            w["word"] = f"V8{punct}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "underway":
            w["word"] = f"underweight{_trailing_punct(raw_tok)}"
        elif lw == "a" and cleaned and cleaned[-1]["word"].lower().strip(".,!?;:") == "had" and nxt_lw == "hit":
            w["word"] = "to"
        elif lw in ("540", "five40") and nxt_lw in ("kilo", "kilos", "kg"):
            cleaned.append({**w, "word": "540"})
            cleaned.append({**words[i + 1], "word": f"{nxt.lower()}"})
            i += 2
            continue
        elif lw == "27" and nxt.strip() == ".5" and i + 2 < len(words) and words[i + 2]["word"].strip().rstrip(".,!?;:") in ("%", "percent"):
            punct = _trailing_punct(words[i + 2]["word"])
            w["word"] = f"27.5%{punct}"
            w["end"] = words[i + 2]["end"]
            cleaned.append(w)
            i += 3
            continue
        elif lw == "27.5" and nxt_lw in ("%", "percent"):
            punct = _trailing_punct(nxt)
            w["word"] = f"27.5%{punct}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw in ("140", "one-forty") and nxt_lw in ("lb", "lbs", "pound", "pounds"):
            w["word"] = "140"
        elif lw == "mid" and nxt_lw == "race":
            punct = _trailing_punct(nxt)
            w["word"] = f"mid-race{punct}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "post" and nxt_lw == "race":
            punct = _trailing_punct(nxt)
            w["word"] = f"post-race{punct}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "pit" and nxt_lw == "stop":
            punct = _trailing_punct(nxt)
            w["word"] = f"pit-stop{punct}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "pitboxes":
            punct = _trailing_punct(raw_tok)
            mid_t = round(0.5 * (float(w["start"]) + float(w["end"])), 3)
            cleaned.append({**w, "word": "pit", "end": mid_t})
            cleaned.append({**w, "word": f"boxes{punct}", "start": mid_t})
            i += 1
            continue
        elif raw_tok.startswith("-"):
            w["word"] = raw_tok.lstrip("-")
        elif lw == "blue" and cleaned and cleaned[-1]["word"].lower().strip(".,!?;:-") in ("pressure", "pressures"):
            w["word"] = f"blew{_trailing_punct(raw_tok)}"

        cleaned.append(w)
        i += 1

    for idx in range(1, len(cleaned)):
        if cleaned[idx]["start"] < cleaned[idx - 1]["end"]:
            cleaned[idx]["start"] = round(cleaned[idx - 1]["end"], 3)
        if cleaned[idx]["end"] <= cleaned[idx]["start"]:
            cleaned[idx]["end"] = round(cleaned[idx]["start"] + 0.04, 3)
    return cleaned


def main() -> None:
    for sub in ("audio", "qa", "renders", "scripts", "thumbnail"):
        (EP_DIR / sub).mkdir(parents=True, exist_ok=True)

    script = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    VO_TXT.write_text(" ".join(s["text"] for s in script["shots"]), encoding="utf-8")

    # 1. Generate raw voiceover with edge-tts (+11% snappy pace)
    subprocess.run(
        [
            "uvx",
            "edge-tts",
            "--voice",
            script["voice"],
            "--rate=+11%",
            "-f",
            str(VO_TXT),
            "--write-media",
            str(VO_RAW),
        ],
        check=True,
    )

    # 2. Trim leading silence to 0.000s, cap internal gaps <= 90ms, snap to 24fps grid
    mono_raw = read_mono_pcm(VO_RAW, SR)
    vo_trimmed = strip_and_cap_pauses(mono_raw, SR, max_pause_sec=0.090, thresh_db=-39.0)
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
        segs, _ = model.transcribe(
            str(vo_16k),
            language="en",
            word_timestamps=True,
            condition_on_previous_text=False,
            initial_prompt="1984 Detroit Grand Prix Formula One Ken Tyrrell Martin Brundle V8 540 kilos FIA 27.5% fuel.",
        )
        raw_words = []
        for seg in segs:
            for w in seg.words or []:
                tok = w.word.strip()
                if tok:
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
        raise RuntimeError("Whisper extracted 0 words from vo_trimmed.wav")
    raw_words[0]["start"] = 0.0

    words = clean_whisper_tokens(raw_words)
    schedule = align_shots_to_words(script["shots"], words, total_sec)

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

    cut_open_sec = find_word_sec(s1, "cut", s1["startSec"] + 0.58 * (s1["endSec"] - s1["startSec"]))
    cut_open_local_f1 = to_local_frame(s1, cut_open_sec)

    scale_sec = find_word_sec(s3, "540", s3["startSec"] + 0.42 * (s3["endSec"] - s3["startSec"]))
    scale_local_f3 = to_local_frame(s3, scale_sec)

    blast_sec = find_word_sec(s4, "blasted", s4["startSec"] + 0.42 * (s4["endSec"] - s4["startSec"]))
    blast_local_f4 = to_local_frame(s4, blast_sec)

    blew_sec = find_word_sec(s5, "blew", s5["startSec"] + 0.36 * (s5["endSec"] - s5["startSec"]))
    blew_local_f5 = to_local_frame(s5, blew_sec)

    erased_sec = find_word_sec(s6, "erased", s6["endSec"] - 1.35)
    erased_local_f6 = to_local_frame(s6, erased_sec)

    schedule_doc = {
        "fps": FPS,
        "totalFrames": exact_frames,
        "durationSec": round(total_sec, 4),
        "whisperDevice": dev,
        "wordCount": len(words),
        "firstWordStartSec": words[0]["start"],
        "cutOpenSec": round(cut_open_sec, 4),
        "cutOpenShot1LocalFrame": cut_open_local_f1,
        "scaleSec": round(scale_sec, 4),
        "scaleShot3LocalFrame": scale_local_f3,
        "blastSec": round(blast_sec, 4),
        "blastShot4LocalFrame": blast_local_f4,
        "blewSec": round(blew_sec, 4),
        "blewShot5LocalFrame": blew_local_f5,
        "erasedSec": round(erased_sec, 4),
        "erasedShot6LocalFrame": erased_local_f6,
        "shots": schedule,
    }
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps(schedule_doc, indent=2), encoding="utf-8")

    # 4. Build Stereo Motorsport Heist Pulse Bed (Dm -> Bb -> F -> A7) + Word-Locked Foley
    rng = np.random.default_rng(198406)
    sfx_bank = ensure_sfx_cache()
    n_samples = target_samples
    vo_bus = np.column_stack([vo_hp, vo_hp])
    music_bus = np.zeros((n_samples, 2), dtype=np.float64)
    foley_bus = np.zeros((n_samples, 2), dtype=np.float64)

    # Drop music cleanly 0.40s before "erased" on Shot 6
    zinger_cut_sec = max(s6["startSec"] + 0.50, erased_sec - 0.40)

    roots = [73.42, 58.27, 87.31, 110.00]  # Dm -> Bb -> F -> A7
    arp = [
        [146.83, 174.61, 220.00, 293.66],
        [116.54, 146.83, 174.61, 233.08],
        [174.61, 220.00, 261.63, 349.23],
        [220.00, 277.18, 329.63, 392.00],
    ]
    step_s = 0.34
    t_cur = 0.0
    step_idx = 0
    while t_cur < zinger_cut_sec:
        chord_idx = (step_idx // 4) % len(roots)
        if step_idx % 4 == 0:
            add_mono(music_bus, int(t_cur * SR), synth_bass_pulse(roots[chord_idx], 0.48, db=-20.5), pan=0.0)
        note_f = arp[chord_idx][step_idx % 4]
        add_mono(music_bus, int(t_cur * SR), synth_pluck(note_f, 0.28, db=-23.5), pan=0.18 * math.sin(step_idx * 0.9))
        t_cur += step_s
        step_idx += 1

    cut_samp = min(n_samples, int(zinger_cut_sec * SR))
    fade_len = min(cut_samp, int(0.32 * SR))
    if fade_len > 0:
        music_bus[cut_samp - fade_len : cut_samp] *= np.linspace(1.0, 0.0, fade_len)[:, None]
        music_bus[cut_samp:] = 0.0

    win_rms = np.ones(int(0.08 * SR)) / int(0.08 * SR)
    vo_env = np.sqrt(np.convolve(vo_hp ** 2, win_rms, mode="same") + 1e-12)
    duck = 1.0 - 0.52 * np.clip(vo_env / 0.14, 0.0, 1.0)
    music_bus *= duck[:, None]

    # Shot 1: Cosworth V8 flyby (0.45s) + metallic slice + lead spill clatter on cutOpenSec
    add_mono(foley_bus, int(0.45 * SR), synth_f1_pass(rng, 0.85, -14.8), pan=0.10)
    add_mono(foley_bus, int(cut_open_sec * SR), synth_blade_slice(rng, db=-12.0), pan=0.05)
    add_stereo(foley_bus, int((cut_open_sec + 0.12) * SR), synth_lead_pellets(rng, 1.15, -11.5, 42), gain_db=0.0)

    # Shot 2: Turbo vs high-revving V8 overtake flyby + aero whoosh
    add_mono(foley_bus, int((s2["startSec"] + 0.25) * SR), synth_f1_pass(rng, 0.92, -14.2), pan=-0.16)
    add_mono(foley_bus, int((s2["endSec"] - 0.85) * SR), synth_air_whoosh(rng, 240.0, 1850.0, 0.34, -15.8), pan=0.14)

    # Shot 3: Scale beep on scaleSec + pressurized pit hose lock at endSec - 1.4s
    add_mono(foley_bus, int(scale_sec * SR), synth_scale_beep(db=-12.2), pan=-0.06)
    lock_t = max(s3["startSec"] + 0.5, s3["endSec"] - 1.40)
    if "switch" in sfx_bank:
        add_stereo(foley_bus, int(lock_t * SR), extract_transient(sfx_bank["switch"], 70, 2.0), gain_db=-10.5)
    add_mono(foley_bus, int((lock_t + 0.10) * SR), synth_hose_pump(rng, 0.72, -13.2), pan=0.08)

    # Shot 4: Pressurized lead pellet blast starting at blastSec + scale PASS chime at endSec - 0.55s
    add_stereo(foley_bus, int(blast_sec * SR), synth_lead_pellets(rng, 1.45, -10.8, 56), gain_db=0.0)
    add_mono(foley_bus, int((s4["endSec"] - 0.55) * SR), synth_scale_ding(db=-10.0), pan=0.14)

    # Shot 5: Pressurized vent burst pop on exact blewSec + 1.45s stereo metallic BB rain
    add_mono(foley_bus, int(blew_sec * SR), synth_vent_pop(rng, db=-9.6), pan=-0.05)
    add_stereo(foley_bus, int((blew_sec + 0.08) * SR), synth_lead_pellets(rng, 1.45, -10.4, 62), gain_db=0.0)

    # Shot 6: Subtle lab transition whoosh + heavy FIA tribunal slam on exact erasedSec
    add_mono(foley_bus, int((s6["startSec"] + 0.08) * SR), synth_air_whoosh(rng, 220.0, 1700.0, 0.28, -16.5), pan=0.0)
    add_mono(foley_bus, int(erased_sec * SR), synth_stamp_thud(rng, db=-9.0), pan=0.0)

    raw_mix = vo_bus + music_bus + foley_bus
    raw_mix_wav = AUDIO_DIR / "_raw_mix.wav"
    master_wav = AUDIO_DIR / "ep13_master_audio.wav"
    save_wav_16bit(raw_mix_wav, raw_mix, SR)
    lufs, tp = master_two_pass_lufs(raw_mix_wav, master_wav, target_i=-14.0, target_tp=-1.0)
    if raw_mix_wav.exists():
        raw_mix_wav.unlink()

    STAGED_WAV.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, STAGED_WAV)

    ts_lines = [
        'import type { Caption } from "../types/timeline";',
        "",
        "export interface Ep13Shot { shot_id: number; name: string; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }",
        "",
        f"export const EP13_FPS = {FPS};",
        f"export const EP13_TOTAL_FRAMES = {exact_frames};",
        f"export const EP13_DURATION_SEC = {round(total_sec, 4)};",
        f"export const EP13_CUTOPEN_LOCAL_FRAME = {cut_open_local_f1};",
        f"export const EP13_SCALE_LOCAL_FRAME = {scale_local_f3};",
        f"export const EP13_BLAST_LOCAL_FRAME = {blast_local_f4};",
        f"export const EP13_BLEW_LOCAL_FRAME = {blew_local_f5};",
        f"export const EP13_ERASED_LOCAL_FRAME = {erased_local_f6};",
        "",
        f"export const EP13_SHOTS: Ep13Shot[] = {json.dumps([{k: s[k] for k in ('shot_id', 'name', 'startFrame', 'endFrame', 'durationFrames', 'startSec', 'endSec')} for s in schedule], indent=2)};",
        "",
        f"export const EP13_CAPTIONS: Caption[] = {json.dumps(captions, indent=2)};",
        "",
    ]
    EP13_DATA_TS.parent.mkdir(parents=True, exist_ok=True)
    EP13_DATA_TS.write_text("\n".join(ts_lines), encoding="utf-8")

    print(
        f"[ep13_audio v2] OK | {total_sec:.3f}s ({exact_frames}f @ {FPS}fps) | "
        f"Whisper={dev} ({len(words)} words) | FirstWord={words[0]['start']:.3f}s | I={lufs:.2f} LUFS | TP={tp:.2f} dBFS"
    )
    print(
        f"  Cues: cutOpen={cut_open_sec:.3f}s (s1_f={cut_open_local_f1}) | scale={scale_sec:.3f}s (s3_f={scale_local_f3}) | "
        f"blast={blast_sec:.3f}s (s4_f={blast_local_f4}) | blew={blew_sec:.3f}s (s5_f={blew_local_f5}) | erased={erased_sec:.3f}s (s6_f={erased_local_f6})"
    )
    for s in schedule:
        print(f"  Shot {s['shot_id']} ({s['name']}): {s['startSec']:.2f}s -> {s['endSec']:.2f}s ({s['durationFrames']}f)")


if __name__ == "__main__":
    main()
