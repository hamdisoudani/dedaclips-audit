"""
Build Ep 16 v2 Audio Master & Beat-Locked Shot Schedule (True @t4ctix Unified Vibe).
- Continuous @t4ctix acid-house instrumental groove (v2_audio/t4ctix_bed_loop.wav)
  at strong presence (-10 dB solo, gentle -4 dB smooth duck under voices).
- 4 crisp dry narrator bridges (en-US-AndrewMultilingualNeural via uvx edge-tts).
- 4 real 2006 human soundbites (Briatore interfere, Briatore 'lot of help... Lucky guy',
  Alonso 'not a sport', Alonso Brazil '06 champion team radio).
- Light broadcast cleanup on archival speech (highpass=120Hz, lowpass=7500Hz, presence, compress).
- Two-pass EBU R128 mastering to -13.9 LUFS, <= -1.0 dBTP, 48kHz stereo.
- Saves exact frame-locked v2_audio/shot_schedule.json & v2_audio/captions.json.
"""
from __future__ import annotations

import json
import math
import os
import re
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

EP_DIR = Path(r"C:\Users\siham\OneDrive\Desktop\DedaClips\episodes\ep16_renault_mass_damper")
V2_AUDIO = EP_DIR / "v2_audio"
FOOTAGE = EP_DIR / "footage"
V2_FOOTAGE = EP_DIR / "v2_footage"
BED_WAV = V2_AUDIO / "t4ctix_bed_loop.wav"
OUT_WAV = V2_AUDIO / "ep16_v2_master_audio.wav"
SCHEDULE_JSON = V2_AUDIO / "shot_schedule.json"
CAPTIONS_JSON = V2_AUDIO / "captions.json"

SR = 48000
FPS = 24
VOICE = "en-US-AndrewMultilingualNeural"


def db_to_lin(db: float) -> float:
    return 10.0 ** (db / 20.0)


def read_mono_pcm(path: Path, sr: int = SR, ss: float | None = None, to: float | None = None) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"]
        if ss is not None:
            cmd += ["-ss", f"{ss:.3f}"]
        if to is not None:
            cmd += ["-to", f"{to:.3f}"]
        cmd += ["-i", str(path), "-ac", "1", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp)]
        subprocess.run(cmd, check=True)
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        return np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0
    finally:
        if tmp.exists():
            tmp.unlink()


def read_stereo_pcm(path: Path, sr: int = SR) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(path), "-ac", "2", "-ar", str(sr), "-c:a", "pcm_s16le", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as wf:
            raw = wf.readframes(wf.getnframes())
        return (np.frombuffer(raw, dtype=np.int16).astype(np.float64) / 32768.0).reshape(-1, 2)
    finally:
        if tmp.exists():
            tmp.unlink()


def save_wav_16bit(path: Path, data: np.ndarray, sr: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    clipped = np.clip(data, -0.99, 0.99)
    pcm = (clipped * 32767.0).astype(np.int16)
    ch = 1 if data.ndim == 1 else data.shape[1]
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(ch)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())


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
    out = np.fft.irfft(np.fft.rfft(arr, axis=0) * mask[:, None], n=n, axis=0)
    return out[:, 0] if is_1d else out


def fft_presence_boost(sig: np.ndarray, center_hz: float = 2800.0, gain_db: float = 3.0, q_hz: float = 1100.0) -> np.ndarray:
    is_1d = sig.ndim == 1
    arr = sig[:, None] if is_1d else sig
    n = arr.shape[0]
    freqs = np.fft.rfftfreq(n, d=1.0 / SR)
    bell = 1.0 + (db_to_lin(gain_db) - 1.0) * np.exp(-0.5 * ((freqs - center_hz) / q_hz) ** 2)
    out = np.fft.irfft(np.fft.rfft(arr, axis=0) * bell[:, None], n=n, axis=0)
    return out[:, 0] if is_1d else out


def soft_compress_and_norm(mono: np.ndarray, target_rms_db: float = -16.5) -> np.ndarray:
    # Gentle downward compression above -18dB so archival broadcast voices pop over house bass
    env_win = int(0.015 * SR)
    abs_s = np.abs(mono)
    kernel = np.ones(env_win) / env_win
    env = np.convolve(abs_s, kernel, mode="same") + 1e-9
    thresh = db_to_lin(-18.0)
    ratio = 3.0
    gain = np.where(env > thresh, (thresh + (env - thresh) / ratio) / env, 1.0)
    comp = mono * gain
    rms = math.sqrt(float(np.mean(comp ** 2)) + 1e-12)
    comp = comp * (db_to_lin(target_rms_db) / rms)
    return np.tanh(comp * 1.1) / 1.1


def strip_and_cap_pauses(audio: np.ndarray, max_pause_sec: float = 0.085, thresh_db: float = -39.0, tail_pad_sec: float = 0.06) -> np.ndarray:
    win = int(SR * 0.012)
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
    max_silent = max(1, int(max_pause_sec / 0.012))
    chunks: list[np.ndarray] = []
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
    fade_n = min(int(0.008 * SR), len(out) // 8)
    if fade_n > 1:
        out[:fade_n] *= np.linspace(0.15, 1.0, fade_n)
        out[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    return np.concatenate([out, np.zeros(int(round(tail_pad_sec * SR)), dtype=np.float64)])


def synthesize_andrew(text: str, rate: str, pitch: str, out_mp3: Path, tail_pad_sec: float = 0.08) -> np.ndarray:
    if out_mp3.exists() and out_mp3.stat().st_size > 3000:
        mono = read_mono_pcm(out_mp3, SR)
        mono = fft_filter(mono, low_hz=90.0, high_hz=12000.0)
        mono = fft_presence_boost(mono, center_hz=3000.0, gain_db=2.0)
        return soft_compress_and_norm(strip_and_cap_pauses(mono, tail_pad_sec=tail_pad_sec), target_rms_db=-16.0)

    last_err = None
    for attempt in range(8):
        if out_mp3.exists() and out_mp3.stat().st_size <= 3000:
            out_mp3.unlink(missing_ok=True)
        try:
            subprocess.run(
                [
                    "uvx", "edge-tts", "--voice", VOICE,
                    f"--rate={rate}", f"--pitch={pitch}",
                    "--text", text, "--write-media", str(out_mp3),
                ],
                check=True,
            )
            if out_mp3.exists() and out_mp3.stat().st_size > 3000:
                last_err = None
                break
        except subprocess.CalledProcessError as e:
            last_err = e
            time.sleep(2.0 + 1.5 * attempt)
    if last_err is not None:
        raise last_err
    mono = read_mono_pcm(out_mp3, SR)
    mono = fft_filter(mono, low_hz=90.0, high_hz=12000.0)
    mono = fft_presence_boost(mono, center_hz=3000.0, gain_db=2.0)
    return soft_compress_and_norm(strip_and_cap_pauses(mono, tail_pad_sec=tail_pad_sec), target_rms_db=-16.0)


def prep_real_voice(path: Path, ss: float, to: float) -> np.ndarray:
    mono = read_mono_pcm(path, SR, ss=ss, to=to)
    mono = fft_filter(mono, low_hz=125.0, high_hz=7500.0)
    mono = fft_presence_boost(mono, center_hz=2600.0, gain_db=3.2, q_hz=1000.0)
    mono = soft_compress_and_norm(mono, target_rms_db=-16.0)
    fade_n = min(int(0.015 * SR), len(mono) // 10)
    if fade_n > 1:
        mono[:fade_n] *= np.linspace(0.0, 1.0, fade_n)
        mono[-fade_n:] *= np.linspace(1.0, 0.0, fade_n)
    return mono


def align_frames(seconds: float, min_sec: float = 0.0) -> int:
    return max(int(math.ceil(max(seconds, min_sec) * FPS)), 1)


def main() -> None:
    V2_AUDIO.mkdir(parents=True, exist_ok=True)
    if not BED_WAV.exists():
        raise FileNotFoundError(f"Missing bed loop: {BED_WAV}")

    # 1. Generate 4 short crisp narrator bridges
    vo1 = synthesize_andrew(
        "Renault hid nine kilos of steel inside their nose. And broke Formula One.",
        rate="+8%", pitch="-2Hz", out_mp3=V2_AUDIO / "_v2_vo1.mp3", tail_pad_sec=0.14
    )
    vo2 = synthesize_andrew(
        "A free-floating weight bouncing opposite the kerbs. Zero air ever touched it.",
        rate="+4%", pitch="-2Hz", out_mp3=V2_AUDIO / "_v2_vo2.mp3", tail_pad_sec=0.14
    )
    vo3 = synthesize_andrew(
        "The FIA's own stewards ruled it legal. So the FIA appealed... itself.",
        rate="+2%", pitch="-2Hz", out_mp3=V2_AUDIO / "_v2_vo3.mp3", tail_pad_sec=0.18
    )
    vo4 = synthesize_andrew(
        "They stripped it out mid-season. Alonso won anyway.",
        rate="+6%", pitch="-2Hz", out_mp3=V2_AUDIO / "_v2_vo4.mp3", tail_pad_sec=0.10
    )

    # 2. Extract real 2006 archival voices
    q_bria1 = prep_real_voice(FOOTAGE / "briatore_06.mp4", ss=23.35, to=25.60)
    q_bria2a = prep_real_voice(FOOTAGE / "briatore_06.mp4", ss=42.35, to=43.95)
    q_bria2b = prep_real_voice(FOOTAGE / "briatore_06.mp4", ss=49.72, to=50.62)
    q_alonso_monza = prep_real_voice(FOOTAGE / "alonso_monza06.mp4", ss=41.00, to=44.10)
    q_alonso_brazil = prep_real_voice(V2_FOOTAGE / "alonso_brazil06_radio.mp4", ss=1.35, to=3.85)

    # Combine Briatore sarcasm quote: 'He may have a lot of help this year' + 0.14s beat gap + 'Lucky guy.'
    gap_140ms = np.zeros(int(0.14 * SR), dtype=np.float64)
    q_bria2_combined = np.concatenate([q_bria2a, gap_140ms, q_bria2b])

    # 3. Build frame-exact 10-shot schedule
    # Keep total ~36.5-38.5s with pure beat moments + real quotes
    shots_spec = [
        {
            "shot_id": 1,
            "name": "shot01_hook_r26",
            "type": "3d",
            "voice_type": "andrew",
            "audio": vo1,
            "pad_frames": 4,
            "text": "Renault hid nine kilos of steel inside their nose. And broke Formula One.",
            "footnote": "Renault R26 · 2006 F1 Season",
        },
        {
            "shot_id": 2,
            "name": "shot02_dominance_onboard",
            "type": "footage",
            "voice_type": "beat",
            "audio": None,
            "fixed_frames": 74,  # 3.083s pure @t4ctix groove over R26 Hungary '06 onboard chasing Ferrari
            "text": "",
            "footnote": "Renault R26 Onboard · First 9 Races of 2006",
        },
        {
            "shot_id": 3,
            "name": "shot03_wireframe_cutaway",
            "type": "3d",
            "voice_type": "andrew",
            "audio": vo2,
            "pad_frames": 6,
            "text": "A free-floating weight bouncing opposite the kerbs. Zero air ever touched it.",
            "footnote": "Tuned Mass Damper · 9 kg Tungsten + Helical Springs",
        },
        {
            "shot_id": 4,
            "name": "shot04_proof_legal_vs_appeal",
            "type": "proof_cards",
            "voice_type": "andrew",
            "audio": vo3,
            "pad_frames": 18,  # +0.75s post-VO for 'ZERO AIR' punch cut
            "text": "The FIA's own stewards ruled it legal. So the FIA appealed... itself.",
            "footnote": "FIA Stewards (Jul 28) vs Court of Appeal (Aug 22, 2006)",
        },
        {
            "shot_id": 5,
            "name": "shot05_points_crash_ferrari",
            "type": "3d",
            "voice_type": "beat",
            "audio": None,
            "fixed_frames": 98,  # 4.083s (~2 full @t4ctix bars): 50f graph + 48f R26 vs F2006 faceoff
            "text": "",
            "footnote": "2006 Constructors & Drivers Lead · Rd 9 to Rd 16",
        },
        {
            "shot_id": 6,
            "name": "shot06_briatore_interfere",
            "type": "roto_speaker",
            "voice_type": "real_briatore",
            "audio": q_bria1,
            "pad_frames": 4,
            "text": "When they interfere in the sport...",
            "footnote": "Flavio Briatore · Renault Team Principal · 2006",
        },
        {
            "shot_id": 7,
            "name": "shot07_briatore_sarcasm_schumi",
            "type": "roto_plus_cut",
            "voice_type": "real_briatore_schumi",
            "audio": q_bria2_combined,
            "pad_frames": 28,  # +1.17s beat cut of Schumacher smiling right after 'Lucky guy.'!
            "text": "He may have a lot of help this year... Lucky guy.",
            "footnote": "Briatore & Michael Schumacher · 2006 Season",
        },
        {
            "shot_id": 8,
            "name": "shot08_alonso_not_a_sport",
            "type": "roto_speaker",
            "voice_type": "real_alonso",
            "audio": q_alonso_monza,
            "pad_frames": 4,
            "text": "I don't consider anymore Formula One like a sport.",
            "footnote": "Fernando Alonso · Monza Press Conference · Sept 2006",
        },
        {
            "shot_id": 9,
            "name": "shot09_still_won_payoff",
            "type": "vo_plus_footage",
            "voice_type": "andrew_then_alonso",
            "audio": np.concatenate([vo4, np.zeros(int(0.08 * SR)), q_alonso_brazil]),
            "pad_frames": 4,
            "text": "They stripped it out mid-season. Alonso won anyway. Thank you, fantastic job!",
            "footnote": "Interlagos · Oct 22, 2006 · Alonso 134 vs Schumacher 121",
        },
        {
            "shot_id": 10,
            "name": "shot10_verdict_outro",
            "type": "3d",
            "voice_type": "beat",
            "audio": None,
            "fixed_frames": 68,  # 2.833s (48f LEGAL OR RIGGED? + 20f DEDA [R26] CLIPS)
            "text": "LEGAL OR RIGGED?",
            "footnote": "Renault R26 vs Ferrari F2006 · FIA Art. 3.15",
        },
    ]

    cur_frame = 0
    schedule: list[dict] = []
    voice_events: list[tuple[int, int, np.ndarray, str, dict]] = []  # start_s, dur_s, pcm, tag, meta

    for s in shots_spec:
        if s["audio"] is not None:
            audio_sec = len(s["audio"]) / SR
            dur_frames = align_frames(audio_sec) + s["pad_frames"]
        else:
            dur_frames = s["fixed_frames"]

        start_frame = cur_frame
        end_frame = cur_frame + dur_frames
        start_sec = start_frame / FPS
        end_sec = end_frame / FPS
        entry = {
            "shot_id": s["shot_id"],
            "name": s["name"],
            "type": s["type"],
            "voice_type": s["voice_type"],
            "start_frame": start_frame,
            "end_frame": end_frame,
            "duration_frames": dur_frames,
            "start_sec": round(start_sec, 4),
            "end_sec": round(end_sec, 4),
            "duration_sec": round(dur_frames / FPS, 4),
            "text": s["text"],
            "footnote": s["footnote"],
        }
        # Extra sub-timings for split shots
        if s["shot_id"] == 7:
            bria_end_frame = start_frame + align_frames(len(q_bria2_combined) / SR) + 2
            entry["briatore_end_frame"] = bria_end_frame
            entry["schumi_start_frame"] = bria_end_frame
        if s["shot_id"] == 9:
            vo4_end_frame = start_frame + align_frames(len(vo4) / SR)
            entry["vo4_end_frame"] = vo4_end_frame
            entry["radio_start_frame"] = vo4_end_frame

        schedule.append(entry)
        if s["audio"] is not None:
            s_sample = int(round(start_sec * SR))
            voice_events.append((s_sample, len(s["audio"]), s["audio"], s["name"], entry))
        cur_frame = end_frame

    total_frames = cur_frame
    total_sec = total_frames / FPS
    total_samples = int(round(total_sec * SR))
    print(f"Total Ep16 v2 duration: {total_sec:.3f}s ({total_frames} frames @ {FPS}fps)")

    # 4. Assemble continuous @t4ctix groove + sidechain ducking + voices
    bed_full = read_stereo_pcm(BED_WAV, SR)
    if len(bed_full) < total_samples:
        reps = (total_samples // len(bed_full)) + 2
        bed_full = np.tile(bed_full, (reps, 1))
    bed = bed_full[:total_samples].copy()

    # Track where voices are active -> build smooth ducking envelope (-10.5dB solo -> -14.5dB under voice, so beat ALWAYS grooves)
    voice_bus = np.zeros((total_samples, 2), dtype=np.float64)
    duck_mask = np.zeros(total_samples, dtype=np.float64)

    for s_sample, dur_s, pcm, tag, _ in voice_events:
        end_s = min(total_samples, s_sample + dur_s)
        chunk = pcm[: end_s - s_sample]
        voice_bus[s_sample:end_s, 0] += chunk * 0.707
        voice_bus[s_sample:end_s, 1] += chunk * 0.707
        duck_mask[s_sample:end_s] = 1.0

    # Smooth duck_mask with 120ms Gaussian/moving window for musical breathing
    smooth_n = int(0.12 * SR)
    duck_smooth = np.convolve(duck_mask, np.ones(smooth_n) / smooth_n, mode="same")
    # Also do subtle 125 BPM beat pump or keep original groove intact (the track itself already pumps cleanly!)
    solo_gain = db_to_lin(-10.5)
    voice_gain = db_to_lin(-15.5)
    bed_gain = solo_gain + (voice_gain - solo_gain) * duck_smooth
    bed_mixed = bed * bed_gain[:, None]

    # Voice normalization relative to bed
    mix = bed_mixed + voice_bus * db_to_lin(-1.0)

    # Fade out very end last 120ms cleanly
    fade_end = int(0.12 * SR)
    mix[-fade_end:] *= np.linspace(1.0, 0.0, fade_end)[:, None]

    raw_mix = V2_AUDIO / "_raw_mix.wav"
    save_wav_16bit(raw_mix, mix, SR)

    # Two-pass loudnorm to -13.9 LUFS, -1.0 dBTP
    p1 = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-i", str(raw_mix),
            "-af", "loudnorm=I=-13.9:TP=-1.0:LRA=7:print_format=json",
            "-f", "null", "NUL",
        ],
        capture_output=True, text=True, check=True
    )
    m = re.search(r"\{[\s\S]*?\}", p1.stderr)
    stats = json.loads(m.group(0))
    ln_filter = (
        f"loudnorm=I=-13.9:TP=-1.0:LRA=7:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_mix), "-af", ln_filter,
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le", str(OUT_WAV),
        ],
        check=True,
    )
    if raw_mix.exists():
        raw_mix.unlink()

    # Verify EBU R128 on mastered file
    p2 = subprocess.run(
        ["ffmpeg", "-y", "-hide_banner", "-i", str(OUT_WAV), "-af", "ebur128=peak=true", "-f", "null", "NUL"],
        capture_output=True, text=True, check=True
    )
    print("=== Master Loudness ===")
    for line in p2.stderr.splitlines()[-18:]:
        if "I:" in line or "Threshold:" in line or "Peak:" in line or "LRA" in line:
            print(" ", line)

    # 5. Whisper word timestamps per voice event for exact typography sync
    from faster_whisper import WhisperModel
    model = WhisperModel("base", device="cpu", compute_type="int8")
    captions = []
    for s_sample, dur_s, pcm, tag, entry in voice_events:
        tmp_seg = V2_AUDIO / f"_tmp_{tag}.wav"
        save_wav_16bit(tmp_seg, pcm, SR)
        segs, _ = model.transcribe(str(tmp_seg), word_timestamps=True)
        words = []
        base_t = s_sample / SR
        for seg in segs:
            if seg.words:
                for w in seg.words:
                    words.append({
                        "word": w.word.strip(),
                        "start": round(base_t + w.start, 3),
                        "end": round(base_t + w.end, 3),
                        "frame": int(round((base_t + w.start) * FPS)),
                    })
        tmp_seg.unlink(missing_ok=True)
        captions.append({
            "shot_id": entry["shot_id"],
            "name": tag,
            "start_sec": entry["start_sec"],
            "end_sec": entry["end_sec"],
            "text": entry["text"],
            "words": words,
        })

    SCHEDULE_JSON.write_text(
        json.dumps({"fps": FPS, "total_frames": total_frames, "total_sec": round(total_sec, 4), "shots": schedule}, indent=2),
        encoding="utf-8",
    )
    CAPTIONS_JSON.write_text(json.dumps(captions, indent=2), encoding="utf-8")
    print(f"Saved {SCHEDULE_JSON} & {CAPTIONS_JSON}")


if __name__ == "__main__":
    main()
