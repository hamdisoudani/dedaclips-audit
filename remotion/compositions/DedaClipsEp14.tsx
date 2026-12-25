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
  EP14_CAPTIONS,
  EP14_CUES,
  EP14_FPS,
  EP14_SHOTS,
  type Ep14Shot,
} from "../data/ep14Data";
import type { Caption } from "../types/timeline";

interface CaptionPage {
  startMs: number;
  endMs: number;
  shotEndMs: number;
  tokens: Caption[];
}

function findShotForMs(ms: number, shots: Ep14Shot[]): Ep14Shot {
  for (const s of shots) {
    if (ms >= Math.round(s.startSec * 1000) && ms < Math.round(s.endSec * 1000)) {
      return s;
    }
  }
  return shots[shots.length - 1];
}

function buildSmartPhrasePages(
  captions: Caption[],
  shots: Ep14Shot[],
  maxCharsPerPage = 21,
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
        combinedLen <= 23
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
        combinedLen <= 23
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

const CalloutPill: React.FC<{
  label: string;
  accent: string;
  top: number;
  left?: number;
  right?: number;
  align?: "left" | "center" | "right";
  opacity?: number;
}> = ({ label, accent, top, left, right, align = "center", opacity = 1 }) => {
  return (
    <div
      style={{
        position: "absolute",
        top,
        left: left !== undefined ? left : align === "center" ? 72 : undefined,
        right: right !== undefined ? right : align === "center" ? 72 : undefined,
        display: "flex",
        justifyContent: align === "left" ? "flex-start" : align === "right" ? "flex-end" : "center",
        opacity,
        pointerEvents: "none",
      }}
    >
      <div
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: 10,
          padding: "10px 20px",
          borderRadius: 10,
          backgroundColor: "rgba(9, 13, 20, 0.84)",
          border: `2.5px solid ${accent}`,
          boxShadow: `0 6px 20px rgba(0, 0, 0, 0.55)`,
        }}
      >
        <span
          style={{
            width: 10,
            height: 10,
            borderRadius: "50%",
            backgroundColor: accent,
            display: "inline-block",
          }}
        />
        <span
          style={{
            fontFamily: "'Segoe UI', 'Inter', 'Arial', sans-serif",
            fontWeight: 800,
            fontSize: 27,
            letterSpacing: "0.06em",
            color: "#F8FAFC",
          }}
        >
          {label}
        </span>
      </div>
    </div>
  );
};

const VectorCallouts: React.FC<{ shot: Ep14Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const fade = (start: number, end: number) => {
    if (frame < start || frame > end) return 0;
    const fi = interpolate(frame, [start, start + 5], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    const fo = interpolate(frame, [end - 5, end], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
    return Math.min(fi, fo);
  };

  if (shot.shot_id === 1) {
    const opA = fade(4, 48);
    const opB = fade(52, 95);
    return (
      <>
        {opA > 0.02 && (
          <>
            <CalloutPill label="SOOT-BLACK" accent="#FF6A1A" top={220} left={64} align="left" opacity={opA} />
            <CalloutPill label="SPOTLESS" accent="#60CFFF" top={220} right={64} align="right" opacity={opA} />
          </>
        )}
        {opB > 0.02 && <CalloutPill label="0.0 MM CARBON" accent="#60CFFF" top={230} opacity={opB} />}
      </>
    );
  }

  if (shot.shot_id === 2) {
    const opA = fade(8, 76);
    const opB = fade(130, shot.durationFrames - 4);
    return (
      <>
        {opA > 0.02 && (
          <>
            <CalloutPill label="-2°C COLD START" accent="#7DD3FC" top={210} left={64} align="left" opacity={opA} />
            <CalloutPill label="ZERO STEAM" accent="#94A3B8" top={210} right={64} align="right" opacity={opA} />
          </>
        )}
        {opB > 0.02 && <CalloutPill label="FAKE PLASTIC TIP? ✕" accent="#FF4D4D" top={220} opacity={opB} />}
      </>
    );
  }

  if (shot.shot_id === 3) {
    const op = fade(46, 90);
    return op > 0.02 ? <CalloutPill label="MOTORIZED BUTTERFLY FLAP" accent="#FFD83B" top={220} opacity={op} /> : null;
  }

  if (shot.shot_id === 4) {
    const opA = fade(8, 78);
    const opB = fade(86, 158);
    return (
      <>
        {opA > 0.02 && <CalloutPill label="GOVT MIC TEST: 31 MPH · 7.5M" accent="#34D399" top={215} opacity={opA} />}
        {opB > 0.02 && <CalloutPill label="ECU SPEED MAP → VALVE MOTOR" accent="#00E5FF" top={215} opacity={opB} />}
      </>
    );
  }

  if (shot.shot_id === 5) {
    const slamF = EP14_CUES.slamShutShot5LocalFrame;
    const blastF = EP14_CUES.blastOpenShot5LocalFrame;
    const opA = fade(Math.max(4, slamF - 8), blastF - 3);
    const opB = fade(blastF, shot.durationFrames - 3);
    return (
      <>
        {opA > 0.02 && <CalloutPill label="31 MPH: FLAP SHUT · 68 dB" accent="#38BDF8" top={215} opacity={opA} />}
        {opB > 0.02 && <CalloutPill label="WIDE OPEN · 102 dB" accent="#FF5A14" top={215} opacity={opB} />}
      </>
    );
  }

  if (shot.shot_id === 6) {
    const opA = fade(8, 64);
    const opB = fade(70, 128);
    const opC = fade(135, 174); // Clears before 175 so final frames whip seamlessly into f=0!
    return (
      <>
        {opA > 0.02 && <CalloutPill label="TRUNK FUSE 203 (VALVE POWER)" accent="#F59E0B" top={215} opacity={opA} />}
        {opB > 0.02 && <CalloutPill label="1. SPORT (OPEN)  →  2. PULL FUSE ($0)" accent="#00E5FF" top={215} opacity={opB} />}
        {opC > 0.02 && <CalloutPill label="$0.00 MOD — FROZEN OPEN" accent="#FF5A14" top={215} opacity={opC} />}
      </>
    );
  }

  return null;
};

const ShotLayer: React.FC<{ shot: Ep14Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const dur = shot.durationFrames;
  const isFirst = shot.shot_id === 1;
  const isLast = shot.shot_id === 6;

  // Frame 0 of Shot 1 is strictly 1.0000x / 0px / 0 blur
  const inT = isFirst
    ? 1
    : interpolate(frame, [0, 5], [0, 1], {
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
  if (!isFirst) {
    inScale = interpolate(inT, [0, 1], [1.09, 1.0]);
    if (shot.shot_id === 3 || shot.shot_id === 4) {
      inShiftX = interpolate(inT, [0, 1], [32, 0]);
      inBlur = Math.abs(inShiftX) > 6 ? 1.5 : 0;
    }
  }

  const outScale = isLast ? 1.0 : interpolate(outT, [0, 1], [1.0, 1.05]);

  let accentScale = 1.0;
  let flashColor = "";
  let flashAlpha = 0.0;
  let shakeX = 0;
  let shakeY = 0;

  if (shot.shot_id === 5) {
    const slamF = EP14_CUES.slamShutShot5LocalFrame - 1;
    const blastF = EP14_CUES.blastOpenShot5LocalFrame - 1;
    if (frame >= slamF && frame <= slamF + 6) {
      accentScale = interpolate(frame, [slamF, slamF + 2, slamF + 6], [1.0, 1.03, 1.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
    }
    if (frame >= blastF - 1 && frame <= blastF + 5) {
      flashAlpha = interpolate(frame, [blastF - 1, blastF, blastF + 5], [0.0, 0.28, 0.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      flashColor = `rgba(255, 90, 20, ${flashAlpha.toFixed(3)})`;
    }
    if (frame >= blastF && frame <= blastF + 9) {
      const decay = interpolate(frame, [blastF, blastF + 9], [1.0, 0.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      accentScale = 1.035;
      shakeX = Math.sin((frame - blastF) * 2.8) * 8 * decay;
      shakeY = Math.cos((frame - blastF) * 3.4) * 6 * decay;
    }
  }

  if (shot.shot_id === 6) {
    const fuseF = EP14_CUES.fusePullShot6LocalFrame - 1;
    if (frame >= fuseF && frame <= fuseF + 4) {
      flashAlpha = interpolate(frame, [fuseF, fuseF + 1, fuseF + 4], [0.0, 0.24, 0.0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      });
      flashColor = `rgba(0, 229, 255, ${flashAlpha.toFixed(3)})`;
    }
  }

  const finalScale = inScale * outScale * accentScale;
  const totalShiftX = inShiftX + shakeX;

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#0B0E14" }}>
      <AbsoluteFill
        style={{
          transform: `translate(${totalShiftX.toFixed(2)}px, ${shakeY.toFixed(2)}px) scale(${finalScale.toFixed(4)})`,
          transformOrigin: "50% 50%",
          filter: inBlur > 0.05 ? `blur(${inBlur.toFixed(2)}px)` : undefined,
        }}
      >
        <OffthreadVideo
          src={staticFile(`dedaclips/ep14/shot${shot.shot_id}.mp4`)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      <VectorCallouts shot={shot} />
      {flashAlpha > 0.005 && (
        <AbsoluteFill
          style={{
            background: `radial-gradient(circle at 50% 50%, ${flashColor} 0%, transparent 70%)`,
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

  const pages = useMemo(() => buildSmartPhrasePages(EP14_CAPTIONS, EP14_SHOTS, 21, 3), []);

  const activePage = pages.find((p, idx) => {
    const displayEndMs = Math.min(p.endMs + 130, p.shotEndMs - 1);
    return (
      currentMs >= p.startMs &&
      currentMs <= displayEndMs &&
      (idx + 1 >= pages.length || currentMs < pages[idx + 1].startMs)
    );
  });

  if (!activePage) return null;

  const totalChars = activePage.tokens.map((t) => t.text.trim()).join(" ").length;
  const fontSize = totalChars <= 14 ? 64 : totalChars <= 21 ? 56 : 50;

  return (
    <div
      style={{
        position: "absolute",
        left: 96,
        right: 96,
        top: 1270,
        display: "flex",
        flexWrap: "wrap",
        justifyContent: "center",
        alignItems: "center",
        gap: "8px 20px",
        textAlign: "center",
        pointerEvents: "none",
      }}
    >
      {activePage.tokens.map((tok, i) => {
        const isActive = currentMs >= tok.startMs && currentMs <= tok.endMs + 55;
        const word = tok.text.trim();
        return (
          <span
            key={`${tok.startMs}-${i}`}
            style={{
              fontFamily: "'Montserrat', 'Segoe UI', 'Arial Black', sans-serif",
              fontWeight: 900,
              fontSize,
              lineHeight: 1.12,
              letterSpacing: "0.01em",
              color: isActive ? "#FFD83B" : "#FFFFFF",
              paintOrder: "stroke fill",
              WebkitTextStroke: "11px #090D14",
              textShadow: "0 5px 0 #090D14, 0 10px 22px rgba(0, 0, 0, 0.82)",
              transform: isActive ? "scale(1.04)" : "scale(1.0)",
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

export const DedaClipsEp14: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#0B0E14" }}>
      <Audio src={staticFile("dedaclips/ep14/ep14_master_audio.wav")} />
      {EP14_SHOTS.map((shot) => (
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

export { EP14_FPS };
