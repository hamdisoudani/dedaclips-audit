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
import { EP10_CAPTIONS, EP10_SHOTS } from "../data/ep10Data";
import type { Caption } from "../types/timeline";

const { fontFamily: montserratFont } = loadMontserrat("italic", {
  weights: ["900"],
  subsets: ["latin"],
});

const GOLD_WORD_RE =
  /(38|MILES|CABLE|CABLES|BILLIONAIRES|MILLIONS|\$300|MILLION|300|HUNDRED|BLASTING|MOUNTAINS|MILLISECONDS|BUY|ULTRA-FAST|BOTS|BOT|RACE|SHARES|IEX|ORANGE|350|MICROSECOND|SPEED|BUMP|BROKE|FRONT-RUNNING|BAN|SEC|APPROVED|LIGHT|GLORIFIED|EXTENSION|CORD|\d+)/i;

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

function pageChars(tokens: PhraseToken[]): number {
  return tokens.reduce((acc, t) => acc + t.text.length, 0) + Math.max(0, tokens.length - 1);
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
      const curHasPunct = /[.!?,;:]$/.test(clean);

      if (/[.!?,;:]$/.test(prevClean) || gap > 220) {
        flush();
      } else if (buf.length >= 3) {
        flush();
      } else if (buf.length === 2) {
        // Keep punctuation-ending tail words inside this 3-word group if compact (eliminates 1-word orphans!)
        if (curHasPunct && charSum <= 20 && gap <= 200) {
          // keep in buf so it flushes cleanly together on next iteration
        } else if (charSum > 15 || !prevIsWeakTail) {
          flush();
        }
      }
    }
    buf.push(c);

    // Avoid stranding a weak tail word as the end of a 2-word flush
    if (
      buf.length === 2 &&
      WEAK_TAIL_RE.test(clean.replace(/[^a-zA-Z]/g, "")) &&
      !/[.!?,;:]$/.test(clean) &&
      i + 1 < captions.length
    ) {
      const nxt = captions[i + 1];
      const nxtLen = nxt.text.trim().length;
      const curChars = buf.reduce((acc, item) => acc + item.text.trim().length, 0);
      if (curChars + nxtLen <= 20 && nxt.startMs - c.endMs <= 200) {
        continue;
      }
    }
  }
  flush();

  // Post-pass: eliminate single-word orphans cleanly by balancing 3->2+2 or merging 2+1
  const merged: PhrasePage[] = [];
  for (const p of pages) {
    if (merged.length > 0 && p.tokens.length === 1) {
      const prev = merged[merged.length - 1];
      const gap = p.startMs - prev.endMs;
      if (gap <= 360) {
        if (prev.tokens.length === 3) {
          const moved = prev.tokens.pop()!;
          prev.endMs = prev.tokens[prev.tokens.length - 1].toMs;
          p.tokens.unshift(moved);
          p.startMs = moved.fromMs;
        } else if (prev.tokens.length === 2) {
          prev.tokens.push(p.tokens[0]);
          prev.endMs = p.endMs;
          continue;
        }
      }
    }
    merged.push(p);
  }
  return merged;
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

  // Clamp font size dynamically so even longer phrases maintain >= 10% horizontal mobile safe margins
  const chars = pageChars(activePage.tokens);
  const fontSize = chars <= 12 ? 70 : chars <= 16 ? 62 : 54;

  return (
    <div
      style={{
        position: "absolute",
        left: 0,
        top: 1285,
        width: "100%",
        transform: "translateY(-50%)",
        display: "flex",
        justifyContent: "center",
        alignItems: "center",
        pointerEvents: "none",
        zIndex: 40,
        fontFamily: montserratFont,
        paddingLeft: 96,
        paddingRight: 96,
        boxSizing: "border-box",
      }}
    >
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          gap: "8px 14px",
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
                margin: "0 3px",
                padding: "0 3px",
                fontSize,
                fontWeight: 900,
                fontStyle: "italic",
                lineHeight: 1.08,
                letterSpacing: "0.01em",
                color: isGold ? "#FFD60A" : "#FFFFFF",
                WebkitTextStroke: "9px #070B14",
                paintOrder: "stroke fill",
                textShadow:
                  "0 0 14px rgba(56, 189, 248, 0.25), 4px 6px 0px #050811",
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

const ShotVfxAccent: React.FC<{ shotId: number; localFrame: number; durationInFrames: number }> = ({
  shotId,
  localFrame,
  durationInFrames,
}) => {
  // Subtle beat-synced accents complementing the Flow Veo animations (zero top HUD or tilted banners!)
  if (shotId === 4) {
    const burstStart = Math.max(20, durationInFrames - 52);
    const df = localFrame - burstStart;
    if (df < 0) return null;
    const r = interpolate(df, [0, 32], [60, 420], { extrapolateRight: "clamp" });
    const op = interpolate(df, [0, 7, 32], [0, 0.80, 0], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <svg width="1080" height="1920" viewBox="0 0 1080 1920">
          <circle cx={760} cy={930} r={r} fill="none" stroke="#FFD60A" strokeWidth={12} opacity={op} />
        </svg>
      </AbsoluteFill>
    );
  }

  if (shotId === 5) {
    const slamFrame = Math.max(40, durationInFrames - 34);
    const df = localFrame - slamFrame;
    if (df < 0) return null;
    const r = interpolate(df, [0, 26], [35, 340], { extrapolateRight: "clamp" });
    const op = interpolate(df, [0, 5, 26], [0, 0.85, 0], { extrapolateRight: "clamp" });
    return (
      <AbsoluteFill style={{ pointerEvents: "none" }}>
        <svg width="1080" height="1920" viewBox="0 0 1080 1920">
          <circle cx={468} cy={695} r={r} fill="none" stroke="#10B981" strokeWidth={14} opacity={op} />
        </svg>
      </AbsoluteFill>
    );
  }

  return null;
};

const AnimatedVideoShot: React.FC<{
  shotId: number;
  durationInFrames: number;
  impactLocalFrame?: number;
}> = ({ shotId, durationInFrames, impactLocalFrame }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Clean 6-frame whip-in snap on cuts (shots 2..6); Frame 0 starts exact 1.00 scale for 1:1 thumbnail continuity
  const cutSnap = spring({
    frame: f,
    fps,
    config: { damping: 14, mass: 0.45, stiffness: 230 },
  });
  let scale = shotId === 1 ? 1.0 : interpolate(cutSnap, [0, 1], [1.11, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const whipX = shotId > 1 ? interpolate(cutSnap, [0, 1], [shotId % 2 === 0 ? 48 : -48, 0]) : 0;

  let offsetY = 0;
  let flashOpacity = shotId > 1 && f < 4 ? interpolate(f, [0, 3], [0.20, 0.0]) : 0;

  if (impactLocalFrame != null) {
    const df = f - impactLocalFrame;
    if (df >= 0 && df <= 7) {
      scale *= interpolate(df, [0, 2, 7], [1.0, 1.032, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      offsetY = interpolate(df, [0, 1, 3, 7], [0, 9, -4, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      flashOpacity = Math.max(
        flashOpacity,
        interpolate(df, [0, 1, 5], [0.18, 0.10, 0.0], {
          extrapolateLeft: "clamp",
          extrapolateRight: "clamp",
        })
      );
    }
  }

  return (
    <AbsoluteFill style={{ backgroundColor: "#1B2838", overflow: "hidden" }}>
      <AbsoluteFill
        style={{
          transform: `translate(${whipX}px, ${offsetY}px) scale(${scale})`,
          transformOrigin: "center center",
        }}
      >
        <OffthreadVideo
          src={staticFile(`dedaclips/ep10/shot${shotId}.mp4`)}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
        />
      </AbsoluteFill>
      <ShotVfxAccent shotId={shotId} localFrame={f} durationInFrames={durationInFrames} />
      {flashOpacity > 0.005 && (
        <AbsoluteFill
          style={{
            backgroundColor: "#FFF9E6",
            opacity: flashOpacity,
            pointerEvents: "none",
          }}
        />
      )}
    </AbsoluteFill>
  );
};

export const DedaClipsEp10: React.FC = () => {
  const impactFrames: Record<number, number | undefined> = {
    1: 2,
    2: 68,
    3: 15,
    4: Math.max(10, EP10_SHOTS[3].durationFrames - 50),
    5: Math.max(20, EP10_SHOTS[4].durationFrames - 34),
    6: Math.max(10, EP10_SHOTS[5].durationFrames - 32),
  };

  return (
    <AbsoluteFill style={{ backgroundColor: "#1B2838" }}>
      {EP10_SHOTS.map((shot) => (
        <Sequence
          key={shot.shot_id}
          from={shot.startFrame}
          durationInFrames={shot.durationFrames}
        >
          <AnimatedVideoShot
            shotId={shot.shot_id}
            durationInFrames={shot.durationFrames}
            impactLocalFrame={impactFrames[shot.shot_id]}
          />
        </Sequence>
      ))}

      <DedaPopCaptions captions={EP10_CAPTIONS} />
      <Audio src={staticFile("dedaclips/ep10/ep10_master_audio.wav")} />
    </AbsoluteFill>
  );
};
