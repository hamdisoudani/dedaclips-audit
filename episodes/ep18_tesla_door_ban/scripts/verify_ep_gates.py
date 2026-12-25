"""
Automated Pre-Upload Kill-Gate Verifier for DedaClips (Episode 18+).
Runs ffmpeg + numpy/PIL checks against decoded MP4 + captions.json + 12-frame contact sheet.
Exit code 0 = PASS ALL GATES. Exit code 1 = FAIL (DO NOT UPLOAD).
"""
from __future__ import annotations

import json
import math
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np
from PIL import Image


def extract_frame(mp4: Path, t: float, out_png: Path) -> np.ndarray:
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.3f}", "-i", str(mp4),
         "-frames:v", "1", str(out_png)],
        check=True,
    )
    return np.asarray(Image.open(out_png).convert("RGB"), dtype=np.float32) / 255.0


def luma(arr: np.ndarray) -> np.ndarray:
    return 0.2126 * arr[:, :, 0] + 0.7152 * arr[:, :, 1] + 0.0722 * arr[:, :, 2]


def audio_stats(mp4: Path, start_s: float, dur_s: float) -> tuple[float, float]:
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
        tmp = Path(tf.name)
    try:
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start_s:.3f}", "-t", f"{dur_s:.3f}",
             "-i", str(mp4), "-ac", "1", "-ar", "16000", "-f", "wav", str(tmp)],
            check=True,
        )
        with wave.open(str(tmp), "rb") as w:
            raw = w.readframes(w.getnframes())
    finally:
        tmp.unlink(missing_ok=True)
    s = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0
    if len(s) == 0:
        return -99.0, 0.0
    rms = float(np.sqrt(np.mean(s * s)))
    rms_db = 20 * math.log10(max(rms, 1e-6))
    spec = np.abs(np.fft.rfft(s))
    freqs = np.fft.rfftfreq(len(s), 1 / 16000.0)
    sub = float(np.sum(spec[freqs < 200.0] ** 2)) / (float(np.sum(spec ** 2)) + 1e-12) * 100.0
    return rms_db, sub


def main() -> int:
    if len(sys.argv) < 3:
        print("Usage: verify_ep_gates.py <mp4_path> <captions_json>")
        return 2
    mp4 = Path(sys.argv[1])
    cap_p = Path(sys.argv[2])
    dur = float(subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(mp4)],
        text=True,
    ).strip())

    checks: list[tuple[str, bool, str]] = []
    with tempfile.TemporaryDirectory() as td:
        td_p = Path(td)
        # Frame 0..3s
        ts = [0.0, 0.5, 1.0, 2.0, 3.0]
        frames = [extract_frame(mp4, t, td_p / f"f_{t:.1f}.png") for t in ts]
        f0 = frames[0]
        L0 = luma(f0)
        h, w = L0.shape
        pct_bright = float(np.mean(L0 > 0.70)) * 100.0
        p05, p95, p99 = [float(np.percentile(L0, q)) for q in (5, 95, 99)]
        dr = p95 - p05
        mid_std = float(np.std(L0[int(h * 0.35):int(h * 0.75), :]))
        sat = f0.max(axis=2) - f0.min(axis=2)
        sat_high = float(np.mean(sat > 0.45)) * 100.0
        red_dom = float(np.mean((f0[:, :, 0] - np.maximum(f0[:, :, 1], f0[:, :, 2])) > 0.25)) * 100.0
        gx = np.abs(np.diff(L0, axis=1, prepend=L0[:, :1]))
        gy = np.abs(np.diff(L0, axis=0, prepend=L0[:1, :]))
        grad = (gx + gy) / 2.0
        top_flat_grey = float(np.mean((sat[:int(h * 0.35), :] < 0.12) & (grad[:int(h * 0.35), :] < 0.002))) * 100.0

        checks.append(("G1 Bright pixels L>0.70 >= 5.0%", pct_bright >= 5.0, f"{pct_bright:.1f}%"))
        checks.append(("G2 Specular p99>=0.80 & p95>=0.65", p99 >= 0.80 and p95 >= 0.65, f"p99={p99:.2f} p95={p95:.2f}"))
        checks.append(("G3 Dynamic range p95-p05 >= 0.55", dr >= 0.55, f"{dr:.2f}"))
        checks.append(("G4 Mid-frame std >= 0.21", mid_std >= 0.21, f"{mid_std:.3f}"))
        checks.append(("G5 Anti-monochrome S>0.45<=45% RedDom<=30%", sat_high <= 45.0 and red_dom <= 30.0, f"S>0.45={sat_high:.1f}% RedDom={red_dom:.1f}%"))
        checks.append(("G6 Top-35% flat neutral grey <= 15%", top_flat_grey <= 15.0, f"{top_flat_grey:.1f}%"))

        # Motion gates (above caption band y < 58%)
        ym = int(h * 0.58)
        m05 = float(np.mean(np.abs(frames[1][:ym] - f0[:ym])))
        m10 = float(np.mean(np.abs(frames[2][:ym] - f0[:ym])))
        m20 = float(np.mean(np.abs(frames[3][:ym] - f0[:ym])))
        checks.append(("M1 Motion 0->0.5s >= 0.050", m05 >= 0.050, f"{m05:.3f}"))
        checks.append(("M2 Motion 0->1.0s >= 0.080", m10 >= 0.080, f"{m10:.3f}"))
        checks.append(("M3 Motion 0->2.0s >= 0.100", m20 >= 0.100, f"{m20:.3f}"))

        # Audio gates
        rms05, sub05 = audio_stats(mp4, 0.0, 0.5)
        checks.append(("A1 Audio 0-0.5s RMS >= -14.8 dB", rms05 >= -14.8, f"{rms05:.1f} dB"))
        checks.append(("A2 Audio 0-0.5s sub200 <= 30% (or RMS>-14)", sub05 <= 30.0 or rms05 > -14.0, f"{sub05:.1f}%"))

        # Hook timing from captions.json
        caps = json.loads(cap_p.read_text(encoding="utf-8"))
        b1_words = caps[0]["words"]
        w0_start = b1_words[0]["start"]
        b1_end = b1_words[-1]["end"]
        checks.append(("A3 Word 1 start <= 0.04s", w0_start <= 0.04, f"{w0_start:.3f}s"))
        checks.append(("A4 Beat 1 hook complete <= 2.20s", b1_end <= 2.20, f"{b1_end:.2f}s"))

        # 12-frame setup diversity check (cosine sim of downsampled 64x112 RGB)
        vecs = []
        for i in range(12):
            ti = min(dur - 0.1, (i + 0.5) * dur / 12.0)
            arr = extract_frame(mp4, ti, td_p / f"s_{i:02d}.png")
            sm = np.asarray(Image.fromarray((arr * 255).astype(np.uint8)).resize((64, 112)), dtype=np.float32).flatten()
            sm = sm - sm.mean()
            sm = sm / (np.linalg.norm(sm) + 1e-8)
            vecs.append(sm)
        clusters: list[list[int]] = []
        for idx, v in enumerate(vecs):
            placed = False
            for c in clusters:
                if float(np.dot(v, vecs[c[0]])) > 0.72:
                    c.append(idx)
                    placed = True
                    break
            if not placed:
                clusters.append([idx])
        max_cluster = max(len(c) for c in clusters)
        n_unique = len(clusters)
        checks.append(("S1 Diversity max cluster <= 3/12 & unique >= 7", max_cluster <= 3 and n_unique >= 7, f"max={max_cluster}/12 unique={n_unique}/12"))

    failed = 0
    print(f"=== KILL-GATE REPORT: {mp4.name} ({dur:.2f}s) ===")
    for name, ok, val in checks:
        tag = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
        print(f"  [{tag}] {name:46s} -> {val}")
    print(f"\nRESULT: {'ALL GATES PASSED' if failed == 0 else f'{failed} GATE(S) FAILED'}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
