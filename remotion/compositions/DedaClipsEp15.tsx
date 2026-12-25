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
  EP15_CAPTIONS,
  EP15_CUES,
  EP15_FPS,
  EP15_SHOTS,
  type Ep15Shot,
} from "../data/ep15Data";
import type { Caption } from "../types/timeline";

interface CaptionPage {
  startMs: number;
  endMs: number;
  shotEndMs: number;
  tokens: Caption[];
}

function findShotForMs(ms: number, shots: Ep15Shot[]): Ep15Shot {
  for (const s of shots) {
    if (ms >= Math.round(s.startSec * 1000) && ms < Math.round(s.endSec * 1000)) {
      return s;
    }
  }
  return shots[shots.length - 1];
}

function buildSmartPhrasePages(
  captions: Caption[],
  shots: Ep15Shot[],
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
    const endsSentence = prev ? /[.!?—:]$/.test(prev.text.trim()) : false;
    const crossShot = prev
      ? findShotForMs(tok.startMs, shots).shot_id !== findShotForMs(prev.startMs, shots).shot_id
      : false;
    const nextChars = charCount + clean.length + (bucket.length > 0 ? 1 : 0);

    if (
      bucket.length > 0 &&
      (crossShot ||
        endsSentence ||
        gapMs > 340 ||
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
      const prevEndsSentence = /[.!?—:]$/.test(prev.tokens[prev.tokens.length - 1].text.trim());
      if (
        !prevEndsSentence &&
        prev.shotEndMs === page.shotEndMs &&
        prev.tokens.length <= 2 &&
        prevGap < 600 &&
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
        nextGap < 600 &&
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

/**
 * Minimal 2D vector engineering callout (bare SVG line + bracket + crisp outlined text).
 * ZERO dark rounded CalloutPill boxes per skill.md v9.0 Gate 7!
 */
const VectorCallout: React.FC<{
  label: string;
  accent: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  bracketWidth?: number;
  opacity: number;
}> = ({ label, accent, x1, y1, x2, y2, bracketWidth = 0, opacity }) => {
  if (opacity <= 0.01) return null;
  const textLeft = Math.min(x1, x2);
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity }}>
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}>
        {/* Pointer line with crisp dark outline behind for daylight/workshop contrast */}
        <line
          x1={x1}
          y1={y1}
          x2={x2}
          y2={y2}
          stroke="#090D14"
          strokeWidth={8}
          strokeLinecap="round"
        />
        <line
          x1={x1}
          y1={y1}
          x2={x2}
          y2={y2}
          stroke={accent}
          strokeWidth={4}
          strokeLinecap="round"
        />
        <circle cx={x1} cy={y1} r={9} fill={accent} stroke="#090D14" strokeWidth={4} />
        {bracketWidth > 0 && (
          <>
            <path
              d={`M ${x1 - bracketWidth / 2} ${y1 - 14} L ${x1 - bracketWidth / 2} ${y1 + 14} M ${x1 - bracketWidth / 2} ${y1} L ${x1 + bracketWidth / 2} ${y1} M ${x1 + bracketWidth / 2} ${y1 - 14} L ${x1 + bracketWidth / 2} ${y1 + 14}`}
              fill="none"
              stroke="#090D14"
              strokeWidth={8}
              strokeLinecap="round"
            />
            <path
              d={`M ${x1 - bracketWidth / 2} ${y1 - 14} L ${x1 - bracketWidth / 2} ${y1 + 14} M ${x1 - bracketWidth / 2} ${y1} L ${x1 + bracketWidth / 2} ${y1} M ${x1 + bracketWidth / 2} ${y1 - 14} L ${x1 + bracketWidth / 2} ${y1 + 14}`}
              fill="none"
              stroke={accent}
              strokeWidth={4}
              strokeLinecap="round"
            />
          </>
        )}
      </svg>
      <div
        style={{
          position: "absolute",
          top: y2 - 44,
          left: Math.max(64, Math.min(620, textLeft - 40)),
          fontFamily: "'Arial Black', 'Segoe UI Black', 'Impact', sans-serif",
          fontWeight: 900,
          fontSize: 30,
          letterSpacing: "0.04em",
          color: accent,
          paintOrder: "stroke fill",
          WebkitTextStroke: "8px #090D14",
          textShadow: "0 4px 0 #090D14",
          whiteSpace: "nowrap",
        }}
      >
        {label}
      </div>
    </AbsoluteFill>
  );
};

const BeatLayer: React.FC<{ shot: Ep15Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const isFirst = shot.shot_id === 1;

  // Beat 1 starts strictly at 1.00x / 0px for crisp Frame 0 continuity
  const whipProgress = isFirst
    ? 1
    : interpolate(frame, [0, 5], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.cubic),
      });

  const baseScale = isFirst ? 1.0 : interpolate(whipProgress, [0, 1], [1.07, 1.0]);
  const dir = shot.shot_id % 2 === 0 ? 1 : -1;
  const shiftX = isFirst ? 0 : interpolate(whipProgress, [0, 1], [28 * dir, 0]);

  let accentScale = 1.0;
  let flashAlpha = 0.0;
  let shakeX = 0;
  let shakeY = 0;

  // Beat 8 braking snap impact burst
  if (shot.shot_id === 8) {
    const fBrk = EP15_CUES.brakeBeat8LocalFrame;
    if (frame >= fBrk && frame <= fBrk + 12) {
      const decay = interpolate(frame, [fBrk, fBrk + 12], [1.0, 0.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      accentScale = 1.025;
      shakeX = Math.sin(frame * 2.7) * 8 * decay;
      shakeY = Math.cos(frame * 3.3) * 6 * decay;
      flashAlpha = interpolate(frame, [fBrk, fBrk + 4, fBrk + 12], [0, 0.18, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
    }
  }

  // Beat 4 & Beat 7 bare 2D vector callout opacity
  let vectorCallout: React.ReactNode = null;
  if (shot.shot_id === 4) {
    const fRam = Math.max(8, EP15_CUES.ramBeat4LocalFrame - 12);
    const op = interpolate(
      frame,
      [fRam, fRam + 8, shot.durationFrames - 8, shot.durationFrames],
      [0, 1, 1, 0],
      { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
    );
    vectorCallout = (
      <VectorCallout
        label="1,000 N STATIC TEST · PASS"
        accent="#22FF88"
        x1={485}
        y1={760}
        x2={310}
        y2={560}
        opacity={op}
      />
    );
  } else if (shot.shot_id === 7) {
    const fGap = Math.max(8, EP15_CUES.gapOpenBeat7LocalFrame - 8);
    const op = interpolate(
      frame,
      [fGap, fGap + 8, shot.durationFrames - 8, shot.durationFrames],
      [0, 1, 1, 0],
      { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
    );
    vectorCallout = (
      <VectorCallout
        label="MINI-DRS SLOT GAP · 210 MPH"
        accent="#00E5FF"
        x1={735}
        y1={985}
        x2={420}
        y2={740}
        bracketWidth={96}
        opacity={op}
      />
    );
  }

  const finalScale = baseScale * accentScale;

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#2C3440" }}>
      <AbsoluteFill
        style={{
          transform: `translate(${(shiftX + shakeX).toFixed(2)}px, ${shakeY.toFixed(2)}px) scale(${finalScale.toFixed(4)})`,
          transformOrigin: "50% 50%",
        }}
      >
        <OffthreadVideo
          src={staticFile(`dedaclips/ep15/shot${shot.shot_id}.mp4`)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      {flashAlpha > 0.005 && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 50%, transparent 48%, rgba(255, 72, 16, ${flashAlpha.toFixed(3)}) 100%)`,
            pointerEvents: "none",
          }}
        />
      )}
      {vectorCallout}
    </AbsoluteFill>
  );
};

const CaptionsOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentMs = (frame / fps) * 1000;

  const pages = useMemo(
    () => buildSmartPhrasePages(EP15_CAPTIONS, EP15_SHOTS, 20, 3),
    [],
  );

  const activePage = pages.find(
    (p, idx) =>
      currentMs >= p.startMs &&
      currentMs <= p.endMs + 140 &&
      (idx + 1 >= pages.length || currentMs < pages[idx + 1].startMs),
  );

  if (!activePage) return null;

  const totalChars = activePage.tokens.map((t) => t.text.trim()).join(" ").length;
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

export const DedaClipsEp15: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#2C3440" }}>
      <Audio src={staticFile("dedaclips/ep15/ep15_master_audio.wav")} />
      {EP15_SHOTS.map((shot) => (
        <Sequence
          key={shot.shot_id}
          from={shot.startFrame}
          durationInFrames={shot.durationFrames}
        >
          <BeatLayer shot={shot} />
        </Sequence>
      ))}
      <CaptionsOverlay />
    </AbsoluteFill>
  );
};
