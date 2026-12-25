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

// Damper center in raw 1080x1920 thumb_r26_wireframe.png: (733, 1162).
// Foreground car uses scale(1.04) around center (540, 960) + translateY(70px):
const DAMPER_X = 741;
const DAMPER_Y = 1240;

// Tactical circular X-ray loupe in lower-left floor zone (300x300 at left=72, bottom=120):
const LOUPE_SIZE = 300;
const LOUPE_LEFT = 72;
const LOUPE_BOTTOM = 120;
const LOUPE_CX = LOUPE_LEFT + LOUPE_SIZE / 2; // 222
const LOUPE_CY = 1920 - LOUPE_BOTTOM - LOUPE_SIZE / 2; // 1650

export const DedaClipsEp16V3Thumb: React.FC = () => {
  // Vector from loupe center to target reticle
  const dx = DAMPER_X - LOUPE_CX;
  const dy = DAMPER_Y - LOUPE_CY;
  const len = Math.hypot(dx, dy);
  const ux = dx / len;
  const uy = dy / len;
  const x1 = LOUPE_CX + ux * (LOUPE_SIZE / 2 + 4);
  const y1 = LOUPE_CY + uy * (LOUPE_SIZE / 2 + 4);
  const x2 = DAMPER_X - ux * 20;
  const y2 = DAMPER_Y - uy * 20;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#EE0D18",
        overflow: "hidden",
      }}
    >
      {/* Z=1: Luminous @t4ctix Radial Crimson Backdrop + Subtle Editorial Halftone */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(circle at 52% 44%, #FF212C 0%, #E50B16 52%, #7D0007 100%)",
          zIndex: 1,
        }}
      />
      <AbsoluteFill
        style={{
          backgroundImage:
            "radial-gradient(rgba(10, 0, 2, 0.22) 1.5px, transparent 1.5px)",
          backgroundSize: "14px 14px",
          opacity: 0.45,
          zIndex: 1,
        }}
      />

      {/* Z=2: Giant Edge-to-Edge Depth Headline BEHIND Subjects */}
      <div
        style={{
          position: "absolute",
          top: 22,
          left: 0,
          right: 0,
          zIndex: 2,
          textAlign: "center",
          fontFamily: antonFamily,
          fontSize: 300,
          lineHeight: 0.88,
          color: "#090304",
          letterSpacing: -4,
          pointerEvents: "none",
        }}
      >
        BANNED
      </div>

      {/* Z=3: Upper-Right Rotoscoped Fernando Alonso (Full Face + Collar Fade Behind R26) */}
      <div
        style={{
          position: "absolute",
          right: -45,
          top: -75,
          width: 740,
          height: 1315,
          zIndex: 3,
          pointerEvents: "none",
          WebkitMaskImage:
            "radial-gradient(ellipse 39% 46% at 52% 45%, black 56%, transparent 84%)",
          maskImage:
            "radial-gradient(ellipse 39% 46% at 52% 45%, black 56%, transparent 84%)",
        }}
      >
        <Img
          src={staticFile("dedaclips/ep16_v3/roto_shot08_alonso/f_0035.png")}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            filter: "contrast(1.24) brightness(1.16)",
          }}
        />
      </div>

      {/* Z=6: Left Editorial Sub-Stack (Raised Cleanly Above R26 Rear Wing) */}
      <div
        style={{
          position: "absolute",
          left: 56,
          top: 300,
          zIndex: 6,
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            fontFamily: antonFamily,
            fontSize: 98,
            lineHeight: 0.94,
            color: "#FFFFFF",
            letterSpacing: -1,
            textShadow: "0 10px 28px rgba(0, 0, 0, 0.78)",
          }}
        >
          9 KG IN
          <br />
          THE NOSE
        </div>

        {/* Tilted Micro-Proof Badge */}
        <div
          style={{
            marginTop: 18,
            display: "inline-flex",
            alignItems: "center",
            gap: 12,
            backgroundColor: "#090304",
            border: "4px solid #FFFFFF",
            borderRadius: 12,
            padding: "9px 16px",
            transform: "rotate(-3.5deg)",
            transformOrigin: "left center",
            boxShadow: "0 16px 36px rgba(0, 0, 0, 0.72)",
          }}
        >
          <span
            style={{
              fontFamily: interFamily,
              fontWeight: 900,
              fontSize: 23,
              color: "#FFFFFF",
              letterSpacing: 0.5,
            }}
          >
            FIA RULED IT LEGAL
          </span>
          <span
            style={{
              backgroundColor: "#EE0D18",
              color: "#FFFFFF",
              fontFamily: interFamily,
              fontWeight: 900,
              fontSize: 21,
              padding: "4px 10px",
              borderRadius: 6,
              letterSpacing: 1,
            }}
          >
            BANNED
          </span>
        </div>
      </div>

      {/* Z=5: Hero 3D Obsidian R26 Wireframe + Warm Gold Damper Aura */}
      <AbsoluteFill
        style={{
          zIndex: 5,
          pointerEvents: "none",
          transformOrigin: "540px 960px",
          transform: "translateY(70px) scale(1.04)",
        }}
      >
        <Img
          src={staticFile("dedaclips/ep16_v3/thumb_r26_wireframe.png")}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
          }}
        />
      </AbsoluteFill>

      {/* Warm Gold Cavity Aura directly over Tungsten Cylinder */}
      <div
        style={{
          position: "absolute",
          left: DAMPER_X - 115,
          top: DAMPER_Y - 115,
          width: 230,
          height: 230,
          borderRadius: "50%",
          background:
            "radial-gradient(circle, rgba(255, 210, 75, 0.48) 0%, rgba(255, 160, 20, 0.16) 45%, transparent 72%)",
          zIndex: 5,
          pointerEvents: "none",
        }}
      />

      {/* Z=6: SVG Tactical Leader Line + Target Reticle */}
      <svg
        width={1080}
        height={1920}
        viewBox="0 0 1080 1920"
        style={{
          position: "absolute",
          inset: 0,
          zIndex: 6,
          pointerEvents: "none",
        }}
      >
        {/* Dark backdrop stroke */}
        <line
          x1={x1}
          y1={y1}
          x2={x2}
          y2={y2}
          stroke="#090304"
          strokeWidth={11}
          strokeLinecap="round"
        />
        {/* Crisp white dashed overlay line */}
        <line
          x1={x1}
          y1={y1}
          x2={x2}
          y2={y2}
          stroke="#FFFFFF"
          strokeWidth={5}
          strokeDasharray="16 11"
          strokeLinecap="round"
        />
        {/* Target Reticle Ring on Exact Damper Coordinate */}
        <circle
          cx={DAMPER_X}
          cy={DAMPER_Y}
          r={24}
          fill="rgba(238, 13, 24, 0.35)"
          stroke="#090304"
          strokeWidth={8}
        />
        <circle
          cx={DAMPER_X}
          cy={DAMPER_Y}
          r={24}
          fill="none"
          stroke="#FFFFFF"
          strokeWidth={4}
        />
        <circle cx={DAMPER_X} cy={DAMPER_Y} r={8} fill="#FFFFFF" />
      </svg>

      {/* Z=6: Magnified Circular X-Ray Damper Loupe (Lower-Left Floor) */}
      <div
        style={{
          position: "absolute",
          left: LOUPE_LEFT,
          bottom: LOUPE_BOTTOM,
          width: LOUPE_SIZE,
          height: LOUPE_SIZE,
          zIndex: 6,
          borderRadius: "50%",
          border: "6px solid #FFFFFF",
          outline: "4px solid #090304",
          overflow: "hidden",
          boxShadow: "0 20px 55px rgba(0, 0, 0, 0.78)",
          backgroundColor: "#240204",
        }}
      >
        <Img
          src={staticFile("dedaclips/ep16_v3/thumb_damper_zoom.png")}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
        {/* Subtle Crosshair Ticks inside Loupe */}
        <div
          style={{
            position: "absolute",
            inset: 0,
            borderRadius: "50%",
            boxShadow: "inset 0 0 28px rgba(0,0,0,0.65)",
            pointerEvents: "none",
          }}
        />
      </div>

      {/* Loupe Callout Pill Anchored Directly Under Loupe */}
      <div
        style={{
          position: "absolute",
          left: LOUPE_LEFT - 8,
          bottom: LOUPE_BOTTOM - 32,
          width: LOUPE_SIZE + 16,
          zIndex: 7,
          display: "flex",
          justifyContent: "center",
        }}
      >
        <div
          style={{
            backgroundColor: "#090304",
            border: "3px solid #FFFFFF",
            color: "#FFFFFF",
            fontFamily: interFamily,
            fontWeight: 900,
            fontSize: 21,
            padding: "7px 16px",
            borderRadius: 10,
            letterSpacing: 0.8,
            boxShadow: "0 10px 24px rgba(0,0,0,0.7)",
            whiteSpace: "nowrap",
          }}
        >
          9 KG TUNGSTEN · ZERO AIR
        </div>
      </div>

      {/* Bottom-Right Subtle Brand Corner Stamp */}
      <div
        style={{
          position: "absolute",
          right: 48,
          bottom: 48,
          zIndex: 7,
          display: "flex",
          alignItems: "center",
          gap: 10,
          backgroundColor: "rgba(9, 3, 4, 0.88)",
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
            backgroundColor: "#EE0D18",
            color: "#FFFFFF",
            fontFamily: interFamily,
            fontWeight: 900,
            fontSize: 18,
            padding: "3px 8px",
            borderRadius: 5,
            letterSpacing: 1,
          }}
        >
          R26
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
