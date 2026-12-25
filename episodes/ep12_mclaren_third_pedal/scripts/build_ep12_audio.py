"""
Master Episode 12 audio & frame-exact Whisper word timings for @JustDedaClips ("McLaren's $60 Secret Third Pedal").
- Generates VO via uvx edge-tts (en-US-AndrewMultilingualNeural, +10% rate)
- Pure numpy + wave + ffmpeg (no scipy)
- Strips leading silence so Word 1 starts at 0.000s, caps internal pauses <= 95ms
- Masters VO + motorsport V10/brake-sizzle/DSLR-shutter/gavel stereo foley + upbeat heist/racing pulse bed
  (drops cleanly ~0.40s before Shot 6's zinger punchline) to -14.0 LUFS (-1.0 dBTP)
- Stages WAV to video_montage/public/dedaclips/ep12/ and writes src/data/ep12Data.ts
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

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep12_mclaren_third_pedal")
SCRIPT_JSON = EP_DIR / "script_ep12.json"
AUDIO_DIR = EP_DIR / "audio"
VO_TXT = AUDIO_DIR / "vo_script.txt"
VO_RAW = AUDIO_DIR / "vo_raw.mp3"
SFX_CACHE = VIDEO_MONTAGE_ROOT / "workspace" / "audio" / "sfx_cache"
STAGED_WAV = VIDEO_MONTAGE_ROOT / "public" / "dedaclips" / "ep12" / "ep12_master_audio.wav"
EP12_DATA_TS = VIDEO_MONTAGE_ROOT / "src" / "data" / "ep12Data.ts"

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
    tail_pad = np.zeros(int(round(0.12 * sr)), dtype=np.float64)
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


def synth_f1_v10_pass(rng: np.random.Generator, dur_s: float = 0.85, db: float = -14.5) -> np.ndarray:
    """Doppler-swept harmonic V10 F1 flyby + aero wash."""
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    # Smooth pitch rise toward apex (~0.42*dur_s) then Doppler drop
    norm_t = t / dur_s
    freq = np.where(
        norm_t <= 0.42,
        520.0 + 400.0 * (norm_t / 0.42) ** 1.25,
        920.0 - 490.0 * (np.maximum(0.0, norm_t - 0.42) / 0.58) ** 0.9,
    )
    phase = 2.0 * math.pi * np.cumsum(freq) / SR
    whine = 0.62 * np.sin(phase) + 0.34 * np.sin(2.0 * phase) + 0.18 * np.sin(3.0 * phase)
    aero = fft_filter(rng.standard_normal(n), 450.0, 4800.0) * 0.42
    env = (np.sin(math.pi * norm_t) ** 1.2)
    return peak_normalize((0.68 * whine + aero) * env, db)


def synth_brake_sizzle(rng: np.random.Generator, dur_s: float = 0.55, db: float = -15.5) -> np.ndarray:
    """High-band metallic rotor heat shimmer + hydraulic hiss."""
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    hiss = fft_filter(rng.standard_normal(n), 2200.0, 6500.0)
    shimmer = 0.25 * np.sin(2.0 * math.pi * 3450.0 * t) * (0.6 + 0.4 * np.sin(2.0 * math.pi * 17.0 * t))
    env = np.minimum(1.0, t / 0.05) * np.exp(-np.maximum(0.0, t - 0.18) * 5.5)
    return peak_normalize((0.82 * hiss + shimmer) * env, db)


def synth_dslr_shutter(rng: np.random.Generator, db: float = -9.5) -> np.ndarray:
    """Crisp dual-curtain mechanical DSLR mirror slap + shutter click-clack (62ms apart)."""
    dur_s = 0.22
    n = int(SR * dur_s)
    out = np.zeros(n, dtype=np.float64)
    for k, offset_s in enumerate((0.0, 0.062)):
        off = int(offset_s * SR)
        ln = min(int(0.048 * SR), n - off)
        lt = np.linspace(0.0, ln / SR, ln, endpoint=False)
        snap = fft_filter(rng.standard_normal(ln), 1800.0, 5500.0)
        body = np.sin(2.0 * math.pi * (2450.0 if k == 0 else 2850.0) * lt)
        click = (0.72 * snap + 0.45 * body) * np.exp(-lt * (72.0 if k == 0 else 85.0))
        out[off : off + ln] += click * (1.0 if k == 0 else 0.88)
    return peak_normalize(out, db)


def synth_pedal_click(rng: np.random.Generator, db: float = -10.5) -> np.ndarray:
    """Crisp mechanical footwell pedal clack + linkage ping."""
    dur_s = 0.24
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    thud = np.sin(2.0 * math.pi * (165.0 * np.exp(-t * 16.0)) * t) * np.exp(-t * 22.0)
    clack = fft_filter(rng.standard_normal(n), 1400.0, 6200.0) * np.exp(-t * 68.0)
    ring = np.sin(2.0 * math.pi * 1920.0 * t) * np.exp(-t * 28.0)
    return peak_normalize(0.65 * thud + 0.55 * clack + 0.30 * ring, db)


def synth_stamp_thud(rng: np.random.Generator, db: float = -9.0) -> np.ndarray:
    dur_s = 0.42
    n = int(SR * dur_s)
    t = np.linspace(0.0, dur_s, n, endpoint=False)
    body = np.sin(2.0 * math.pi * (105.0 * np.exp(-t * 12.0)) * t) * np.exp(-t * 11.0)
    metallic = (np.sin(2.0 * math.pi * 620.0 * t) + 0.45 * np.sin(2.0 * math.pi * 1160.0 * t)) * np.exp(-t * 25.0)
    transient = fft_filter(rng.standard_normal(n), 180.0, 2200.0) * np.exp(-t * 40.0)
    return peak_normalize(0.8 * body + 0.35 * metallic + 0.4 * transient, db)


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
        for delta in range(-9, 10):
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
    """Deterministic cleanup for motorsport, $60, McLaren, Darren Heath & hyphenated F1 tokens."""
    cleaned: list[dict] = []
    i = 0
    while i < len(words):
        w = words[i].copy()
        lw = w["word"].lower().strip(".,!?;:-")
        nxt = words[i + 1]["word"] if i + 1 < len(words) else ""
        nxt_lw = nxt.lower().strip(".,!?;:-")

        if lw in ("$60", "60", "sixty") and nxt_lw in ("dollar", "dollars"):
            punct = _trailing_punct(nxt)
            w["word"] = f"$60{punct}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw in ("60dollar", "sixtydollar", "$60dollar"):
            w["word"] = f"$60{_trailing_punct(w['word'])}"
        elif lw == "mc" and nxt_lw.startswith("lar"):
            punct = _trailing_punct(nxt)
            w["word"] = f"McLaren{punct}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw in ("mclaren", "maclaren", "mclaren's"):
            punct = _trailing_punct(w["word"])
            w["word"] = ("McLaren's" if "'s" in lw else "McLaren") + punct
        elif lw in ("daren", "darren", "darin"):
            w["word"] = f"Darren{_trailing_punct(w['word'])}"
        elif lw in ("heath", "heeth"):
            w["word"] = f"Heath{_trailing_punct(w['word'])}"
        elif lw in ("ferrari", "ferari"):
            w["word"] = f"Ferrari{_trailing_punct(w['word'])}"
        elif lw == "hit" and nxt_lw == "a":
            w["word"] = "hid"
        elif lw == "non" and nxt_lw == "stop":
            w["word"] = f"nonstop{_trailing_punct(nxt)}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "a" and nxt_lw == "legal":
            w["word"] = f"illegal{_trailing_punct(nxt)}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "red" and nxt_lw == "hot":
            w["word"] = f"red-hot{_trailing_punct(nxt)}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw in ("4", "four") and nxt_lw == "wheel":
            w["word"] = f"four-wheel{_trailing_punct(nxt)}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "mid" and nxt_lw == "corner":
            w["word"] = f"mid-corner{_trailing_punct(nxt)}"
            w["end"] = words[i + 1]["end"]
            cleaned.append(w)
            i += 2
            continue
        elif lw == "dollar" and cleaned and cleaned[-1]["word"] in ("60", "$60", "sixty"):
            cleaned[-1]["word"] = f"$60{_trailing_punct(w['word'])}"
            cleaned[-1]["end"] = w["end"]
            i += 1
            continue

        cleaned.append(w)
        i += 1

    # Enforce strictly monotonic non-decreasing timestamps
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

    # Align shots on raw Whisper tokens before display collapse so script word counts match closely
    schedule = align_shots_to_words(script["shots"], raw_words, total_sec)
    words = clean_whisper_tokens(raw_words)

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

    # Compute exact frame-locked cue timestamps for Shot 4 ("photographed") & Shot 5 ("banned") BEFORE writing metadata
    photo_sec = s4["endSec"] - 1.20
    for w in words:
        if s4["startSec"] <= w["start"] <= s4["endSec"] and w["word"].lower().strip(".,!?;:") == "photographed":
            photo_sec = w["start"]
            break
    photo_global_frame = max(s4["startFrame"], min(s4["endFrame"] - 1, int(round(photo_sec * FPS))))
    photo_local_f4 = (photo_global_frame - s4["startFrame"]) + 1

    banned_sec = s5["endSec"] - 1.20
    for w in words:
        if s5["startSec"] <= w["start"] <= s5["endSec"] and w["word"].lower().strip(".,!?;:") == "banned":
            banned_sec = w["start"]
            break
    banned_global_frame = max(s5["startFrame"], min(s5["endFrame"] - 1, int(round(banned_sec * FPS))))
    banned_local_f5 = (banned_global_frame - s5["startFrame"]) + 1

    tapping_sec = s3["startSec"] + 0.52 * (s3["endSec"] - s3["startSec"])
    for w in words:
        if s3["startSec"] <= w["start"] <= s3["endSec"] and w["word"].lower().strip(".,!?;:") == "tapping":
            tapping_sec = w["start"]
            break

    schedule_doc = {
        "fps": FPS,
        "totalFrames": exact_frames,
        "durationSec": round(total_sec, 4),
        "whisperDevice": dev,
        "wordCount": len(words),
        "firstWordStartSec": words[0]["start"],
        "photoSec": round(photo_sec, 4),
        "photoGlobalFrame": photo_global_frame,
        "photoShot4LocalFrame": photo_local_f4,
        "bannedSec": round(banned_sec, 4),
        "bannedGlobalFrame": banned_global_frame,
        "bannedShot5LocalFrame": banned_local_f5,
        "shots": schedule,
    }
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps(schedule_doc, indent=2), encoding="utf-8")

    # 4. Build Stereo Motorsport Heist Pulse Bed + Synced Foley
    rng = np.random.default_rng(1998)
    sfx_bank = ensure_sfx_cache()
    n_samples = target_samples
    vo_bus = np.column_stack([vo_hp, vo_hp])
    music_bus = np.zeros((n_samples, 2), dtype=np.float64)
    foley_bus = np.zeros((n_samples, 2), dtype=np.float64)

    # Drop music cleanly ~0.40s before Shot 6's zinger punchline ("still" / "crushed")
    zinger_cut_sec = schedule[5]["startSec"] + 1.5
    for w in words:
        if w["start"] >= schedule[5]["startSec"] and any(k in w["word"].lower() for k in ("still", "crushed")):
            zinger_cut_sec = max(schedule[5]["startSec"] + 0.65, w["start"] - 0.40)
            break

    # Energetic motorsport heist pulse (Em -> C -> G -> B7)
    roots = [82.41, 65.41, 98.00, 123.47]
    arp = [
        [164.81, 196.00, 246.94, 329.63],
        [130.81, 164.81, 196.00, 261.63],
        [196.00, 246.94, 293.66, 392.00],
        [246.94, 311.13, 369.99, 493.88],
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

    # Synced Foley Cues per Shot
    # Shot 1: F1 V10 flyby (~1.25s) + Beat 2 boot press pedal click (~2.75s) + Beat 3 glowing brake sizzle
    add_mono(foley_bus, int(1.25 * SR), synth_f1_v10_pass(rng, 0.85, -14.5), pan=0.10)
    add_mono(foley_bus, int(2.75 * SR), synth_pedal_click(rng, db=-10.5), pan=-0.12)
    add_mono(foley_bus, int((s1["endSec"] - 1.05) * SR), synth_brake_sizzle(rng, 0.55, -15.5), pan=0.16)
    # Shot 2: V10 corner entry flyby + tire/aero scrub whoosh
    add_mono(foley_bus, int((s2["startSec"] + 0.08) * SR), synth_f1_v10_pass(rng, 0.78, -15.5), pan=-0.14)
    add_mono(foley_bus, int((s2["endSec"] - 1.05) * SR), synth_air_whoosh(rng, 260.0, 1900.0, 0.35, -16.0), pan=-0.18)
    # Shot 3: mechanical switch + boot press (~13.80s) + secondary tap on "tapping" + glowing brake sizzle
    if "switch" in sfx_bank:
        add_stereo(foley_bus, int((s3["startSec"] + 0.06) * SR), extract_transient(sfx_bank["switch"], 65, 2.0), gain_db=-11.0)
    add_mono(foley_bus, int(13.80 * SR), synth_pedal_click(rng, db=-10.0), pan=-0.10)
    add_mono(foley_bus, int(tapping_sec * SR), synth_pedal_click(rng, db=-12.5), pan=0.05)
    add_mono(foley_bus, int((s3["endSec"] - 1.25) * SR), synth_brake_sizzle(rng, 0.60, -14.5), pan=0.18)
    # Shot 4: brake glow shimmer + DSLR shutter flash synced EXACTLY on "photographed" (~24.30s)
    add_mono(foley_bus, int((s4["startSec"] + 0.35 * (s4["endSec"] - s4["startSec"])) * SR), synth_brake_sizzle(rng, 0.50, -15.5), pan=-0.15)
    add_mono(foley_bus, int(photo_sec * SR), synth_dslr_shutter(rng, db=-9.0), pan=0.05)
    # Shot 5: protest whoosh + heavy FIA ban gavel slam synced EXACTLY on "banned" (~31.22s)
    add_mono(foley_bus, int((s5["startSec"] + 0.08) * SR), synth_air_whoosh(rng, 220.0, 1750.0, 0.30, -16.0), pan=0.0)
    add_mono(foley_bus, int(banned_sec * SR), synth_stamp_thud(rng, db=-9.2), pan=0.0)
    # Shot 6: drop-out silence before punchline + final victory sparkle ding
    add_mono(foley_bus, int((s6["startSec"] + 0.05) * SR), synth_air_whoosh(rng, 220.0, 1650.0, 0.28, -16.5), pan=0.0)
    add_mono(foley_bus, int((total_sec - 0.22) * SR), synth_sparkle_ding(db=-12.5), pan=0.18)

    raw_mix = vo_bus + music_bus + foley_bus
    raw_mix_wav = AUDIO_DIR / "_raw_mix.wav"
    master_wav = AUDIO_DIR / "ep12_master_audio.wav"
    save_wav_16bit(raw_mix_wav, raw_mix, SR)
    lufs, tp = master_two_pass_lufs(raw_mix_wav, master_wav, target_i=-14.0, target_tp=-1.0)
    if raw_mix_wav.exists():
        raw_mix_wav.unlink()

    STAGED_WAV.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, STAGED_WAV)

    ts_lines = [
        'import type { Caption } from "../types/timeline";',
        "",
        "export interface Ep12Shot { shot_id: number; name: string; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }",
        "",
        f"export const EP12_FPS = {FPS};",
        f"export const EP12_TOTAL_FRAMES = {exact_frames};",
        f"export const EP12_DURATION_SEC = {round(total_sec, 4)};",
        f"export const EP12_PHOTO_LOCAL_FRAME = {photo_local_f4};",
        f"export const EP12_BANNED_LOCAL_FRAME = {banned_local_f5};",
        "",
        f"export const EP12_SHOTS: Ep12Shot[] = {json.dumps([{k: s[k] for k in ('shot_id', 'name', 'startFrame', 'endFrame', 'durationFrames', 'startSec', 'endSec')} for s in schedule], indent=2)};",
        "",
        f"export const EP12_CAPTIONS: Caption[] = {json.dumps(captions, indent=2)};",
        "",
    ]
    EP12_DATA_TS.parent.mkdir(parents=True, exist_ok=True)
    EP12_DATA_TS.write_text("\n".join(ts_lines), encoding="utf-8")

    print(f"[ep12_audio] OK | {total_sec:.3f}s ({exact_frames}f @ {FPS}fps) | Whisper={dev} ({len(words)} words) | I={lufs:.2f} LUFS | TP={tp:.2f} dBFS | photo={photo_sec:.3f}s (s4_f={photo_local_f4}) | banned={banned_sec:.3f}s (s5_f={banned_local_f5}) | tap={tapping_sec:.3f}s")
    for s in schedule:
        print(f"  Shot {s['shot_id']} ({s['name']}): {s['startSec']:.2f}s -> {s['endSec']:.2f}s ({s['durationFrames']}f)")


if __name__ == "__main__":
    main()
