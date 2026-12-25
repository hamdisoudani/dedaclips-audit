import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import {
  EP18_CAPTIONS,
  EP18_FPS,
  EP18_SHOTS,
  type Ep18Shot,
} from "../data/ep18Data";
import type { Caption } from "../types/timeline";

interface CaptionPage {
  startMs: number;
  endMs: number;
  shotId: number;
  tokens: Caption[];
}

function findShot(frame: number): Ep18Shot {
  for (const s of EP18_SHOTS) {
    if (frame >= s.startFrame && frame < s.endFrame) return s;
  }
  return EP18_SHOTS[EP18_SHOTS.length - 1];
}

function buildPages(captions: Caption[]): CaptionPage[] {
  const pages: CaptionPage[] = [];
  let bucket: Caption[] = [];
  let chars = 0;

  const shotOfMs = (ms: number) => {
    const f = Math.round((ms / 1000) * EP18_FPS);
    return findShot(f).shot_id;
  };

  const flush = () => {
    if (!bucket.length) return;
    pages.push({
      startMs: bucket[0].startMs,
      endMs: bucket[bucket.length - 1].endMs,
      shotId: shotOfMs(bucket[0].startMs),
      tokens: bucket,
    });
    bucket = [];
    chars = 0;
  };

  for (const tok of captions) {
    const w = tok.text.trim();
    if (!w) continue;
    const prev = bucket[bucket.length - 1];
    const crossShot = prev ? shotOfMs(tok.startMs) !== shotOfMs(prev.startMs) : false;
    const endSent = prev ? /[.!?—:]$/.test(prev.text.trim()) : false;
    const nextChars = chars + w.length + (bucket.length ? 1 : 0);
    if (bucket.length > 0 && (crossShot || endSent || bucket.length >= 3 || nextChars > 19)) {
      flush();
    }
    bucket.push(tok);
    chars += w.length + (bucket.length > 1 ? 1 : 0);
  }
  flush();
  return pages;
}

/** Crisp minimal 2D vector pointer/stat label — ZERO dark rounded HUD pill boxes! */
const VectorLabel: React.FC<{
  title: string;
  sub?: string;
  color: string;
  top: number;
  left?: number;
  align?: "left" | "right";
  localFrame: number;
}> = ({ title, sub, color, top, left = 64, align = "left", localFrame }) => {
  const op = interpolate(localFrame, [2, 10], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const tx = interpolate(localFrame, [2, 12], [align === "left" ? -18 : 18, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return (
    <div
      style={{
        position: "absolute",
        top,
        [align]: left,
        opacity: op,
        transform: `translateX(${tx}px)`,
        display: "flex",
        flexDirection: "column",
        alignItems: align === "left" ? "flex-start" : "flex-end",
        borderLeft: align === "left" ? `6px solid ${color}` : undefined,
        borderRight: align === "right" ? `6px solid ${color}` : undefined,
        paddingLeft: align === "left" ? 18 : 0,
        paddingRight: align === "right" ? 18 : 0,
      }}
    >
      <div
        style={{
          fontFamily: "'Arial Black', Impact, sans-serif",
          fontSize: 48,
          lineHeight: 1.0,
          letterSpacing: "0.02em",
          color,
          WebkitTextStroke: "2px rgba(10,14,20,0.85)",
          textShadow: "0 4px 16px rgba(0,0,0,0.35)",
          textTransform: "uppercase",
        }}
      >
        {title}
      </div>
      {sub && (
        <div
          style={{
            fontFamily: "Arial, sans-serif",
            fontWeight: 800,
            fontSize: 24,
            letterSpacing: "0.06em",
            color: "#FFFFFF",
            marginTop: 6,
            textShadow: "0 2px 10px rgba(0,0,0,0.75)",
            textTransform: "uppercase",
          }}
        >
          {sub}
        </div>
      )}
    </div>
  );
};

export const DedaClipsEp18: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const ms = (frame / fps) * 1000;
  const shot = findShot(frame);
  const localF = frame - shot.startFrame;

  const pages = useMemo(() => buildPages(EP18_CAPTIONS), []);
  const activePage = pages.find((p) => ms >= p.startMs - 30 && ms <= p.endMs + 220) || null;

  // Frame path inside public/ep18/frames/f_XXXX.png
  const frameStr = String(frame).padStart(4, "0");
  const imgSrc = staticFile(`ep18/frames/f_${frameStr}.png`);

  // Tiny subtle pop-punch scale on Beat 1 (first 4 frames) for extra scroll-stop energy
  const hookZoom = shot.shot_id === 1 ? interpolate(frame, [0, 50], [1.0, 1.04], { extrapolateRight: "clamp" }) : 1.0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#DFE5EE", overflow: "hidden" }}>
      <Img
        src={imgSrc}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${hookZoom})`,
          filter: "contrast(1.26) saturate(1.20) brightness(0.95)",
        }}
      />

      {/* Clean minimal vector labels (NO dark rounded CalloutPill boxes!) */}
      {shot.shot_id === 2 && (
        <VectorLabel title="12V POWER" sub="FLUSH HANDLE + BUTTON" color="#00D4FF" top={150} localFrame={localF} />
      )}
      {shot.shot_id === 3 && localF >= 14 && (
        <VectorLabel title="POWER DEAD" sub="NO MECHANICAL LINK" color="#FF3B30" top={150} localFrame={localF - 14} />
      )}
      {shot.shot_id === 4 && (
        <VectorLabel title="FRONT DOOR" sub="VISIBLE MANUAL LEVER" color="#18E068" top={150} localFrame={localF} />
      )}
      {shot.shot_id === 5 && (
        <VectorLabel title="REAR DOOR" sub="BURIED UNDER RUBBER MAT" color="#FF7A00" top={150} localFrame={localF} />
      )}
      {shot.shot_id === 6 && (
        <VectorLabel title="2.98M TESLAS" sub="AUG 2026 RECORD RECALL" color="#FF3B30" top={150} localFrame={localF} />
      )}
      {shot.shot_id === 7 && (
        <VectorLabel title="RECALL FIX" sub="STICKERS + AUTO WINDOW" color="#FFD400" top={150} localFrame={localF} />
      )}
      {shot.shot_id === 8 && (
        <VectorLabel title="JAN 1, 2027" sub="CHINA BAN · GB 48001-2026" color="#FF2D2D" top={145} localFrame={localF} />
      )}

      {/* Subtle brand watermark top-right on final beat only (0 subs fix without clutter!) */}
      {shot.shot_id === 9 && (
        <div
          style={{
            position: "absolute",
            top: 96,
            right: 54,
            fontFamily: "'Arial Black', Impact, sans-serif",
            fontSize: 28,
            letterSpacing: "0.08em",
            color: "#FFFFFF",
            textShadow: "0 2px 12px rgba(0,0,0,0.65)",
            opacity: interpolate(localF, [6, 18], [0, 0.92], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }),
          }}
        >
          DEDA <span style={{ background: "#E11D2B", padding: "2px 8px", borderRadius: 4 }}>EV</span> CLIPS
        </div>
      )}

      {/* ALL-CAPS Arial Black captions at y=1260 (proven Ep 11/12/15 legibility!) */}
      {activePage && (
        <div
          style={{
            position: "absolute",
            top: 1260,
            left: 48,
            right: 48,
            display: "flex",
            justifyContent: "center",
            alignItems: "center",
            flexWrap: "wrap",
            gap: "0 16px",
          }}
        >
          {activePage.tokens.map((tok, idx) => {
            const isActive = ms >= tok.startMs - 30 && ms <= tok.endMs + 90;
            const text = tok.text.trim().toUpperCase();
            const isAccent = /\$40K|BANNED|DEAD|HIDDEN|MAT|2\.98M|THREE|MILLION|JAN|JANUARY|STICKERS|CABLE|EXI/i.test(text);
            return (
              <span
                key={`${idx}-${tok.startMs}`}
                style={{
                  fontFamily: "'Arial Black', Impact, sans-serif",
                  fontSize: 70,
                  lineHeight: 1.05,
                  letterSpacing: "-0.01em",
                  color: isActive || isAccent ? "#FFD400" : "#FFFFFF",
                  WebkitTextStroke: "4px #0A0C10",
                  paintOrder: "stroke fill",
                  textShadow: "0 6px 18px rgba(0,0,0,0.55)",
                  transform: isActive ? "scale(1.06)" : "scale(1.0)",
                  display: "inline-block",
                }}
              >
                {text}
              </span>
            );
          })}
        </div>
      )}

      <Audio src={staticFile("ep18/ep18_master_mix.wav")} />
    </AbsoluteFill>
  );
};
