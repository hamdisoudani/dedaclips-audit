import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  EP17_FPS,
  EP17_SHOTS,
  EP17_TOTAL_FRAMES,
  EP17_WORDS,
  type Ep17Shot,
  type Ep17Word,
} from "../data/ep17Data";

interface CaptionPage {
  startMs: number;
  endMs: number;
  shotId: number;
  tokens: Ep17Word[];
}

const pad4 = (n: number) => String(n).padStart(4, "0");

const beatFramePath = (shotId: number, localFrame0Based: number, maxFrames: number) => {
  const b = String(shotId).padStart(2, "0");
  const idx = Math.min(maxFrames, Math.max(1, localFrame0Based + 1));
  return staticFile(`dedaclips/ep17/renders/beat${b}/f_${pad4(idx)}.png`);
};

function buildPages(words: Ep17Word[], maxChars = 19, maxWords = 3): CaptionPage[] {
  const pages: CaptionPage[] = [];
  let bucket: Ep17Word[] = [];
  let chars = 0;

  const flush = () => {
    if (!bucket.length) return;
    pages.push({
      startMs: bucket[0].startMs,
      endMs: bucket[bucket.length - 1].endMs,
      shotId: bucket[0].shotId,
      tokens: bucket,
    });
    bucket = [];
    chars = 0;
  };

  for (const w of words) {
    const clean = w.text.trim();
    if (!clean) continue;
    const prev = bucket[bucket.length - 1];
    const crossShot = prev ? prev.shotId !== w.shotId : false;
    const endsSent = prev ? /[.!?:—]$/.test(prev.text.trim()) : false;
    const nextChars = chars + clean.length + (bucket.length ? 1 : 0);

    if (
      bucket.length > 0 &&
      (crossShot || endsSent || bucket.length >= maxWords || nextChars > maxChars)
    ) {
      flush();
    }
    bucket.push(w);
    chars += clean.length + (bucket.length > 1 ? 1 : 0);
  }
  flush();
  return pages;
}

/** Bare 2D vector pointer line + uppercase label (ZERO dark rounded CalloutPill boxes!). */
const BareVectorStat: React.FC<{
  label: string;
  sublabel?: string;
  accent: string;
  x?: number;
  y?: number;
  opacity: number;
  lineTo?: { x: number; y: number };
}> = ({ label, sublabel, accent, x = 84, y = 265, opacity, lineTo }) => {
  if (opacity <= 0.01) return null;
  return (
    <div style={{ position: "absolute", inset: 0, pointerEvents: "none", opacity }}>
      {lineTo && (
        <svg width={1080} height={1920} viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0 }}>
          <line
            x1={x + 24}
            y1={y + 82}
            x2={lineTo.x}
            y2={lineTo.y}
            stroke={accent}
            strokeWidth={4}
            strokeDasharray="10 8"
          />
          <circle cx={lineTo.x} cy={lineTo.y} r={10} fill={accent} stroke="#090D14" strokeWidth={4} />
        </svg>
      )}
      <div
        style={{
          position: "absolute",
          left: x,
          top: y,
          borderLeft: `6px solid ${accent}`,
          paddingLeft: 18,
        }}
      >
        <div
          style={{
            fontFamily: "'Arial Black', 'Segoe UI Black', 'Impact', sans-serif",
            fontWeight: 900,
            fontSize: 54,
            lineHeight: 0.96,
            letterSpacing: "0.02em",
            color: accent,
            paintOrder: "stroke fill",
            WebkitTextStroke: "8px #090D14",
            textShadow: "0 4px 16px rgba(0,0,0,0.65)",
          }}
        >
          {label}
        </div>
        {sublabel && (
          <div
            style={{
              marginTop: 4,
              fontFamily: "'Arial Black', 'Segoe UI Black', sans-serif",
              fontWeight: 900,
              fontSize: 28,
              letterSpacing: "0.06em",
              color: "#FFFFFF",
              paintOrder: "stroke fill",
              WebkitTextStroke: "5px #090D14",
              textShadow: "0 3px 12px rgba(0,0,0,0.7)",
            }}
          >
            {sublabel}
          </div>
        )}
      </div>
    </div>
  );
};

const BeatScene: React.FC<{ shot: Ep17Shot }> = ({ shot }) => {
  const frame = useCurrentFrame();
  const isVerstappenClip = shot.shot_id === 8;

  const overlayOp = useMemo(
    () =>
      interpolate(
        frame,
        [6, 14, Math.max(15, shot.durationFrames - 10), shot.durationFrames],
        [0, 1, 1, 0],
        { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
      ),
    [frame, shot.durationFrames]
  );

  let accentOverlay: React.ReactNode = null;
  if (shot.shot_id === 2) {
    accentOverlay = (
      <BareVectorStat
        label="100 KG/HR"
        sublabel="FIA MAX FUEL FLOW LIMIT"
        accent="#22FF88"
        x={76}
        y={255}
        opacity={overlayOp}
      />
    );
  } else if (shot.shot_id === 3) {
    accentOverlay = (
      <BareVectorStat
        label="+50 HP"
        sublabel="STRAIGHT-LINE SURGE"
        accent="#FF4D2E"
        x={76}
        y={255}
        opacity={overlayOp}
      />
    );
  } else if (shot.shot_id === 4) {
    accentOverlay = (
      <BareVectorStat
        label="100% LEGAL"
        sublabel="LIVE TELEMETRY READING"
        accent="#22FF88"
        x={76}
        y={255}
        opacity={overlayOp}
      />
    );
  } else if (shot.shot_id === 5) {
    accentOverlay = (
      <BareVectorStat
        label="2,200 HZ"
        sublabel="SENTRONICS STROBE CHECK"
        accent="#00E5FF"
        x={76}
        y={255}
        opacity={overlayOp}
      />
    );
  } else if (shot.shot_id === 6) {
    accentOverlay = (
      <BareVectorStat
        label="FUEL SPIKES"
        sublabel="BETWEEN SENSOR BLINKS"
        accent="#FF6A1A"
        x={76}
        y={255}
        opacity={overlayOp}
      />
    );
  } else if (shot.shot_id === 7) {
    accentOverlay = (
      <BareVectorStat
        label="FIA TD/035"
        sublabel="AUSTIN GP 2019 CRACKDOWN"
        accent="#FFD83B"
        x={76}
        y={255}
        opacity={overlayOp}
      />
    );
  } else if (shot.shot_id === 8) {
    accentOverlay = (
      <BareVectorStat
        label="MAX VERSTAPPEN"
        sublabel="AUSTIN GP · NOV 2019"
        accent="#FFD83B"
        x={76}
        y={470}
        opacity={overlayOp}
      />
    );
  } else if (shot.shot_id === 9) {
    accentOverlay = (
      <BareVectorStat
        label="2ND SENSOR"
        sublabel="FEB 2020 SECRET DEAL"
        accent="#FFD83B"
        x={76}
        y={255}
        opacity={overlayOp}
      />
    );
  }

  return (
    <AbsoluteFill style={{ overflow: "hidden", backgroundColor: "#3A404B" }}>
      {isVerstappenClip ? (
        <OffthreadVideo
          src={staticFile("dedaclips/ep17/verstappen_austin_2019.mp4")}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      ) : (
        <Img
          src={beatFramePath(shot.shot_id, frame, shot.durationFrames)}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      )}
      {accentOverlay}
    </AbsoluteFill>
  );
};

const CaptionsOverlay: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const currentMs = (frame / fps) * 1000;

  const pages = useMemo(() => buildPages(EP17_WORDS, 19, 3), []);

  const activePage = useMemo(
    () =>
      pages.find(
        (p, idx) =>
          currentMs >= p.startMs &&
          currentMs <= p.endMs + 140 &&
          (idx + 1 >= pages.length || currentMs < pages[idx + 1].startMs)
      ) ?? null,
    [pages, currentMs]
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

export const DedaClipsEp17: React.FC = () => {
  const frame = useCurrentFrame();
  const isClosingStamp = frame >= EP17_TOTAL_FRAMES - 16;

  return (
    <AbsoluteFill style={{ backgroundColor: "#3A404B" }}>
      <Audio src={staticFile("dedaclips/ep17/ep17_master_audio.wav")} />
      {EP17_SHOTS.map((shot) => (
        <Sequence
          key={shot.shot_id}
          from={shot.startFrame}
          durationInFrames={shot.durationFrames}
        >
          <BeatScene shot={shot} />
        </Sequence>
      ))}
      <CaptionsOverlay />
      {isClosingStamp && (
        <div
          style={{
            position: "absolute",
            right: 52,
            top: 90,
            display: "flex",
            alignItems: "center",
            gap: 10,
            pointerEvents: "none",
          }}
        >
          <span
            style={{
              fontFamily: "'Arial Black', sans-serif",
              fontSize: 30,
              fontWeight: 900,
              color: "#FFFFFF",
              paintOrder: "stroke fill",
              WebkitTextStroke: "6px #090D14",
              letterSpacing: 1.5,
            }}
          >
            DEDA
          </span>
          <span
            style={{
              backgroundColor: "#E10600",
              color: "#FFFFFF",
              fontFamily: "'Arial Black', sans-serif",
              fontSize: 20,
              fontWeight: 900,
              padding: "4px 10px",
              borderRadius: 6,
            }}
          >
            F1
          </span>
          <span
            style={{
              fontFamily: "'Arial Black', sans-serif",
              fontSize: 30,
              fontWeight: 900,
              color: "#FFFFFF",
              paintOrder: "stroke fill",
              WebkitTextStroke: "6px #090D14",
              letterSpacing: 1.5,
            }}
          >
            CLIPS
          </span>
        </div>
      )}
    </AbsoluteFill>
  );
};

export const EP17_COMP_META = {
  id: "DedaClipsEp17",
  fps: EP17_FPS,
  durationInFrames: EP17_TOTAL_FRAMES,
  width: 1080,
  height: 1920,
};
