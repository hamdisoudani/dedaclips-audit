import React from "react";
import { AbsoluteFill, Img, staticFile } from "remotion";
import { loadFont as loadAnton } from "@remotion/google-fonts/Anton";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";

const { fontFamily: antonFamily } = loadAnton("normal", {
  weights: ["400"],
  subsets: ["latin"],
});

const { fontFamily: interFamily } = loadInter("normal", {
  weights: ["700", "800", "900"],
  subsets: ["latin"],
});

// Exact measured pixel center of glowing cyan Sensor #1 in thumb_raw_cycles.png:
const SENSOR_X = 637;
const SENSOR_Y = 992;

// Lower-left X-ray loupe sitting over clean studio floor shadow:
const LOUPE_SIZE = 320;
const LOUPE_LEFT = 72;
const LOUPE_BOTTOM = 135;
const LOUPE_CX = LOUPE_LEFT + LOUPE_SIZE / 2; // 232
const LOUPE_CY = 1920 - LOUPE_BOTTOM - LOUPE_SIZE / 2; // 1625

export const DedaClipsEp17Thumb: React.FC = () => {
  const dx = SENSOR_X - LOUPE_CX;
  const dy = SENSOR_Y - LOUPE_CY;
  const len = Math.hypot(dx, dy);
  const ux = dx / len;
  const uy = dy / len;
  const x1 = LOUPE_CX + ux * (LOUPE_SIZE / 2 + 4);
  const y1 = LOUPE_CY + uy * (LOUPE_SIZE / 2 + 4);
  const x2 = SENSOR_X - ux * 24;
  const y2 = SENSOR_Y - uy * 24;

  return (
    <AbsoluteFill style={{ backgroundColor: "#3A404B", overflow: "hidden" }}>
      {/* Z=1: Full-Color 64-spp Bright Cycles Hero Ferrari + X-Ray Fuel Rail */}
      <AbsoluteFill style={{ zIndex: 1 }}>
        <Img
          src={staticFile("dedaclips/ep17/thumb_raw_cycles.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>

      {/* Subtle top readability vignette for huge white/crimson title */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 540,
          background:
            "linear-gradient(to bottom, rgba(10, 14, 22, 0.52) 0%, rgba(10, 14, 22, 0.0) 100%)",
          zIndex: 2,
          pointerEvents: "none",
        }}
      />

      {/* Z=3: Bold Stacked 2-Line Title Safe Inside x=18%..82%, y=9%..26% */}
      <div
        style={{
          position: "absolute",
          top: 165,
          left: 64,
          right: 64,
          zIndex: 3,
          textAlign: "center",
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            fontFamily: antonFamily,
            fontSize: 138,
            lineHeight: 0.90,
            letterSpacing: -1,
            color: "#FFFFFF",
            paintOrder: "stroke fill",
            WebkitTextStroke: "12px #090D14",
            textShadow: "0 12px 32px rgba(0, 0, 0, 0.72)",
          }}
        >
          FERRARI BEAT
        </div>
        <div
          style={{
            fontFamily: antonFamily,
            fontSize: 144,
            lineHeight: 0.92,
            letterSpacing: -1,
            color: "#FF3524",
            paintOrder: "stroke fill",
            WebkitTextStroke: "12px #090D14",
            textShadow: "0 12px 32px rgba(0, 0, 0, 0.78)",
          }}
        >
          F1&apos;S SENSOR
        </div>
        <div
          style={{
            marginTop: 22,
            display: "inline-block",
            fontFamily: interFamily,
            fontWeight: 900,
            fontSize: 30,
            letterSpacing: 3.5,
            color: "#FFD83B",
            borderBottom: "4px solid #FFD83B",
            paddingBottom: 6,
            textShadow: "0 4px 18px rgba(0, 0, 0, 0.85)",
          }}
        >
          100 KG/HR LIMIT · BYPASSED
        </div>
      </div>

      {/* Z=4: SVG Tactical Leader Line + Target Reticle on Exact Sensor #1 */}
      <svg
        width={1080}
        height={1920}
        viewBox="0 0 1080 1920"
        style={{
          position: "absolute",
          inset: 0,
          zIndex: 4,
          pointerEvents: "none",
        }}
      >
        <line
          x1={x1}
          y1={y1}
          x2={x2}
          y2={y2}
          stroke="#090D14"
          strokeWidth={11}
          strokeLinecap="round"
        />
        <line
          x1={x1}
          y1={y1}
          x2={x2}
          y2={y2}
          stroke="#00E5FF"
          strokeWidth={5}
          strokeDasharray="15 11"
          strokeLinecap="round"
        />
        <circle
          cx={SENSOR_X}
          cy={SENSOR_Y}
          r={24}
          fill="rgba(0, 229, 255, 0.22)"
          stroke="#090D14"
          strokeWidth={8}
        />
        <circle
          cx={SENSOR_X}
          cy={SENSOR_Y}
          r={24}
          fill="none"
          stroke="#00E5FF"
          strokeWidth={4}
        />
        <circle cx={SENSOR_X} cy={SENSOR_Y} r={7} fill="#FFFFFF" />
      </svg>

      {/* Z=5: Magnified Circular X-Ray Loupe Showing Cyan Sensor + Amber Surge */}
      <div
        style={{
          position: "absolute",
          left: LOUPE_LEFT,
          bottom: LOUPE_BOTTOM,
          width: LOUPE_SIZE,
          height: LOUPE_SIZE,
          zIndex: 5,
          borderRadius: "50%",
          border: "6px solid #00E5FF",
          outline: "4px solid #090D14",
          overflow: "hidden",
          boxShadow: "0 24px 60px rgba(0, 0, 0, 0.72)",
          backgroundColor: "#141A24",
        }}
      >
        <Img
          src={staticFile("dedaclips/ep17/thumb_sensor_zoom.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </div>

      {/* Crisp Bare Callout Under Loupe */}
      <div
        style={{
          position: "absolute",
          left: LOUPE_LEFT - 40,
          bottom: LOUPE_BOTTOM - 44,
          width: LOUPE_SIZE + 80,
          zIndex: 6,
          textAlign: "center",
          fontFamily: interFamily,
          fontWeight: 900,
          fontSize: 21,
          letterSpacing: 1.4,
          color: "#00E5FF",
          whiteSpace: "nowrap",
          textShadow: "0 3px 14px rgba(0,0,0,0.95)",
        }}
      >
        2,200 HZ STROBE SENSOR
      </div>

      {/* Bottom-Right Brand Badge */}
      <div
        style={{
          position: "absolute",
          right: 52,
          bottom: 58,
          zIndex: 6,
          display: "flex",
          alignItems: "center",
          gap: 10,
          backgroundColor: "rgba(9, 13, 20, 0.88)",
          border: "2px solid rgba(255,255,255,0.22)",
          padding: "8px 16px",
          borderRadius: 10,
        }}
      >
        <span
          style={{
            fontFamily: antonFamily,
            fontSize: 32,
            color: "#FFFFFF",
            letterSpacing: 1.5,
          }}
        >
          DEDA
        </span>
        <span
          style={{
            backgroundColor: "#E10600",
            color: "#FFFFFF",
            fontFamily: interFamily,
            fontWeight: 900,
            fontSize: 18,
            padding: "3px 8px",
            borderRadius: 5,
            letterSpacing: 1,
          }}
        >
          F1
        </span>
        <span
          style={{
            fontFamily: antonFamily,
            fontSize: 32,
            color: "#FFFFFF",
            letterSpacing: 1.5,
          }}
        >
          CLIPS
        </span>
      </div>
    </AbsoluteFill>
  );
};
