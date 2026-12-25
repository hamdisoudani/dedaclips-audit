import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  OffthreadVideo,
  Sequence,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont as loadMontserrat } from "@remotion/google-fonts/Montserrat";
import { EP09_CAPTIONS, EP09_SHOTS } from "../data/ep09Data";
import type { Caption } from "../types/timeline";

const { fontFamily: montserratFont } = loadMontserrat("italic", {
  weights: ["900"],
  subsets: ["latin"],
});

const GOLD_WORD_RE =
  /(BIGGEST|CROWBARS|TAXES|TAX-FREE|FORTUNE|300-FOOT|COLUMBUS|THOUSANDS|GREEDY|STORM|SANK|5,000-TON|RENFREW|CRASHED|FREE|LOOPHOLE|SAILS|PLANKS|0%|\d+)/i;

const WEAK_TAIL_RE =
  /^(THE|A|AN|TO|OF|AND|FOR|IN|ON|WITH|AT|BY|OR|AS|SO)$/i;

interface PhraseToken {
  text: string;
  fromMs: number;
  toMs: number;
}

interface PhrasePage {
  startMs: number;
  endMs: number;
  tokens: PhraseToken[];
}

function buildSmartPhrasePages(captions: Caption[]): PhrasePage[] {
  const pages: PhrasePage[] = [];
  let buf: Caption[] = [];

  const flush = () => {
    if (!buf.length) return;
    pages.push({
      startMs: buf[0].startMs,
      endMs: buf[buf.length - 1].endMs,
      tokens: buf.map((c) => ({
        text: c.text.trim(),
        fromMs: c.startMs,
        toMs: c.endMs,
      })),
    });
    buf = [];
  };

  for (let i = 0; i < captions.length; i++) {
    const c = captions[i];
    const clean = c.text.trim();
    if (!clean) continue;

    if (buf.length > 0) {
      const prevClean = buf[buf.length - 1].text.trim();
      const gap = c.startMs - buf[buf.length - 1].endMs;
      const charSum =
        buf.reduce((acc, item) => acc + item.text.trim().length, 0) +
        clean.length;
      const prevIsWeakTail = WEAK_TAIL_RE.test(prevClean.replace(/[^a-zA-Z]/g, ""));

      if (/[.!?,;:]$/.test(prevClean) || gap > 180) {
        flush();
      } else if (buf.length >= 3) {
        flush();
      } else if (buf.length === 2 && (charSum > 14 || !prevIsWeakTail)) {
        flush();
      }
    }
    buf.push(c);

    // Avoid starting a 2-word flush on a weak tail if next word exists in same clause
    if (
      buf.length === 2 &&
      WEAK_TAIL_RE.test(clean.replace(/[^a-zA-Z]/g, "")) &&
      !/[.!?,;:]$/.test(clean) &&
      i + 1 < captions.length
    ) {
      const nxt = captions[i + 1];
      const nxtLen = nxt.text.trim().length;
      const curChars = buf.reduce((acc, item) => acc + item.text.trim().length, 0);
      if (curChars + nxtLen <= 18 && nxt.startMs - c.endMs <= 160) {
        continue;
      }
    }
  }
  flush();
  return pages;
}

const DedaPopCaptions: React.FC<{ captions: Caption[] }> = ({ captions }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pages = useMemo(() => buildSmartPhrasePages(captions), [captions]);
  const currentTimeMs = (frame / fps) * 1000;

  const activePage = pages.find(
    (p, idx) =>
      currentTimeMs >= p.startMs &&
      (idx === pages.length - 1
        ? currentTimeMs <= p.endMs + 80
        : currentTimeMs < pages[idx + 1].startMs && currentTimeMs <= p.endMs + 140)
  );

  if (!activePage) {
    return null;
  }

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        top: 1280,
        width: "100%",
        transform: "translateY(-50%)",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        pointerEvents: "none",
        zIndex: 40,
        fontFamily: montserratFont,
        paddingLeft: 64,
        paddingRight: 64,
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "12px 20px",
          textAlign: "center",
        }}
      >
        {activePage.tokens.map((token, idx) => {
          const isLast = idx === activePage.tokens.length - 1;
          const isActive =
            currentTimeMs >= token.fromMs &&
            (isLast ? currentTimeMs <= token.toMs + 60 : currentTimeMs < token.toMs);

          const rawWord = token.text.toUpperCase();
          const isGold = GOLD_WORD_RE.test(rawWord);

          let wordScale = 1;
          if (isActive) {
            const startF = Math.round((token.fromMs / 1000) * fps);
            const dt = Math.max(0, frame - startF);
            const pop = spring({
              frame: dt,
              fps,
              config: { damping: 13, mass: 0.35, stiffness: 260 },
            });
            wordScale = interpolate(pop, [0, 1], [0.96, 1.07], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
          }

          return (
            <span
              key={`${token.fromMs}-${idx}`}
              style={{
                display: "inline-block",
                margin: "0 14px",
                padding: "0 6px",
                fontSize: 74,
                fontWeight: 900,
                fontStyle: "italic",
                lineHeight: 1.08,
                letterSpacing: "0.01em",
                color: isGold ? "#FFD60A" : "#FFFFFF",
                WebkitTextStroke: "10px #070B14",
                paintOrder: "stroke fill",
                textShadow:
                  "0 0 16px rgba(56, 189, 248, 0.30), 4px 7px 0px #050811",
                transform: `scale(${wordScale})`,
                transformOrigin: "center center",
              }}
            >
              {rawWord}
            </span>
          );
        })}
      </div>
    </div>
  );
};

const ShotClip: React.FC<{
  shotId: number;
  durationInFrames: number;
  impactLocalFrame?: number;
}> = ({ shotId, durationInFrames, impactLocalFrame }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cutSnap = spring({
    frame: f,
    fps,
    config: { damping: 14, mass: 0.45, stiffness: 220 },
  });
  let scale = interpolate(cutSnap, [0, 1], [1.03, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  let flashOpacity = 0;
  let offsetY = 0;
  if (impactLocalFrame != null) {
    const df = f - impactLocalFrame;
    if (df >= 0 && df <= 6) {
      scale *= interpolate(df, [0, 2, 6], [1.025, 1.04, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      offsetY = interpolate(df, [0, 1, 3, 6], [0, 9, -4, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      flashOpacity = interpolate(df, [0, 1, 4], [0.20, 0.12, 0.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
    }
  }

  return (
    <AbsoluteFill style={{ backgroundColor: "#06101F" }}>
      <AbsoluteFill
        style={{
          transform: `translateY(${offsetY}px) scale(${scale})`,
          transformOrigin: "center center",
        }}
      >
        <OffthreadVideo
          src={staticFile(`dedaclips/ep09/shot${shotId}.mp4`)}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
        />
      </AbsoluteFill>
      {flashOpacity > 0 && (
        <AbsoluteFill
          style={{
            backgroundColor: "#FFF3D6",
            opacity: flashOpacity,
            pointerEvents: "none",
          }}
        />
      )}
      {f >= durationInFrames - 1 && null}
    </AbsoluteFill>
  );
};

export const DedaClipsEp09: React.FC = () => {
  const impactFrames: Record<number, number | undefined> = {
    1: 2,
    2: Math.round(EP09_SHOTS[1].durationFrames * 0.22),
    4: Math.round(EP09_SHOTS[3].durationFrames * 0.39),
    5: Math.round(EP09_SHOTS[4].durationFrames * 0.36),
    6: Math.round(EP09_SHOTS[5].durationFrames * 0.50),
  };

  return (
    <AbsoluteFill style={{ backgroundColor: "#06101F" }}>
      {EP09_SHOTS.map((shot) => (
        <Sequence
          key={shot.shot_id}
          from={shot.startFrame}
          durationInFrames={shot.durationFrames}
        >
          <ShotClip
            shotId={shot.shot_id}
            durationInFrames={shot.durationFrames}
            impactLocalFrame={impactFrames[shot.shot_id]}
          />
        </Sequence>
      ))}

      <DedaPopCaptions captions={EP09_CAPTIONS} />
      <Audio src={staticFile("dedaclips/ep09/ep09_master_audio.wav")} />
    </AbsoluteFill>
  );
};
