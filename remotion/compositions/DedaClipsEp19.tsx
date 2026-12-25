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
  EP19_CAPTIONS,
  EP19_CUES,
  EP19_SHOTS,
  type Ep19Shot,
} from "../data/ep19Data";
import type { Caption } from "../types/timeline";

interface CaptionPage {
  startMs: number;
  endMs: number;
  shotEndMs: number;
  tokens: Caption[];
}

function findShotForMs(ms: number, shots: Ep19Shot[]): Ep19Shot {
  for (const s of shots) {
    if (ms >= Math.round(s.startSec * 1000) && ms < Math.round(s.endSec * 1000)) {
      return s;
    }
  }
  return shots[shots.length - 1];
}

function buildSmartPhrasePages(
  captions: Caption[],
  shots: Ep19Shot[],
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
 * Minimal bare 2D SVG engineering pointer (ZERO dark rounded CalloutPill boxes!).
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
        <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#090D14" strokeWidth={8} strokeLinecap="round" />
        <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={accent} strokeWidth={4} strokeLinecap="round" />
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
          top: y2 - 46,
          left: Math.max(64, Math.min(540, textLeft - 40)),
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

const BeatLayer: React.FC<{ shot: Ep19Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const isFirst = shot.shot_id === 1;

  // Beat 1 strictly starts at 1.00x / 0px for crisp Frame 0 continuity
  const whipProgress = isFirst
    ? 1
    : interpolate(frame, [0, 5], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.cubic),
      });

  const baseScale = isFirst ? 1.0 : interpolate(whipProgress, [0, 1], [1.06, 1.0]);
  const dir = shot.shot_id % 2 === 0 ? 1 : -1;
  const shiftX = isFirst ? 0 : interpolate(whipProgress, [0, 1], [24 * dir, 0]);

  let accentScale = 1.0;
  let shakeX = 0;
  let shakeY = 0;
  if (shot.shot_id === 8) {
    const fStamp = EP19_CUES.stampBeat8LocalFrame;
    if (frame >= fStamp && frame <= fStamp + 9) {
      const decay = interpolate(frame, [fStamp, fStamp + 9], [1.0, 0.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      accentScale = 1.022;
      shakeX = Math.sin(frame * 2.8) * 7 * decay;
      shakeY = Math.cos(frame * 3.4) * 5 * decay;
    }
  }

  let vectorCallout: React.ReactNode = null;
  if (shot.shot_id === 2) {
    const op = interpolate(frame, [10, 18, shot.durationFrames - 10, shot.durationFrames], [0, 1, 1, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    vectorCallout = (
      <VectorCallout
        label="60 x 40 x 20 CM · ACO RULE"
        accent="#FFD83B"
        x1={520}
        y1={790}
        x2={270}
        y2={560}
        bracketWidth={110}
        opacity={op}
      />
    );
  } else if (shot.shot_id === 6) {
    const fSlide = Math.max(8, EP19_CUES.slideBeat6LocalFrame - 10);
    const op = interpolate(frame, [fSlide, fSlide + 8, shot.durationFrames - 8, shot.durationFrames], [0, 1, 1, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
    vectorCallout = (
      <VectorCallout
        label="90L FUEL BAY · FITS"
        accent="#22FF88"
        x1={560}
        y1={910}
        x2={290}
        y2={660}
        bracketWidth={100}
        opacity={op}
      />
    );
  }

  const finalScale = baseScale * accentScale;

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#1D2430" }}>
      <AbsoluteFill
        style={{
          transform: `translate(${(shiftX + shakeX).toFixed(2)}px, ${shakeY.toFixed(2)}px) scale(${finalScale.toFixed(4)})`,
          transformOrigin: "50% 50%",
        }}
      >
        <OffthreadVideo
          src={staticFile(`dedaclips/ep19/shot${shot.shot_id}.mp4`)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      {vectorCallout}
    </AbsoluteFill>
  );
};

const CaptionsOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentMs = (frame / fps) * 1000;

  const pages = useMemo(
    () => buildSmartPhrasePages(EP19_CAPTIONS, EP19_SHOTS, 20, 3),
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
        left: 88,
        right: 88,
        top: 1248,
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        alignItems: "center",
        columnGap: 26,
        rowGap: 10,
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
              padding: "0 4px",
              whiteSpace: "nowrap",
            }}
          >
            {word}
          </span>
        );
      })}
    </div>
  );
};

export const DedaClipsEp19: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#1D2430" }}>
      <Audio src={staticFile("dedaclips/ep19/ep19_master_audio.wav")} />
      {EP19_SHOTS.map((shot) => (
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
