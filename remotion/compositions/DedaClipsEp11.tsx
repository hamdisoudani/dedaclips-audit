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
import { EP11_CAPTIONS, EP11_FPS, EP11_SHOTS, type Ep11Shot } from "../data/ep11Data";
import type { Caption } from "../types/timeline";

interface CaptionPage {
  startMs: number;
  endMs: number;
  tokens: Caption[];
}

function buildSmartPhrasePages(
  captions: Caption[],
  maxCharsPerPage = 24,
  maxWordsPerPage = 4,
): CaptionPage[] {
  if (!captions.length) return [];

  const rawPages: CaptionPage[] = [];
  let bucket: Caption[] = [];
  let charCount = 0;

  const flush = () => {
    if (!bucket.length) return;
    rawPages.push({
      startMs: bucket[0].startMs,
      endMs: bucket[bucket.length - 1].endMs,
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
    const nextChars = charCount + clean.length + (bucket.length > 0 ? 1 : 0);

    if (
      bucket.length > 0 &&
      (endsSentence ||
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

  // Zero-orphan post-pass: never leave a 1-word page dangling alone
  const merged: CaptionPage[] = [];
  for (let i = 0; i < rawPages.length; i++) {
    const page = rawPages[i];
    if (page.tokens.length === 1 && merged.length > 0) {
      const prev = merged[merged.length - 1];
      const prevGap = page.startMs - prev.endMs;
      if (prev.tokens.length <= 4 && prevGap < 650) {
        prev.tokens = [...prev.tokens, ...page.tokens];
        prev.endMs = page.endMs;
        continue;
      }
    }
    if (
      page.tokens.length === 1 &&
      i + 1 < rawPages.length &&
      rawPages[i + 1].startMs - page.endMs < 650
    ) {
      rawPages[i + 1].tokens = [...page.tokens, ...rawPages[i + 1].tokens];
      rawPages[i + 1].startMs = page.startMs;
      continue;
    }
    merged.push({ ...page });
  }

  return merged;
}

const ShotLayer: React.FC<{ shot: Ep11Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const isFirst = shot.shot_id === 1;

  // Shot 1 starts strictly at 1.00x / 0px for exact 1:1 thumbnail-to-Frame-0 continuity
  const whipProgress = isFirst
    ? 1
    : interpolate(frame, [0, 6], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.cubic),
      });

  const baseScale = isFirst
    ? 1.0
    : interpolate(whipProgress, [0, 1], [1.11, 1.0]);
  const dir = shot.shot_id % 2 === 0 ? 1 : -1;
  const shiftX = isFirst ? 0 : interpolate(whipProgress, [0, 1], [44 * dir, 0]);

  // Shot 4 spring-snap micro-punch (around local f=150..164)
  let accentScale = 1.0;
  let flashAlpha = 0.0;
  let flashColor = "rgba(110, 231, 255, 0.25)";
  let shakeX = 0;
  let shakeY = 0;

  if (shot.shot_id === 4 && frame >= 149 && frame <= 165) {
    accentScale = interpolate(frame, [149, 154, 165], [1.0, 1.032, 1.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    flashAlpha = interpolate(frame, [149, 153, 165], [0, 0.22, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    flashColor = `rgba(120, 232, 255, ${flashAlpha.toFixed(3)})`;
  }

  // Shot 5 FIA Ban slam impact shake (around local f=105..121)
  if (shot.shot_id === 5 && frame >= 105 && frame <= 121) {
    const decay = interpolate(frame, [105, 121], [1.0, 0.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    accentScale = 1.03; // overscan so shake never exposes black border edges
    shakeX = Math.sin(frame * 2.4) * 10 * decay;
    shakeY = Math.cos(frame * 3.1) * 7 * decay;
    flashAlpha = interpolate(frame, [105, 109, 121], [0, 0.20, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    flashColor = `rgba(235, 36, 36, ${flashAlpha.toFixed(3)})`;
  }

  const finalScale = baseScale * accentScale;

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#8AD8FF" }}>
      <AbsoluteFill
        style={{
          transform: `translate(${(shiftX + shakeX).toFixed(2)}px, ${shakeY.toFixed(2)}px) scale(${finalScale.toFixed(4)})`,
          transformOrigin: "50% 50%",
        }}
      >
        <OffthreadVideo
          src={staticFile(`dedaclips/ep11/shot${shot.shot_id}.mp4`)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      {flashAlpha > 0.005 && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 50%, transparent 48%, ${flashColor} 100%)`,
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

  const pages = useMemo(() => buildSmartPhrasePages(EP11_CAPTIONS, 20, 3), []);

  const activePage = pages.find(
    (p, idx) =>
      currentMs >= p.startMs &&
      (currentMs <= p.endMs + 140 &&
        (idx + 1 >= pages.length || currentMs < pages[idx + 1].startMs)),
  );

  if (!activePage) return null;

  const totalChars = activePage.tokens
    .map((t) => t.text.trim())
    .join(" ").length;
  const fontSize = totalChars <= 13 ? 64 : totalChars <= 18 ? 56 : 48;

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
              textShadow:
                "0 5px 0 #090D14, 0 10px 20px rgba(0, 0, 0, 0.78)",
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

export const DedaClipsEp11: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#8AD8FF" }}>
      <Audio src={staticFile("dedaclips/ep11/ep11_master_audio.wav")} />
      {EP11_SHOTS.map((shot) => (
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

export { EP11_FPS };
