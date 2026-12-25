import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Easing,
  Img,
  interpolate,
  Sequence,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadAnton } from "@remotion/google-fonts/Anton";
import { loadFont as loadBarlowCondensed } from "@remotion/google-fonts/BarlowCondensed";
import {
  EP16_CAPTIONS,
  EP16_CUES,
  EP16_SHOTS,
  type Ep16Caption,
  type Ep16Shot,
  type Ep16Speaker,
} from "../data/ep16Data";

const { fontFamily: antonFamily } = loadAnton("normal", {
  weights: ["400"],
  subsets: ["latin"],
});
const { fontFamily: barlowFamily } = loadBarlowCondensed("normal", {
  weights: ["600", "700"],
  subsets: ["latin"],
});

type BeatMode = "studio" | "studio_depth" | "poster_red";

const BACKDROPS: Record<Exclude<BeatMode, "studio">, string> = {
  studio_depth:
    "radial-gradient(circle at 50% 42%, #C4D0DF 0%, #7C8A9C 55%, #465060 100%)",
  poster_red:
    "radial-gradient(circle at 50% 46%, #FF1A24 0%, #D90812 56%, #8A0006 100%)",
};

interface BeatStyleMeta {
  mode: BeatMode;
  bgWord?: string;
  bgSubLabel?: string;
  bgWordSize?: number;
  bgWordTop?: number;
  heroOrigin?: string;
}

const BEAT_META: Record<number, BeatStyleMeta> = {
  1: {
    mode: "studio_depth",
    bgWord: "+20 LBS",
    bgSubLabel: "2006 RENAULT R26",
    bgWordSize: 230,
    bgWordTop: 240,
    heroOrigin: "50% 56%",
  },
  2: {
    mode: "poster_red",
    bgWord: "$1M / GRAM",
    bgSubLabel: "F1 WEIGHT MARGIN",
    bgWordSize: 205,
    bgWordTop: 235,
    heroOrigin: "50% 62%",
  },
  3: { mode: "studio" },
  4: {
    mode: "studio_depth",
    bgWord: "-0.3s / LAP",
    bgSubLabel: "CHICANE KERBS",
    bgWordSize: 215,
    bgWordTop: 235,
    heroOrigin: "50% 58%",
  },
  5: {
    mode: "poster_red",
    bgWord: "SEALED",
    bgSubLabel: "NO AIRFLOW CONTACT",
    bgWordSize: 245,
    bgWordTop: 235,
    heroOrigin: "50% 56%",
  },
  6: { mode: "studio" },
  7: { mode: "studio" },
  8: { mode: "studio" },
  9: {
    mode: "poster_red",
    bgWord: "LEGAL",
    bgSubLabel: "FIA STEWARDS · 2006",
    bgWordSize: 245,
    bgWordTop: 235,
    heroOrigin: "50% 56%",
  },
  10: {
    mode: "poster_red",
    bgWord: "BRIATORE",
    bgSubLabel: "RENAULT TEAM BOSS · 2006",
    bgWordSize: 215,
    bgWordTop: 245,
    heroOrigin: "50% 62%",
  },
  11: {
    mode: "poster_red",
    bgWord: "ALONSO",
    bgSubLabel: "2006 MONZA PRESS CONF.",
    bgWordSize: 235,
    bgWordTop: 245,
    heroOrigin: "50% 62%",
  },
  12: { mode: "studio" },
};

interface CaptionPage {
  startMs: number;
  endMs: number;
  shotEndMs: number;
  speaker: Ep16Speaker;
  tokens: Ep16Caption[];
}

function findShotForMs(ms: number, shots: Ep16Shot[]): Ep16Shot {
  for (const s of shots) {
    if (ms >= Math.round(s.startSec * 1000) && ms < Math.round(s.endSec * 1000)) {
      return s;
    }
  }
  return shots[shots.length - 1];
}

function buildSmartPhrasePages(
  captions: Ep16Caption[],
  shots: Ep16Shot[],
  maxCharsPerPage = 20,
  maxWordsPerPage = 3,
): CaptionPage[] {
  if (!captions.length) return [];

  const rawPages: CaptionPage[] = [];
  let bucket: Ep16Caption[] = [];
  let charCount = 0;

  const flush = () => {
    if (!bucket.length) return;
    const shot = findShotForMs(bucket[0].startMs, shots);
    rawPages.push({
      startMs: bucket[0].startMs,
      endMs: bucket[bucket.length - 1].endMs,
      shotEndMs: shot.endSec * 1000,
      speaker: bucket[0].speaker ?? shot.speaker,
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
        prev.speaker === page.speaker &&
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
        next.speaker === page.speaker &&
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
 * Minimal bare 2D SVG vector engineering callout (ZERO dark rounded CalloutPill boxes!).
 */
const VectorArrowCallout: React.FC<{
  label: string;
  accent: string;
  x1: number;
  y1: number;
  x2: number;
  y2: number;
  arrowDir: "up" | "down";
  opacity: number;
}> = ({ label, accent, x1, y1, x2, y2, arrowDir, opacity }) => {
  if (opacity <= 0.01) return null;
  const headY = arrowDir === "up" ? y1 + 18 : y1 - 18;
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity }}>
      <svg width={1080} height={1920} style={{ position: "absolute", inset: 0 }}>
        <line x1={x1} y1={y1} x2={x2} y2={y2} stroke="#090D14" strokeWidth={9} strokeLinecap="round" />
        <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={accent} strokeWidth={4.5} strokeLinecap="round" />
        <polyline
          points={`${x1 - 14},${headY} ${x1},${y1} ${x1 + 14},${headY}`}
          fill="none"
          stroke="#090D14"
          strokeWidth={9}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <polyline
          points={`${x1 - 14},${headY} ${x1},${y1} ${x1 + 14},${headY}`}
          fill="none"
          stroke={accent}
          strokeWidth={4.5}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      <div
        style={{
          position: "absolute",
          top: y2 - 22,
          left: Math.max(48, Math.min(620, x2 - 40)),
          fontFamily: "'Arial Black', 'Segoe UI Black', 'Impact', sans-serif",
          fontWeight: 900,
          fontSize: 31,
          letterSpacing: "0.04em",
          color: accent,
          paintOrder: "stroke fill",
          WebkitTextStroke: "9px #090D14",
          textShadow: "0 4px 0 #090D14",
          whiteSpace: "nowrap",
        }}
      >
        {label}
      </div>
    </AbsoluteFill>
  );
};

const BrandStampOverlay: React.FC<{ stampFrame: number; totalStampFrames: number }> = ({
  stampFrame,
  totalStampFrames,
}) => {
  const slam = interpolate(stampFrame, [0, 3], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const blurPx = interpolate(stampFrame, [0, 3], [16, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.exp),
  });
  const textScale = interpolate(slam, [0, 1], [1.18, 1.0]);
  const dedaShiftY = interpolate(slam, [0, 1], [-34, 0]);
  const clipsShiftY = interpolate(slam, [0, 1], [34, 0]);
  const heroScale = interpolate(stampFrame, [0, totalStampFrames], [1.06, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });

  return (
    <AbsoluteFill style={{ overflow: "hidden", background: BACKDROPS.poster_red }}>
      <div
        style={{
          position: "absolute",
          top: 210,
          left: 0,
          right: 0,
          textAlign: "center",
          fontFamily: antonFamily,
          fontSize: 295,
          lineHeight: 0.85,
          letterSpacing: "-0.02em",
          color: "#080A0E",
          transform: `translateY(${dedaShiftY.toFixed(1)}px) scale(${textScale.toFixed(4)})`,
          filter: blurPx > 0.2 ? `blur(${blurPx.toFixed(1)}px)` : "none",
        }}
      >
        DEDA
      </div>
      <div
        style={{
          position: "absolute",
          top: 1365,
          left: 0,
          right: 0,
          textAlign: "center",
          fontFamily: antonFamily,
          fontSize: 295,
          lineHeight: 0.85,
          letterSpacing: "-0.02em",
          color: "#080A0E",
          transform: `translateY(${clipsShiftY.toFixed(1)}px) scale(${textScale.toFixed(4)})`,
          filter: blurPx > 0.2 ? `blur(${blurPx.toFixed(1)}px)` : "none",
        }}
      >
        CLIPS
      </div>
      <AbsoluteFill
        style={{
          transform: `scale(${heroScale.toFixed(4)})`,
          transformOrigin: "50% 54%",
        }}
      >
        <Img
          src={staticFile("dedaclips/ep16/shot12_stamp/frame_0001.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
    </AbsoluteFill>
  );
};

const BeatLayer: React.FC<{ shot: Ep16Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();

  // Beat 12 splits into B12a (Face-off Studio) and B12b (0.92s DEDA CLIPS Stamp)
  if (shot.shot_id === 12 && frame >= EP16_CUES.brandStampLocalFrame) {
    return (
      <BrandStampOverlay
        stampFrame={frame - EP16_CUES.brandStampLocalFrame}
        totalStampFrames={EP16_CUES.brandStampFrames}
      />
    );
  }

  const meta = BEAT_META[shot.shot_id] ?? { mode: "studio" as BeatMode };
  const isFirst = shot.shot_id === 1;
  const maxImgFrame =
    shot.shot_id === 12 ? EP16_CUES.brandStampLocalFrame : shot.durationFrames;
  const clampedFrame = Math.max(1, Math.min(maxImgFrame, frame + 1));
  const pngIdx = String(clampedFrame).padStart(4, "0");
  const imgSrc = staticFile(`dedaclips/ep16/shot${shot.shot_id}/frame_${pngIdx}.png`);

  // Beat 9 flips LEGAL -> BANNED right on "appealed"
  const isBeat9Banned = shot.shot_id === 9 && frame >= EP16_CUES.appealBeat9LocalFrame;
  const slamStartFrame = isBeat9Banned ? EP16_CUES.appealBeat9LocalFrame : 0;
  const localSlamF = frame - slamStartFrame;

  const slam = isFirst
    ? 1
    : interpolate(localSlamF, [0, 4], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.cubic),
      });

  if (meta.mode !== "studio") {
    const textBlur = isFirst
      ? 0
      : interpolate(localSlamF, [0, 3], [18, 0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
          easing: Easing.out(Easing.exp),
        });
    const textScale = isFirst ? 1.0 : interpolate(slam, [0, 1], [1.24, 1.0]);
    const heroScale = isFirst ? 1.0 : interpolate(slam, [0, 1], [1.085, 1.0]);
    const wordText = isBeat9Banned ? "BANNED" : meta.bgWord;
    const subText = isBeat9Banned ? "FIA APPEAL · AUG 2006" : meta.bgSubLabel;
    const wordColor =
      meta.mode === "studio_depth" ? "rgba(11, 15, 22, 0.84)" : "#080A0E";

    return (
      <AbsoluteFill style={{ overflow: "hidden", background: BACKDROPS[meta.mode] }}>
        {wordText && (
          <div
            style={{
              position: "absolute",
              top: meta.bgWordTop ?? 240,
              left: 0,
              right: 0,
              textAlign: "center",
              fontFamily: antonFamily,
              fontSize: meta.bgWordSize ?? 225,
              lineHeight: 0.86,
              letterSpacing: "-0.02em",
              color: wordColor,
              transform: `scale(${textScale.toFixed(4)})`,
              filter: textBlur > 0.2 ? `blur(${textBlur.toFixed(1)}px)` : "none",
            }}
          >
            {wordText}
            {subText && (
              <div
                style={{
                  fontFamily: barlowFamily,
                  fontWeight: 700,
                  fontSize: 30,
                  letterSpacing: "0.08em",
                  marginTop: 14,
                  opacity: 0.86,
                }}
              >
                {subText}
              </div>
            )}
          </div>
        )}
        <AbsoluteFill
          style={{
            transform: `scale(${heroScale.toFixed(4)})`,
            transformOrigin: meta.heroOrigin ?? "50% 56%",
          }}
        >
          <Img
            src={imgSrc}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      </AbsoluteFill>
    );
  }

  // Pure Studio RGB beats (3, 6, 7, 8, 12a) with crisp 5-frame directional whip-zoom
  const whip = interpolate(frame, [0, 5], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
    easing: Easing.out(Easing.cubic),
  });
  const baseScale = interpolate(whip, [0, 1], [1.065, 1.0]);
  const dir = shot.shot_id % 2 === 0 ? 1 : -1;
  const shiftX = interpolate(whip, [0, 1], [24 * dir, 0]);

  let beat7Arrows: React.ReactNode = null;
  if (shot.shot_id === 7) {
    const fStart = Math.max(6, EP16_CUES.bounceBeat7LocalFrame - 10);
    const op = interpolate(
      frame,
      [fStart, fStart + 6, shot.durationFrames - 6, shot.durationFrames],
      [0, 1, 1, 0],
      { extrapolateLeft: "clamp", extrapolateRight: "clamp" },
    );
    beat7Arrows = (
      <>
        <VectorArrowCallout
          label="KERB IMPACT"
          accent="#00E5FF"
          x1={710}
          y1={960}
          x2={560}
          y2={1080}
          arrowDir="up"
          opacity={op}
        />
        <VectorArrowCallout
          label="9 KG COUNTER-MASS"
          accent="#FFD83B"
          x1={520}
          y1={790}
          x2={180}
          y2={420}
          arrowDir="down"
          opacity={op}
        />
      </>
    );
  }

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#2C3440" }}>
      <AbsoluteFill
        style={{
          transform: `translateX(${shiftX.toFixed(2)}px) scale(${baseScale.toFixed(4)})`,
          transformOrigin: "50% 50%",
        }}
      >
        <Img
          src={imgSrc}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      {beat7Arrows}
    </AbsoluteFill>
  );
};

const CaptionsOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pages = useMemo(
    () => buildSmartPhrasePages(EP16_CAPTIONS, EP16_SHOTS, 20, 3),
    [],
  );

  // Auto-hide captions during the 0.92s DEDA CLIPS brand stamp (strictly after all hooks!)
  if (frame >= EP16_CUES.brandStampStartFrame) return null;

  const currentMs = (frame / fps) * 1000;

  const activePage = pages.find(
    (p, idx) =>
      currentMs >= p.startMs &&
      currentMs <= p.endMs + 140 &&
      (idx + 1 >= pages.length || currentMs < pages[idx + 1].startMs),
  );

  if (!activePage) return null;

  const isQuote = activePage.speaker === "briatore" || activePage.speaker === "alonso";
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
        let word = tok.text.trim().toUpperCase();
        if (isQuote && i === 0) word = `“${word}`;
        if (isQuote && i === activePage.tokens.length - 1) word = `${word}”`;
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

export const DedaClipsEp16: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#2C3440" }}>
      <Audio src={staticFile("dedaclips/ep16/ep16_master_audio.wav")} />
      {EP16_SHOTS.map((shot) => (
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
