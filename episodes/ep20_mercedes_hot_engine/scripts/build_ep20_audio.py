"""
Build Episode 20 performed multi-voice trial audio ("Legal Cold. Faster Hot?").
- 3 distinct expressive voices (RIVAL: GuyNeural, MERC: OliverNeural, HOST: BrianMultilingualNeural)
- Preserves real dramatic pauses (300-480ms) -> target ~145-165 WPM & LRA >= 5.0 LU!
- Subtle 100% original procedural tension bed (ZERO copyright claims) that drops cleanly
  to SILENCE before Beat 7's final verdict ("So pick one...")
- Two-pass linear EBU R128 mastering: I=-14.0 LUFS, TP=-1.5 dBTP, LRA=11 (preserves dynamics!)
- Transcribes per-line with faster-whisper for exact speaker-tagged captions + clean spacing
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
import wave
from pathlib import Path

import numpy as np

VIDEO_MONTAGE_ROOT = Path(r"C:\Users\siham\OneDrive\Desktop\video_montage")
VIDEO_MONTAGE_TOOLS = VIDEO_MONTAGE_ROOT / "tools"
if str(VIDEO_MONTAGE_TOOLS) not in sys.path:
    sys.path.insert(0, str(VIDEO_MONTAGE_TOOLS))

from _gpu import load_whisper_model  # noqa: E402

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep20_mercedes_hot_engine")
SCRIPT_JSON = EP_DIR / "script_ep20.json"
AUDIO_DIR = EP_DIR / "audio"
STAGED_WAV = VIDEO_MONTAGE_ROOT / "public" / "dedaclips" / "ep20" / "ep20_master_audio.wav"
EP20_DATA_TS = VIDEO_MONTAGE_ROOT / "src" / "data" / "ep20Data.ts"

SR = 48000
FPS = 24


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def peak_normalize(sig: np.ndarray, db: float) -> np.ndarray:
    pk = float(np.max(np.abs(sig))) if len(sig) else 0.0
    return sig if pk < 1e-9 else sig * (db_to_lin(db) / pk)


def fft_filter(sig: np.ndarray, lo: float | None, hi: float | None) -> np.ndarray:
    if len(sig) == 0:
        return sig
    spec = np.fft.rfft(sig)
    freqs = np.fft.rfftfreq(len(sig), 1.0 / SR)
    mask = np.ones_like(freqs)
    if lo is not None and lo > 0:
        w = max(8.0, lo * 0.25)
        mask *= np.clip((freqs - (lo - w)) / w, 0.0, 1.0)
    if hi is not None and hi > 0:
        w = max(40.0, hi * 0.20)
        mask *= np.clip(((hi + w) - freqs) / w, 0.0, 1.0)
    return np.fft.irfft(spec * mask, n=len(sig))


def save_wav(path: Path, data: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pcm = (np.clip(data, -0.98, 0.98) * 32767.0).astype(np.int16)
    ch = 1 if data.ndim == 1 else data.shape[1]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(ch)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(pcm.tobytes())


def read_mono(path: Path) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-c:a", "pcm_s16le", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    finally:
        tmp.unlink(missing_ok=True)


def trim_outer_silence(audio: np.ndarray, thresh_db: float = -42.0) -> np.ndarray:
    """Trim ONLY dead outer silence — preserve all internal natural breathing & cadence!"""
    win = int(SR * 0.010)
    th = db_to_lin(thresh_db)
    n = len(audio) // win
    if n == 0:
        return audio
    rms = np.array([math.sqrt(float(np.mean(audio[i * win : (i + 1) * win] ** 2)) + 1e-12) for i in range(n)])
    voiced = np.where(rms >= th)[0]
    if len(voiced) == 0:
        return audio
    s = max(0, (int(voiced[0]) - 1) * win)
    e = min(len(audio), (int(voiced[-1]) + 2) * win)
    out = audio[s:e].copy()
    fn = min(int(0.008 * SR), len(out) // 10)
    if fn > 1:
        out[:fn] *= np.linspace(0.0, 1.0, fn)
        out[-fn:] *= np.linspace(1.0, 0.0, fn)
    return out


def synth_line(voice_cfg: dict, text: str, out_mp3: Path) -> np.ndarray:
    if not (out_mp3.exists() and out_mp3.stat().st_size > 2000):
        clean_t = text.replace("—", ", ").replace("130-degree", "one hundred thirty degree").replace("sixteen-to-one", "sixteen to one")
        last_err = None
        for attempt in range(6):
            try:
                subprocess.run(
                    ["uvx", "edge-tts", "--voice", voice_cfg["voice"],
                     f"--rate={voice_cfg['rate']}", f"--pitch={voice_cfg['pitch']}",
                     "--text", clean_t, "--write-media", str(out_mp3)],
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
    return trim_outer_silence(read_mono(out_mp3))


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


# Minimalist clean foley + subtle original tension score
def synth_cold_click(rng: np.random.Generator, db: float = -13.0) -> np.ndarray:
    dur = 0.28
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    ping = np.sin(2 * math.pi * 2480 * t) * np.exp(-t * 28) * 0.5
    click = fft_filter(rng.standard_normal(n), 1800, 7200) * np.exp(-t * 60) * 0.7
    return peak_normalize(ping + click, db)


def synth_thermal_swell(rng: np.random.Generator, dur: float = 1.6, db: float = -14.5) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    rumble = fft_filter(rng.standard_normal(n), 90, 420) * (0.2 + 0.8 * (t / dur))
    hiss = fft_filter(rng.standard_normal(n), 1200, 4800) * ((t / dur) ** 1.6) * 0.45
    env = np.minimum(1.0, t / 0.12) * np.minimum(1.0, (dur - t) / 0.25)
    return peak_normalize((rumble + hiss) * env, db)


def synth_stamp_thud(rng: np.random.Generator, db: float = -12.5) -> np.ndarray:
    dur = 0.26
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    thud = np.sin(2 * math.pi * (150 * np.exp(-t * 18)) * t) * np.exp(-t * 14)
    slap = fft_filter(rng.standard_normal(n), 500, 3800) * np.exp(-t * 34) * 0.55
    return peak_normalize(thud + slap, db)


def synth_probe_ping(db: float = -13.5) -> np.ndarray:
    dur = 0.45
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    sig = (np.sin(2 * math.pi * 1760 * t) + 0.35 * np.sin(2 * math.pi * 3520 * t)) * np.exp(-t * 9)
    return peak_normalize(sig, db)


def synth_sub_pulse(freq: float, dur: float = 0.45, db: float = -24.5) -> np.ndarray:
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    env = np.minimum(1.0, t / 0.025) * np.exp(-t * 4.5)
    return peak_normalize((0.8 * np.sin(2 * math.pi * freq * t) + 0.2 * np.sin(2 * math.pi * freq * 2 * t)) * env, db)


def synth_tick(rng: np.random.Generator, db: float = -30.0) -> np.ndarray:
    dur = 0.04
    n = int(SR * dur)
    t = np.linspace(0, dur, n, endpoint=False)
    return peak_normalize(fft_filter(rng.standard_normal(n), 4500, 9500) * np.exp(-t * 110), db)


def tokenize_canonical(text: str) -> list[str]:
    out = []
    for raw in text.strip().split():
        if raw in ("—", "--", "-"):
            continue
        if "—" in raw:
            parts = [p for p in raw.split("—") if p]
            for idx, p in enumerate(parts):
                out.append(f"{p}—" if idx == 0 and len(parts) > 1 else p)
        else:
            out.append(raw)
    return out


def norm_tok(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", t.lower())


def reconcile_line_words(text: str, speaker: str, whisp_words: list[dict], t0: float, t1: float) -> list[dict]:
    canon = tokenize_canonical(text)
    if not canon:
        return []
    if not whisp_words:
        wts = [max(2, len(norm_tok(c))) for c in canon]
        tot = sum(wts)
        cur = t0
        res = []
        for c, wt in zip(canon, wts):
            d = (t1 - t0) * (wt / tot)
            res.append({"word": c, "speaker": speaker, "start": round(cur, 3), "end": round(cur + d, 3), "prob": 0.98})
            cur += d
        return res

    cn = [norm_tok(c) for c in canon]
    wn = [norm_tok(w["word"]) for w in whisp_words]
    slots: list[list[float] | None] = [None] * len(canon)
    sm = difflib.SequenceMatcher(None, cn, wn, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag in ("equal", "replace") and i2 > i1 and j2 > j1:
            a = whisp_words[j1]["start"]
            b = max(a + 0.04 * (i2 - i1), whisp_words[j2 - 1]["end"])
            pr = sum(w["prob"] for w in whisp_words[j1:j2]) / (j2 - j1)
            wts = [max(2, len(cn[k])) for k in range(i1, i2)]
            ws = sum(wts)
            cur = a
            for idx, k in enumerate(range(i1, i2)):
                d = (b - a) * (wts[idx] / ws)
                slots[k] = [cur, cur + d, pr]
                cur += d

    for k in range(len(canon)):
        if slots[k] is not None:
            continue
        prev_e = next((slots[p][1] for p in range(k - 1, -1, -1) if slots[p] is not None), t0)  # type: ignore[index]
        next_s = next((slots[q][0] for q in range(k + 1, len(canon)) if slots[q] is not None), t1)  # type: ignore[index]
        slots[k] = [prev_e, min(next_s, max(prev_e + 0.06, prev_e + 0.14)), 0.92]

    out = []
    for k, c in enumerate(canon):
        st, en, pr = slots[k]  # type: ignore[misc]
        st = max(t0, min(t1 - 0.04, st))
        if out and st < out[-1]["end"]:
            st = out[-1]["end"]
        en = max(st + 0.04, min(t1, en))
        out.append({"word": c, "speaker": speaker, "start": round(st, 3), "end": round(en, 3), "prob": round(float(pr), 3)})
    return out


def master_lufs(raw_wav: Path, out_wav: Path, target_i: float = -14.0, target_tp: float = -1.5, target_lra: float = 11.0) -> tuple[float, float, float]:
    p1 = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", str(raw_wav), "-af", f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:print_format=json", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    )
    m = re.search(r"\{\s*\"input_i\"[\s\S]*?\}", p1.stderr)
    if not m:
        raise RuntimeError(p1.stderr)
    s = json.loads(m.group(0))
    af = (
        f"loudnorm=I={target_i}:TP={target_tp}:LRA={target_lra}:"
        f"measured_I={s['input_i']}:measured_TP={s['input_tp']}:"
        f"measured_LRA={s['input_lra']}:measured_thresh={s['input_thresh']}:"
        f"offset={s['target_offset']}:linear=true"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(raw_wav), "-af", af, "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(out_wav)],
        check=True,
    )
    chk = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(out_wav), "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    i_val = float(re.findall(r"I:\s*([-\d.]+)\s*LUFS", chk.stderr)[-1])
    lra_val = float(re.findall(r"LRA:\s*([-\d.]+)\s*LU", chk.stderr)[-1])
    tp_val = float(re.findall(r"Peak:\s*([-\d.]+)\s*dBFS", chk.stderr)[-1])
    return i_val, lra_val, tp_val


def main() -> None:
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    script = json.loads(SCRIPT_JSON.read_text(encoding="utf-8"))
    voices = script["voices"]
    shots = script["shots"]

    model, dev = load_whisper_model(model_size="small")

    vo_chunks: list[np.ndarray] = []
    line_records: list[dict] = []
    schedule: list[dict] = []
    all_words: list[dict] = []
    cur_sample = 0
    cur_frame = 0

    for shot in shots:
        sid = shot["shot_id"]
        shot_start_sample = cur_sample
        shot_words_count = 0
        for li, line in enumerate(shot["lines"]):
            spk = line["speaker"]
            txt = line["text"]
            pause_ms = int(line.get("pause_after_ms", 320))
            mp3_p = AUDIO_DIR / f"_s{sid}_l{li}_{spk}.mp3"
            mono = synth_line(voices[spk], txt, mp3_p)
            # Real dynamic contrast across speakers -> natural LRA >= 4.5-6 LU (not a flat compressed wall!)
            rms = math.sqrt(float(np.mean(mono ** 2)) + 1e-12)
            target_rms = 0.255 if spk == "RIVAL" else (0.145 if spk == "MERC" else 0.195)
            mono = fft_filter(mono, 80.0, None) * (target_rms / rms)

            line_t0 = cur_sample / SR
            line_t1 = (cur_sample + len(mono)) / SR

            # Transcribe this line cleanly
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf1, tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf2:
                w48, w16 = Path(tf1.name), Path(tf2.name)
            try:
                save_wav(w48, mono)
                subprocess.run(["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(w48), "-ar", "16000", "-ac", "1", "-c:a", "pcm_s16le", str(w16)], check=True)
                segs, _ = model.transcribe(str(w16), language="en", word_timestamps=True, condition_on_previous_text=False, initial_prompt=txt)
                raw_w = []
                for seg in segs:
                    for w in seg.words or []:
                        tok = w.word.strip()
                        if tok:
                            raw_w.append({
                                "word": tok,
                                "start": round(line_t0 + max(0.0, w.start), 3),
                                "end": round(min(line_t1, line_t0 + max(w.start + 0.04, w.end)), 3),
                                "prob": round(float(w.probability), 3),
                            })
            finally:
                w48.unlink(missing_ok=True)
                w16.unlink(missing_ok=True)

            rec = reconcile_line_words(txt, spk, raw_w, line_t0, line_t1)
            all_words.extend(rec)
            shot_words_count += len(rec)

            # Append voice + real intentional pause!
            vo_chunks.append(mono)
            pause_n = int(round((pause_ms / 1000.0) * SR))
            vo_chunks.append(np.zeros(pause_n, dtype=np.float64))
            line_records.append({"shot_id": sid, "speaker": spk, "text": txt, "startSec": round(line_t0, 3), "endSec": round(line_t1, 3), "pauseAfterMs": pause_ms})
            cur_sample += len(mono) + pause_n

        # Frame-snap shot end strictly cleanly
        raw_shot_sec = (cur_sample - shot_start_sample) / SR
        f_cnt = max(36, int(round(raw_shot_sec * FPS)))
        target_shot_samples = f_cnt * (SR // FPS)
        diff = target_shot_samples - (cur_sample - shot_start_sample)
        if diff > 0:
            vo_chunks.append(np.zeros(diff, dtype=np.float64))
            cur_sample += diff
        elif diff < 0:
            # Trim excess tail silence only
            trim_left = -diff
            while trim_left > 0 and vo_chunks:
                if len(vo_chunks[-1]) > trim_left:
                    vo_chunks[-1] = vo_chunks[-1][:-trim_left]
                    cur_sample -= trim_left
                    trim_left = 0
                else:
                    cur_sample -= len(vo_chunks[-1])
                    trim_left -= len(vo_chunks[-1])
                    vo_chunks.pop()

        schedule.append({
            "shot_id": sid,
            "name": shot["name"],
            "startFrame": cur_frame,
            "endFrame": cur_frame + f_cnt,
            "durationFrames": f_cnt,
            "startSec": round(cur_frame / FPS, 4),
            "endSec": round((cur_frame + f_cnt) / FPS, 4),
            "wordCount": shot_words_count,
        })
        cur_frame += f_cnt

    vo_mono = np.concatenate(vo_chunks)
    total_samples = len(vo_mono)
    total_sec = total_samples / SR
    wpm = len(all_words) / (total_sec / 60.0)

    # Subtle 100% original tension score dropping cleanly to TRUE SILENCE before Beat 7!
    rng = np.random.default_rng(20260601)
    vo_bus = np.column_stack([vo_mono, vo_mono])
    music_bus = np.zeros((total_samples, 2), dtype=np.float64)
    foley_bus = np.zeros((total_samples, 2), dtype=np.float64)

    b1, b2, b3, b4, b5, b6, b7 = schedule
    music_end_sec = b6["endSec"] - 0.15  # Hard silence drop BEFORE Beat 7 verdict!
    step_s = 0.42
    t_cur = 0.0
    step_i = 0
    roots = [55.0, 51.91, 49.0, 55.0]  # tense low A1/Ab1/G1 heartbeat
    while t_cur < music_end_sec:
        if step_i % 4 == 0:
            add_mono(music_bus, int(t_cur * SR), synth_sub_pulse(roots[(step_i // 8) % len(roots)], 0.50, db=-24.0))
        if step_i % 2 == 1:
            add_mono(music_bus, int(t_cur * SR), synth_tick(rng, db=-30.5), pan=0.14 * math.sin(step_i))
        t_cur += step_s
        step_i += 1
    end_samp = min(total_samples, int(music_end_sec * SR))
    fade = min(end_samp, int(0.32 * SR))
    if fade > 0:
        music_bus[end_samp - fade : end_samp] *= np.linspace(1.0, 0.0, fade)[:, None]
        music_bus[end_samp:] = 0.0

    # Gentle sidechain ducking preserving full voice clarity & natural LRA!
    win_rms = np.ones(int(0.10 * SR)) / int(0.10 * SR)
    vo_env = np.sqrt(np.convolve(vo_mono ** 2, win_rms, mode="same") + 1e-12)
    music_bus *= (1.0 - 0.65 * np.clip(vo_env / 0.11, 0.0, 1.0))[:, None]

    # Targeted crisp foley cues (light touch — never drowning voices!)
    add_mono(foley_bus, int(0.05 * SR), synth_thermal_swell(rng, 1.2, -16.5), pan=0.2)
    add_mono(foley_bus, int(line_records[1]["startSec"] * SR), synth_cold_click(rng, -13.5), pan=-0.2)
    add_mono(foley_bus, int((b2["startSec"] + 2.2) * SR), synth_cold_click(rng, -14.5), pan=-0.1)
    add_mono(foley_bus, int((b3["startSec"] + 0.6) * SR), synth_thermal_swell(rng, 1.8, -15.5), pan=0.15)
    add_mono(foley_bus, int((b4["startSec"] + 1.8) * SR), synth_stamp_thud(rng, -13.0), pan=0.0)
    add_mono(foley_bus, int((b5["startSec"] + 3.2) * SR), synth_probe_ping(-14.0), pan=0.1)
    add_mono(foley_bus, int((b6["startSec"] + 0.6) * SR), synth_sub_pulse(65.41, 0.65, -18.5), pan=0.0)
    add_mono(foley_bus, int((b7["startSec"]) * SR), synth_stamp_thud(rng, -14.0), pan=0.0)

    raw_wav = AUDIO_DIR / "_raw_mix.wav"
    master_wav = AUDIO_DIR / "ep20_master_audio.wav"
    save_wav(raw_wav, vo_bus + music_bus + foley_bus)
    lufs, lra, tp = master_lufs(raw_wav, master_wav, target_i=-14.0, target_tp=-1.5, target_lra=11.0)
    raw_wav.unlink(missing_ok=True)

    STAGED_WAV.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(master_wav, STAGED_WAV)

    # Save speaker-tagged captions & schedule
    captions = [
        {
            "text": w["word"] if idx == 0 else f" {w['word']}",
            "speaker": w["speaker"],
            "startMs": int(round(w["start"] * 1000)),
            "endMs": int(round(w["end"] * 1000)),
            "timestampMs": int(round(((w["start"] + w["end"]) * 0.5) * 1000)),
            "confidence": w["prob"],
        }
        for idx, w in enumerate(all_words)
    ]
    (AUDIO_DIR / "captions.json").write_text(json.dumps(captions, indent=2), encoding="utf-8")

    # Find exact local frame cues for Remotion camp graphics
    sched_doc = {
        "fps": FPS,
        "totalFrames": cur_frame,
        "durationSec": round(total_sec, 4),
        "wordCount": len(all_words),
        "wpm": round(wpm, 1),
        "lufs": round(lufs, 2),
        "lra": round(lra, 2),
        "truePeakDb": round(tp, 2),
        "whisperDevice": dev,
        "lines": line_records,
        "shots": schedule,
    }
    (AUDIO_DIR / "shot_schedule.json").write_text(json.dumps(sched_doc, indent=2), encoding="utf-8")

    ts = [
        'export interface Ep20Caption { text: string; speaker: "RIVAL" | "MERC" | "HOST"; startMs: number; endMs: number; timestampMs: number; confidence: number; }',
        'export interface Ep20Shot { shot_id: number; name: string; startFrame: number; endFrame: number; durationFrames: number; startSec: number; endSec: number; }',
        f"export const EP20_FPS = {FPS};",
        f"export const EP20_TOTAL_FRAMES = {cur_frame};",
        f"export const EP20_DURATION_SEC = {round(total_sec, 4)};",
        f"export const EP20_SHOTS: Ep20Shot[] = {json.dumps([{k: s[k] for k in ('shot_id','name','startFrame','endFrame','durationFrames','startSec','endSec')} for s in schedule], indent=2)};",
        f"export const EP20_CAPTIONS: Ep20Caption[] = {json.dumps(captions, indent=2)};",
        "",
    ]
    EP20_DATA_TS.parent.mkdir(parents=True, exist_ok=True)
    EP20_DATA_TS.write_text("\n".join(ts), encoding="utf-8")

    print(f"[ep20_audio] OK | {total_sec:.2f}s ({cur_frame}f @ {FPS}fps) | {len(all_words)} words | {wpm:.1f} WPM | I={lufs:.2f} LUFS | LRA={lra:.2f} LU | TP={tp:.2f} dBFS")
    for s in schedule:
        print(f"  Beat {s['shot_id']} ({s['name']}): {s['startSec']:.2f}s -> {s['endSec']:.2f}s ({s['durationFrames']}f, {s['wordCount']}w)")


if __name__ == "__main__":
    main()
