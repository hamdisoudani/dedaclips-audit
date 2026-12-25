import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  interpolate,
  OffthreadVideo,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  EP13_BLAST_LOCAL_FRAME,
  EP13_BLEW_LOCAL_FRAME,
  EP13_CAPTIONS,
  EP13_CUTOPEN_LOCAL_FRAME,
  EP13_ERASED_LOCAL_FRAME,
  EP13_FPS,
  EP13_SHOTS,
  type Ep13Shot,
} from "../data/ep13Data";
import type { Caption } from "../types/timeline";

interface CaptionPage {
  startMs: number;
  endMs: number;
  shotEndMs: number;
  tokens: Caption[];
}

function findShotForMs(ms: number, shots: Ep13Shot[]): Ep13Shot {
  for (const s of shots) {
    if (ms >= s.startSec * 1000 && ms < s.endSec * 1000) {
      return s;
    }
  }
  return shots[shots.length - 1];
}

function buildSmartPhrasePages(
  captions: Caption[],
  shots: Ep13Shot[],
  maxCharsPerPage = 20,
  maxWordsPerPage = 3,
): CaptionPage[] {
  if (!captions.length) return [];

  const rawPages: CaptionPage[] = [];
  let bucket: Caption[] = [];
  let charCount = 0;

  const flush = () => {
    if (!bucket.length) return;
    const shot = findShotForMs(bucket[0].startMs, shots);
    rawPages.push({
      startMs: bucket[0].startMs,
      endMs: bucket[bucket.length - 1].endMs,
      shotEndMs: shot.endSec * 1000,
      tokens: bucket,
    });
    bucket = [];
    charCount = 0;
  };

  for (const tok of captions) {
    const clean = tok.text.trim();
    if (!clean) continue;
    const prev = bucket[bucket.length - 1];
    const gapMs = prev ? tok.startMs - prev.endMs : 0;
    const endsSentence = prev ? /[.!?]$/.test(prev.text.trim()) : false;
    const crossShot = prev
      ? findShotForMs(tok.startMs, shots).shot_id !== findShotForMs(prev.startMs, shots).shot_id
      : false;
    const nextChars = charCount + clean.length + (bucket.length > 0 ? 1 : 0);

    if (
      bucket.length > 0 &&
      (crossShot ||
        endsSentence ||
        gapMs > 380 ||
        bucket.length >= maxWordsPerPage ||
        nextChars > maxCharsPerPage)
    ) {
      flush();
    }

    bucket.push(tok);
    charCount += clean.length + (bucket.length > 1 ? 1 : 0);
  }
  flush();

  const pageText = (p: CaptionPage) => p.tokens.map((t) => t.text.trim()).join(" ");
  const merged: CaptionPage[] = [];
  for (let i = 0; i < rawPages.length; i++) {
    const page = rawPages[i];
    if (page.tokens.length === 1 && merged.length > 0) {
      const prev = merged[merged.length - 1];
      const prevGap = page.startMs - prev.endMs;
      const combinedLen = `${pageText(prev)} ${pageText(page)}`.length;
      if (
        prev.shotEndMs === page.shotEndMs &&
        prev.tokens.length <= 2 &&
        prevGap < 650 &&
        combinedLen <= 22
      ) {
        prev.tokens = [...prev.tokens, ...page.tokens];
        prev.endMs = page.endMs;
        continue;
      }
    }
    if (page.tokens.length === 1 && i + 1 < rawPages.length) {
      const next = rawPages[i + 1];
      const nextGap = next.startMs - page.endMs;
      const combinedLen = `${pageText(page)} ${pageText(next)}`.length;
      if (
        next.shotEndMs === page.shotEndMs &&
        next.tokens.length <= 2 &&
        nextGap < 650 &&
        combinedLen <= 22
      ) {
        next.tokens = [...page.tokens, ...next.tokens];
        next.startMs = page.startMs;
        continue;
      }
    }
    merged.push({ ...page });
  }

  return merged;
}

const ShotLayer: React.FC<{ shot: Ep13Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const dur = shot.durationFrames;
  const isFirst = shot.shot_id === 1;
  const isLast = shot.shot_id === 6;

  // Incoming exponential match-cut inertia (first 6 frames).
  // Shot 1 Frame 0 is strictly 1.0000x / 0px / 0 blur for exact 1:1 thumbnail continuity!
  const inT = isFirst
    ? 1
    : interpolate(frame, [0, 6], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.exp),
      });

  const outStart = dur - 4;
  const outT = isLast
    ? 0
    : interpolate(frame, [outStart, dur - 1], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.in(Easing.cubic),
      });

  let inScale = 1.0;
  let inShiftX = 0;
  let inBlur = 0;

  if (shot.shot_id === 2) {
    inScale = interpolate(inT, [0, 1], [1.12, 1.0]);
    inBlur = interpolate(inT, [0, 1], [2.0, 0.0]);
  } else if (shot.shot_id === 3) {
    inScale = interpolate(inT, [0, 1], [1.11, 1.0]);
    inShiftX = interpolate(inT, [0, 1], [44, 0]);
  } else if (shot.shot_id === 4) {
    inScale = interpolate(inT, [0, 1], [1.10, 1.0]);
    inShiftX = interpolate(inT, [0, 1], [40, 0]);
  } else if (shot.shot_id === 5) {
    inScale = interpolate(inT, [0, 1], [1.11, 1.0]);
  } else if (shot.shot_id === 6) {
    inScale = interpolate(inT, [0, 1], [1.10, 1.0]);
  }

  if (Math.abs(inShiftX) > 8) {
    inBlur = Math.max(inBlur, 2.0);
  }

  // Intra-shot match-cut micro-punches: Shot 1 Beat 1->2 & Shot 5 Beat 1->2 (Frame 0 strictly 1.0000x)
  let intraScale = 1.0;
  if (shot.shot_id === 1) {
    const cutF = Math.max(48, EP13_CUTOPEN_LOCAL_FRAME - 8) - 1;
    if (frame >= cutF - 3 && frame <= cutF - 1) {
      intraScale = interpolate(frame, [cutF - 3, cutF - 1], [1.0, 1.07], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.in(Easing.cubic),
      });
    } else if (frame >= cutF && frame <= cutF + 4) {
      intraScale = interpolate(frame, [cutF, cutF + 4], [1.09, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.exp),
      });
    }
  } else if (shot.shot_id === 5) {
    const fBurst = Math.max(20, EP13_BLEW_LOCAL_FRAME);
    const peekCutF = Math.min(dur - 40, fBurst + 46) - 1;
    if (frame >= peekCutF - 3 && frame <= peekCutF - 1) {
      intraScale = interpolate(frame, [peekCutF - 3, peekCutF - 1], [1.0, 1.06], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.in(Easing.cubic),
      });
    } else if (frame >= peekCutF && frame <= peekCutF + 4) {
      intraScale = interpolate(frame, [peekCutF, peekCutF + 4], [1.08, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.exp),
      });
    }
  }

  let outScale = 1.0;
  let outShiftX = 0;
  if (shot.shot_id === 1) {
    outScale = interpolate(outT, [0, 1], [1.0, 1.08]);
  } else if (shot.shot_id === 2) {
    outScale = interpolate(outT, [0, 1], [1.0, 1.07]);
    outShiftX = interpolate(outT, [0, 1], [0, -26]);
  } else if (shot.shot_id === 3) {
    outScale = interpolate(outT, [0, 1], [1.0, 1.06]);
    outShiftX = interpolate(outT, [0, 1], [0, -24]);
  } else if (shot.shot_id === 4) {
    outScale = interpolate(outT, [0, 1], [1.0, 1.06]);
  } else if (shot.shot_id === 5) {
    outScale = interpolate(outT, [0, 1], [1.0, 1.07]);
  } else if (isLast) {
    const loopT = interpolate(frame, [dur - 8, dur - 1], [0, 1], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.in(Easing.cubic),
    });
    outScale = interpolate(loopT, [0, 1], [1.0, 1.07]);
  }

  const blastF = EP13_BLAST_LOCAL_FRAME - 1;
  const sprayF = Math.max(19, EP13_BLEW_LOCAL_FRAME - 1);
  const erasedF = EP13_ERASED_LOCAL_FRAME - 1;

  let accentScale = 1.0;
  let amberAlpha = 0.0;
  let vignetteColor = "";
  let vignetteAlpha = 0.0;
  let shakeX = 0;
  let shakeY = 0;

  if (shot.shot_id === 4 && frame >= blastF && frame <= blastF + 8) {
    accentScale = interpolate(frame, [blastF, blastF + 3, blastF + 8], [1.0, 1.03, 1.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  }

  // Shot 5 Detroit vent-pop micro-shake + amber flash synced to EP13_BLEW_LOCAL_FRAME
  if (shot.shot_id === 5) {
    if (frame >= sprayF - 1 && frame <= sprayF + 4) {
      amberAlpha = interpolate(frame, [sprayF - 1, sprayF, sprayF + 4], [0.0, 0.34, 0.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
    }
    if (frame >= sprayF && frame <= sprayF + 8) {
      const decay = interpolate(frame, [sprayF, sprayF + 8], [1.0, 0.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      accentScale = 1.03;
      shakeX = Math.sin((frame - sprayF) * 2.8) * 7 * decay;
      shakeY = Math.cos((frame - sprayF) * 3.4) * 5 * decay;
    }
  }

  // Shot 6 ERASED stamp slam recoil synced to EP13_ERASED_LOCAL_FRAME
  if (shot.shot_id === 6 && frame >= erasedF && frame <= erasedF + 15) {
    const decay = interpolate(frame, [erasedF, erasedF + 15], [1.0, 0.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    accentScale = 1.04;
    shakeX = Math.sin((frame - erasedF) * 2.5) * 11 * decay;
    shakeY = Math.cos((frame - erasedF) * 3.2) * 8 * decay;
    vignetteAlpha = interpolate(frame, [erasedF, erasedF + 3, erasedF + 15], [0, 0.24, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    vignetteColor = `rgba(230, 28, 32, ${vignetteAlpha.toFixed(3)})`;
  }

  const finalScale = inScale * intraScale * outScale * accentScale;
  const totalShiftX = inShiftX + outShiftX + shakeX;

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#8AD8FF" }}>
      <AbsoluteFill
        style={{
          transform: `translate(${totalShiftX.toFixed(2)}px, ${shakeY.toFixed(2)}px) scale(${finalScale.toFixed(4)})`,
          transformOrigin: "50% 50%",
          filter: inBlur > 0.05 ? `blur(${inBlur.toFixed(2)}px)` : undefined,
        }}
      >
        <OffthreadVideo
          src={staticFile(`dedaclips/ep13/shot${shot.shot_id}.mp4`)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      {amberAlpha > 0.005 && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 48%, rgba(255, 196, 56, ${amberAlpha.toFixed(3)}) 0%, transparent 72%)`,
            pointerEvents: "none",
          }}
        />
      )}
      {vignetteAlpha > 0.005 && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 50%, transparent 48%, ${vignetteColor} 100%)`,
            pointerEvents: "none",
          }}
        />
      )}
    </AbsoluteFill>
  );
};

const CaptionsOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentMs = (frame / fps) * 1000;

  const pages = useMemo(() => buildSmartPhrasePages(EP13_CAPTIONS, EP13_SHOTS, 20, 3), []);

  const activePage = pages.find((p, idx) => {
    const displayEndMs = Math.min(p.endMs + 140, p.shotEndMs - 1);
    return (
      currentMs >= p.startMs &&
      currentMs <= displayEndMs &&
      (idx + 1 >= pages.length || currentMs < pages[idx + 1].startMs)
    );
  });

  if (!activePage) return null;

  const totalChars = activePage.tokens.map((t) => t.text.trim()).join(" ").length;
  const fontSize = totalChars <= 14 ? 64 : totalChars <= 21 ? 56 : 48;

  return (
    <div
      style={{
        position: "absolute",
        left: 96,
        right: 96,
        top: 1248,
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        alignItems: "center",
        gap: "10px 24px",
        textAlign: "center",
        pointerEvents: "none",
      }}
    >
      {activePage.tokens.map((tok, i) => {
        const isActive = currentMs >= tok.startMs && currentMs <= tok.endMs + 60;
        const word = tok.text.trim().toUpperCase();
        return (
          <span
            key={`${tok.startMs}-${i}`}
            style={{
              fontFamily: "'Arial Black', 'Segoe UI Black', 'Impact', sans-serif",
              fontWeight: 900,
              fontSize,
              lineHeight: 1.14,
              letterSpacing: "0.02em",
              color: isActive ? "#FFD83B" : "#FFFFFF",
              paintOrder: "stroke fill",
              WebkitTextStroke: "11px #090D14",
              textShadow: "0 5px 0 #090D14, 0 10px 20px rgba(0, 0, 0, 0.78)",
              transform: isActive ? "scale(1.03)" : "scale(1.0)",
              transition: "none",
              display: "inline-block",
              padding: "0 2px",
            }}
          >
            {word}
          </span>
        );
      })}
    </div>
  );
};

export const DedaClipsEp13: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#8AD8FF" }}>
      <Audio src={staticFile("dedaclips/ep13/ep13_master_audio.wav")} />
      {EP13_SHOTS.map((shot) => (
        <Sequence
          key={shot.shot_id}
          from={shot.startFrame}
          durationInFrames={shot.durationFrames}
        >
          <ShotLayer shot={shot} />
        </Sequence>
      ))}
      <CaptionsOverlay />
    </AbsoluteFill>
  );
};

export { EP13_FPS };
