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
  EP12_BANNED_LOCAL_FRAME,
  EP12_CAPTIONS,
  EP12_FPS,
  EP12_PHOTO_LOCAL_FRAME,
  EP12_SHOTS,
  type Ep12Shot,
} from "../data/ep12Data";
import type { Caption } from "../types/timeline";

interface CaptionPage {
  startMs: number;
  endMs: number;
  shotEndMs: number;
  tokens: Caption[];
}

function findShotForMs(ms: number, shots: Ep12Shot[]): Ep12Shot {
  for (const s of shots) {
    if (ms >= s.startSec * 1000 && ms < s.endSec * 1000) {
      return s;
    }
  }
  return shots[shots.length - 1];
}

function buildSmartPhrasePages(
  captions: Caption[],
  shots: Ep12Shot[],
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

  // Zero-orphan post-pass: keep shot boundaries sacred & clamp merged length <= 22 chars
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

const ViewfinderFlashOverlay: React.FC<{ alpha: number }> = ({ alpha }) => {
  if (alpha <= 0.005) return null;
  const cornerStyle: React.CSSProperties = {
    position: "absolute",
    width: 74,
    height: 74,
    borderColor: `rgba(255, 216, 59, ${alpha.toFixed(3)})`,
    borderStyle: "solid",
    filter: `drop-shadow(0 0 3px rgba(9, 13, 20, ${(alpha * 0.95).toFixed(3)}))`,
    pointerEvents: "none",
  };
  return (
    <AbsoluteFill style={{ pointerEvents: "none" }}>
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 48%, transparent 58%, rgba(8, 10, 16, ${(alpha * 0.46).toFixed(3)}) 100%)`,
          pointerEvents: "none",
        }}
      />
      <div style={{ ...cornerStyle, top: 240, left: 96, borderWidth: "6px 0 0 6px" }} />
      <div style={{ ...cornerStyle, top: 240, right: 96, borderWidth: "6px 6px 0 0" }} />
      <div style={{ ...cornerStyle, bottom: 520, left: 96, borderWidth: "0 0 6px 6px" }} />
      <div style={{ ...cornerStyle, bottom: 520, right: 96, borderWidth: "0 6px 6px 0" }} />
    </AbsoluteFill>
  );
};

const ShotLayer: React.FC<{ shot: Ep12Shot }> = ({ shot }) => {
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

  // Pre-cut outgoing momentum ramp (last 4 frames of Shots 1..5)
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
  let goldAlpha = 0;

  if (shot.shot_id === 2) {
    inScale = interpolate(inT, [0, 1], [1.13, 1.0]);
    inBlur = interpolate(inT, [0, 1], [2.2, 0.0]);
  } else if (shot.shot_id === 3) {
    inScale = interpolate(inT, [0, 1], [1.12, 1.0]);
    inShiftX = interpolate(inT, [0, 1], [46, 0]);
  } else if (shot.shot_id === 4) {
    inScale = interpolate(inT, [0, 1], [1.10, 1.0]);
    inShiftX = interpolate(inT, [0, 1], [42, 0]);
  } else if (shot.shot_id === 5) {
    inScale = interpolate(inT, [0, 1], [1.10, 1.0]);
  } else if (shot.shot_id === 6) {
    inScale = interpolate(inT, [0, 1], [1.12, 1.0]);
    goldAlpha = interpolate(inT, [0, 1], [0.22, 0.0]);
  }

  if (Math.abs(inShiftX) > 8) {
    inBlur = Math.max(inBlur, 2.0);
  }

  // Shot 1 intra-shot Beat micro-punch inertia (around Beat cuts f=54 and f=106; Frame 0 stays 1.0000x!)
  let intraScale = 1.0;
  if (shot.shot_id === 1) {
    if (frame >= 51 && frame <= 53) {
      intraScale = interpolate(frame, [51, 53], [1.0, 1.07], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.in(Easing.cubic),
      });
    } else if (frame >= 54 && frame <= 58) {
      intraScale = interpolate(frame, [54, 58], [1.09, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.exp),
      });
    } else if (frame >= 103 && frame <= 105) {
      intraScale = interpolate(frame, [103, 105], [1.0, 1.07], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.in(Easing.cubic),
      });
    } else if (frame >= 106 && frame <= 110) {
      intraScale = interpolate(frame, [106, 110], [1.09, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.exp),
      });
    }
  }

  let outScale = 1.0;
  let outShiftX = 0;
  if (shot.shot_id === 1) {
    outScale = interpolate(outT, [0, 1], [1.0, 1.09]);
  } else if (shot.shot_id === 2) {
    outScale = interpolate(outT, [0, 1], [1.0, 1.07]);
    outShiftX = interpolate(outT, [0, 1], [0, -28]);
  } else if (shot.shot_id === 3) {
    outScale = interpolate(outT, [0, 1], [1.0, 1.06]);
    outShiftX = interpolate(outT, [0, 1], [0, -26]);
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

  // Shot 4 DSLR Shutter Flash + dark viewfinder brackets synced to EP12_PHOTO_LOCAL_FRAME
  const photoF = EP12_PHOTO_LOCAL_FRAME - 1;
  const banF = EP12_BANNED_LOCAL_FRAME - 1;
  let accentScale = 1.0;
  let shutterAlpha = 0.0;
  let bracketAlpha = 0.0;
  let vignetteColor = "";
  let vignetteAlpha = 0.0;
  let shakeX = 0;
  let shakeY = 0;

  if (shot.shot_id === 4) {
    if (frame >= photoF - 1 && frame <= photoF + 2) {
      shutterAlpha = interpolate(
        frame,
        [photoF - 1, photoF, photoF + 1, photoF + 2],
        [0.18, 0.52, 0.16, 0.0],
        { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
      );
      accentScale = interpolate(
        frame,
        [photoF - 1, photoF, photoF + 2],
        [1.0, 1.035, 1.0],
        { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
      );
    }
    if (frame >= photoF && frame <= photoF + 20) {
      bracketAlpha = interpolate(
        frame,
        [photoF, photoF + 1, photoF + 14, photoF + 20],
        [0.55, 0.90, 0.90, 0.0],
        { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
      );
    }
  }

  // Shot 5 BANNED Stamp Slam Impact Recoil synced to EP12_BANNED_LOCAL_FRAME
  if (shot.shot_id === 5 && frame >= banF && frame <= banF + 15) {
    const decay = interpolate(frame, [banF, banF + 15], [1.0, 0.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    accentScale = 1.04; // overscan so impact shake never exposes black border edges
    shakeX = Math.sin((frame - banF) * 2.5) * 11 * decay;
    shakeY = Math.cos((frame - banF) * 3.2) * 8 * decay;
    vignetteAlpha = interpolate(frame, [banF, banF + 3, banF + 15], [0, 0.24, 0], {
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
          src={staticFile(`dedaclips/ep12/shot${shot.shot_id}.mp4`)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      {shutterAlpha > 0.005 && (
        <AbsoluteFill
          style={{
            backgroundColor: `rgba(255, 255, 255, ${shutterAlpha.toFixed(3)})`,
            pointerEvents: "none",
          }}
        />
      )}
      <ViewfinderFlashOverlay alpha={bracketAlpha} />
      {vignetteAlpha > 0.005 && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 50%, transparent 48%, ${vignetteColor} 100%)`,
            pointerEvents: "none",
          }}
        />
      )}
      {goldAlpha > 0.005 && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 45%, rgba(255, 214, 90, ${goldAlpha.toFixed(3)}) 0%, transparent 72%)`,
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

  const pages = useMemo(() => buildSmartPhrasePages(EP12_CAPTIONS, EP12_SHOTS, 20, 3), []);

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

export const DedaClipsEp12: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#8AD8FF" }}>
      <Audio src={staticFile("dedaclips/ep12/ep12_master_audio.wav")} />
      {EP12_SHOTS.map((shot) => (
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

export { EP12_FPS };
