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
  EP20_CAPTIONS,
  EP20_SHOTS,
  type Ep20Caption,
  type Ep20Shot,
} from "../data/ep20Data";

interface CaptionPage {
  startMs: number;
  endMs: number;
  speaker: "RIVAL" | "MERC" | "HOST";
  tokens: Ep20Caption[];
}

function findShot(ms: number): Ep20Shot {
  for (const s of EP20_SHOTS) {
    if (ms >= Math.round(s.startSec * 1000) && ms < Math.round(s.endSec * 1000)) {
      return s;
    }
  }
  return EP20_SHOTS[EP20_SHOTS.length - 1];
}

function buildPages(captions: Ep20Caption[]): CaptionPage[] {
  const pages: CaptionPage[] = [];
  let bucket: Ep20Caption[] = [];
  let chars = 0;

  const flush = () => {
    if (!bucket.length) return;
    pages.push({
      startMs: bucket[0].startMs,
      endMs: bucket[bucket.length - 1].endMs,
      speaker: bucket[0].speaker,
      tokens: bucket,
    });
    bucket = [];
    chars = 0;
  };

  for (const tok of captions) {
    const clean = tok.text.trim();
    if (!clean) continue;
    const prev = bucket[bucket.length - 1];
    const speakerChanged = prev && prev.speaker !== tok.speaker;
    const shotChanged = prev && findShot(prev.startMs).shot_id !== findShot(tok.startMs).shot_id;
    const endsSent = prev && /[.!?—:]$/.test(prev.text.trim());
    const gap = prev ? tok.startMs - prev.endMs : 0;
    const nextChars = chars + clean.length + (bucket.length > 0 ? 1 : 0);

    if (bucket.length > 0 && (speakerChanged || shotChanged || endsSent || gap > 280 || bucket.length >= 3 || nextChars > 20)) {
      flush();
    }
    bucket.push(tok);
    chars += clean.length + (bucket.length > 1 ? 1 : 0);
  }
  flush();
  return pages;
}

const SPEAKER_COLOR: Record<"RIVAL" | "MERC" | "HOST", string> = {
  RIVAL: "#FF4D4D",
  MERC: "#00E5C3",
  HOST: "#FFD83B",
};

const BeatOverlays: React.FC<{ shot: Ep20Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const fadeIn = interpolate(frame, [0, 8], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const fadeOut = interpolate(frame, [shot.durationFrames - 8, shot.durationFrames], [1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const op = Math.min(fadeIn, fadeOut);

  const labelStyle: React.CSSProperties = {
    fontFamily: "'Arial Black', 'Segoe UI Black', 'Impact', sans-serif",
    fontWeight: 900,
    paintOrder: "stroke fill",
    WebkitTextStroke: "10px #090D14",
    textShadow: "0 5px 0 #090D14",
    letterSpacing: "0.03em",
    whiteSpace: "nowrap",
  };

  if (shot.shot_id === 1) {
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: fadeIn }}>
        {/* Crisp split COLD vs HOT camp labels right above pistons */}
        <div style={{ position: "absolute", top: 585, left: 68, ...labelStyle, fontSize: 38, color: "#18C8FF" }}>
          COLD · 16:1 LEGAL
        </div>
        <div style={{ position: "absolute", top: 585, right: 68, ...labelStyle, fontSize: 38, color: "#FF4D4D" }}>
          HOT · EXPANDED?
        </div>
      </AbsoluteFill>
    );
  }

  if (shot.shot_id === 5) {
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op, alignItems: "center" }}>
        <div style={{ position: "absolute", top: 245, ...labelStyle, fontSize: 48, color: "#FF5238" }}>
          JUNE 1 · 130°C HOT TEST
        </div>
      </AbsoluteFill>
    );
  }

  if (shot.shot_id === 6) {
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: op, alignItems: "center" }}>
        <div style={{ position: "absolute", top: 245, ...labelStyle, fontSize: 46, color: "#00E5C3" }}>
          2026 CHAMPION · ANTONELLI
        </div>
      </AbsoluteFill>
    );
  }

  if (shot.shot_id === 7) {
    const pop = interpolate(frame, [0, 10], [0.88, 1.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
      easing: Easing.out(Easing.back(1.6)),
    });
    return (
      <AbsoluteFill style={{ pointerEvents: "none", opacity: fadeIn, alignItems: "center" }}>
        <div
          style={{
            position: "absolute",
            top: 235,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 28,
            transform: `scale(${pop.toFixed(3)})`,
          }}
        >
          <span style={{ ...labelStyle, fontSize: 66, color: "#FF4D4D", WebkitTextStroke: "13px #090D14" }}>
            TAINTED
          </span>
          <span style={{ ...labelStyle, fontSize: 40, color: "#FFFFFF", WebkitTextStroke: "9px #090D14" }}>
            VS
          </span>
          <span style={{ ...labelStyle, fontSize: 66, color: "#00E5C3", WebkitTextStroke: "13px #090D14" }}>
            JUST SLOW
          </span>
        </div>
      </AbsoluteFill>
    );
  }

  return null;
};

const BeatLayer: React.FC<{ shot: Ep20Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const isFirst = shot.shot_id === 1;
  const whip = isFirst
    ? 1
    : interpolate(frame, [0, 5], [0, 1], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
        easing: Easing.out(Easing.cubic),
      });
  const scale = isFirst ? 1.0 : interpolate(whip, [0, 1], [1.05, 1.0]);
  const shiftX = isFirst ? 0 : interpolate(whip, [0, 1], [shot.shot_id % 2 === 0 ? 22 : -22, 0]);

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#0E131B" }}>
      <AbsoluteFill
        style={{
          transform: `translateX(${shiftX.toFixed(2)}px) scale(${scale.toFixed(4)})`,
          transformOrigin: "50% 50%",
        }}
      >
        <OffthreadVideo
          src={staticFile(`dedaclips/ep20/shot${shot.shot_id}.mp4`)}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>
      <BeatOverlays shot={shot} />
    </AbsoluteFill>
  );
};

const CaptionsOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentMs = (frame / fps) * 1000;
  const pages = useMemo(() => buildPages(EP20_CAPTIONS), []);

  const active = pages.find(
    (p, idx) =>
      currentMs >= p.startMs &&
      currentMs <= p.endMs + 220 &&
      (idx + 1 >= pages.length || currentMs < pages[idx + 1].startMs),
  );
  if (!active) return null;

  const spk = active.speaker;
  const accent = SPEAKER_COLOR[spk];
  const spkLabel = spk === "RIVAL" ? "RIVAL ENGINEER" : spk === "MERC" ? "MERCEDES" : null;
  const totalChars = active.tokens.map((t) => t.text.trim()).join(" ").length;
  const fontSize = totalChars <= 13 ? 64 : totalChars <= 18 ? 56 : 48;

  return (
    <div
      style={{
        position: "absolute",
        left: 80,
        right: 80,
        top: 1265,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        gap: 12,
        pointerEvents: "none",
      }}
    >
      {spkLabel && (
        <div
          style={{
            fontFamily: "'Arial Black', 'Segoe UI Black', 'Impact', sans-serif",
            fontWeight: 900,
            fontSize: 26,
            letterSpacing: "0.08em",
            color: accent,
            paintOrder: "stroke fill",
            WebkitTextStroke: "7px #090D14",
            textShadow: "0 3px 0 #090D14",
          }}
        >
          {spkLabel}
        </div>
      )}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          columnGap: 28,
          rowGap: 10,
          textAlign: "center",
        }}
      >
        {active.tokens.map((tok, i) => {
          const isActive = currentMs >= tok.startMs && currentMs <= tok.endMs + 60;
          return (
            <span
              key={`${tok.startMs}-${i}`}
              style={{
                fontFamily: "'Arial Black', 'Segoe UI Black', 'Impact', sans-serif",
                fontWeight: 900,
                fontSize,
                lineHeight: 1.14,
                letterSpacing: "0.02em",
                color: isActive ? accent : "#FFFFFF",
                paintOrder: "stroke fill",
                WebkitTextStroke: "11px #090D14",
                textShadow: "0 5px 0 #090D14, 0 10px 20px rgba(0, 0, 0, 0.78)",
                transform: isActive ? "scale(1.03)" : "scale(1.0)",
                display: "inline-block",
                padding: "0 5px",
                whiteSpace: "nowrap",
              }}
            >
              {tok.text.trim().toUpperCase()}
            </span>
          );
        })}
      </div>
    </div>
  );
};

export const DedaClipsEp20: React.FC = () => {
  return (
    <AbsoluteFill style={{ backgroundColor: "#0E131B" }}>
      <Audio src={staticFile("dedaclips/ep20/ep20_master_audio.wav")} />
      {EP20_SHOTS.map((shot) => (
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
