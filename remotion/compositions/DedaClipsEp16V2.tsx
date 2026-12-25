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
} from "remotion";
import { loadFont as loadAnton } from "@remotion/google-fonts/Anton";
import { loadFont as loadInter } from "@remotion/google-fonts/Inter";
import {
  EP16_V2_FPS,
  EP16_V2_HEADLINES,
  EP16_V2_QUOTES,
  EP16_V2_SHOTS,
  EP16_V2_TOTAL_FRAMES,
} from "../data/ep16V2Data";

const { fontFamily: antonFamily } = loadAnton("normal", {
  weights: ["400"],
  subsets: ["latin"],
});

const { fontFamily: interFamily } = loadInter("normal", {
  weights: ["500", "700", "800"],
  subsets: ["latin"],
});

const pad4 = (n: number) => String(n).padStart(4, "0");

const seqFramePath = (folder: string, localFrame0Based: number, maxFrames: number) => {
  const idx = Math.min(maxFrames, Math.max(1, localFrame0Based + 1));
  return staticFile(`dedaclips/ep16_v2/${folder}/f_${pad4(idx)}.png`);
};

const FiaProofCard: React.FC<{
  variant: "legal" | "appeal";
  localFrame: number;
}> = ({ variant, localFrame }) => {
  const isLegal = variant === "legal";
  // Sharp @t4ctix kinetic zoom-in (matching vid3_elon 0:12 tweet zoom)
  const snapScale = interpolate(localFrame, [0, 3], [1.12, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const creepZoom = interpolate(localFrame, [0, 55], [1.0, 1.09], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const rot = isLegal ? -1.1 : 1.2;

  return (
    <div
      style={{
        position: "absolute",
        left: "50%",
        top: "52%",
        width: 900,
        transform: `translate(-50%, -44%) scale(${snapScale * creepZoom}) rotate(${rot}deg)`,
        backgroundColor: "#8A050C",
        border: "6px solid #0A0203",
        borderRadius: 18,
        padding: "36px 40px",
        boxShadow: "0 28px 65px rgba(0,0,0,0.65)",
        fontFamily: interFamily,
        color: "#FFE6E8",
      }}
    >
      {/* Top Document Header */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          borderBottom: "3px solid rgba(10,2,3,0.65)",
          paddingBottom: 16,
          marginBottom: 24,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <div
            style={{
              backgroundColor: "#0A0203",
              color: "#FF1E2B",
              fontWeight: 800,
              fontSize: 24,
              padding: "6px 14px",
              borderRadius: 8,
              letterSpacing: 1.5,
            }}
          >
            FIA
          </div>
          <div style={{ fontSize: 22, fontWeight: 700, opacity: 0.92, letterSpacing: 1 }}>
            {isLegal
              ? "GERMAN GRAND PRIX · STEWARDS BULLETIN"
              : "INTERNATIONAL COURT OF APPEAL · PARIS"}
          </div>
        </div>
        <div style={{ fontSize: 20, fontWeight: 700, opacity: 0.85 }}>
          {isLegal ? "28 JUL 2006" : "22 AUG 2006"}
        </div>
      </div>

      {/* Headline Inside Document */}
      <div
        style={{
          fontSize: 42,
          fontWeight: 800,
          lineHeight: 1.18,
          color: "#FFFFFF",
          marginBottom: 22,
          letterSpacing: -0.5,
        }}
      >
        {isLegal
          ? "“Renault Tuned Mass Damper system is 100% COMPLIANT with F1 Technical Regulations.”"
          : "“FIA appeals its OWN race stewards — BANS Renault Mass Damper under Art. 3.15.”"}
      </div>

      {/* Proof Tag Footer */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          backgroundColor: "#0A0203",
          padding: "16px 22px",
          borderRadius: 10,
        }}
      >
        <div style={{ fontSize: 24, fontWeight: 700, color: "#FF666E", letterSpacing: 0.8 }}>
          {isLegal ? "CASE: HOCKENHEIM SCRUTINEERING" : "RULE CITED: MOVABLE AERODYNAMIC DEVICE"}
        </div>
        <div
          style={{
            backgroundColor: isLegal ? "#FFFFFF" : "#EE0D18",
            color: isLegal ? "#0A0203" : "#FFFFFF",
            fontWeight: 800,
            fontSize: 24,
            padding: "6px 16px",
            borderRadius: 6,
            letterSpacing: 1.2,
          }}
        >
          {isLegal ? "LEGAL" : "BANNED"}
        </div>
      </div>
    </div>
  );
};

export const DedaClipsEp16V2: React.FC = () => {
  const frame = useCurrentFrame();

  // Hoist ALL useMemo hooks BEFORE any conditional returns (React #300 rule)
  const currentShot = useMemo(
    () =>
      EP16_V2_SHOTS.find((s) => frame >= s.startFrame && frame < s.endFrame) ??
      EP16_V2_SHOTS[EP16_V2_SHOTS.length - 1],
    [frame]
  );

  const currentHeadline = useMemo(
    () => EP16_V2_HEADLINES.find((h) => frame >= h.startFrame && frame < h.endFrame) ?? null,
    [frame]
  );

  const currentQuote = useMemo(
    () => EP16_V2_QUOTES.find((q) => frame >= q.startFrame && frame < q.endFrame) ?? null,
    [frame]
  );

  // Subtle ~116 BPM house kick pulse (49.6 frames/bar -> 12.4 frames/beat)
  const beatPhase = (frame % 12.4) / 12.4;
  const kickPulse = Math.exp(-beatPhase * 4.5);

  const headlinePop = useMemo(() => {
    if (!currentHeadline) return 1.0;
    const localH = frame - currentHeadline.startFrame;
    return interpolate(localH, [0, 2], [1.06, 1.0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    });
  }, [frame, currentHeadline]);

  const isBrandStamp = frame >= 920;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#EE0D18",
        overflow: "hidden",
      }}
    >
      {/* Master Audio Bus (-13.9 LUFS, continuous @t4ctix groove + Andrew + Real 2006 Voices) */}
      <Audio src={staticFile("dedaclips/ep16_v2/ep16_v2_master_audio.wav")} />

      {/* Z=1: Unified Luminous Radial Crimson Backdrop */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 48%, rgb(${Math.round(
            246 + kickPulse * 9
          )}, 18, 28) 0%, #DF0A15 56%, #9E0008 100%)`,
          zIndex: 1,
        }}
      />

      {/* Full-bleed Crimson Real Footage Layer (Shot 2 Onboard, Shot 7b Schumi, Shot 9 Brazil '06) */}
      <Sequence from={101} durationInFrames={74}>
        <AbsoluteFill style={{ zIndex: 1 }}>
          <OffthreadVideo
            src={staticFile("dedaclips/ep16_v2/crimson_shot02_onboard.mp4")}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      </Sequence>

      <Sequence from={631} durationInFrames={26}>
        <AbsoluteFill style={{ zIndex: 1 }}>
          <OffthreadVideo
            src={staticFile("dedaclips/ep16_v2/crimson_shot07b_schumi.mp4")}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      </Sequence>

      <Sequence from={736} durationInFrames={136}>
        <AbsoluteFill style={{ zIndex: 1 }}>
          <OffthreadVideo
            src={staticFile("dedaclips/ep16_v2/crimson_shot09_brazil.mp4")}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      </Sequence>

      {/* Z=2: Giant Black Condensed Anton Headlines BEHIND 3D Cars & Rotoscoped Speakers */}
      {currentHeadline && (
        <AbsoluteFill
          style={{
            zIndex: 2,
            pointerEvents: "none",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "flex-start",
            paddingTop: currentHeadline.top ?? 220,
            paddingLeft: 32,
            paddingRight: 32,
          }}
        >
          <div
            style={{
              fontFamily: antonFamily,
              fontSize: currentHeadline.size ?? 210,
              lineHeight: 0.94,
              whiteSpace: "pre-line",
              color:
                currentShot.shotId === 2 ||
                currentShot.shotId === 9 ||
                (frame >= 631 && frame < 657)
                  ? "#FFFFFF"
                  : "#090304",
              textAlign: "center",
              letterSpacing: -2,
              maxWidth: 1010,
              transform: `scale(${headlinePop})`,
              textShadow:
                currentShot.shotId === 2 ||
                currentShot.shotId === 9 ||
                (frame >= 631 && frame < 657)
                  ? "0 8px 28px rgba(0,0,0,0.85)"
                  : "none",
            }}
          >
            {currentHeadline.headline}
          </div>
        </AbsoluteFill>
      )}

      {/* Z=3: Foreground Transparent 3D Blender Sequences, Proof Cards, & Rotoscoped Speakers */}
      {/* Shot 1: 3D Obsidian 2006 Renault R26 Hook */}
      {frame >= 0 && frame < 101 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v2_renders/shot01_hook_r26", frame, 101)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 3: 3D White CAD Wireframe Cutaway + Bouncing 9kg Tungsten Mass Damper */}
      {frame >= 175 && frame < 283 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v2_renders/shot03_wireframe_cutaway", frame - 175, 108)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 4a & 4b: Crimson FIA Proof Cards -> 4c Wireframe ZERO AIR Punch-cut */}
      {frame >= 283 && frame < 342 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <FiaProofCard variant="legal" localFrame={frame - 283} />
        </AbsoluteFill>
      )}
      {frame >= 342 && frame < 391 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <FiaProofCard variant="appeal" localFrame={frame - 342} />
        </AbsoluteFill>
      )}
      {frame >= 391 && frame < 409 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v2_renders/shot03_wireframe_cutaway", 88 + (frame - 391), 108)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 5a: 3D Championship Lead Collapse Graph */}
      {frame >= 409 && frame < 459 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v2_renders/shot05a_graph", frame - 409, 50)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 5b: Obsidian R26 vs Dark-Crimson Ferrari F2006 Face-off */}
      {frame >= 459 && frame < 507 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v2_renders/shot05b_faceoff", frame - 459, 48)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 6: Rotoscoped Crimson Briatore ("when they interfere in the sport") */}
      {frame >= 507 && frame < 565 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("roto_shot06_briatore", frame - 507, 58)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 7a: Rotoscoped Crimson Briatore ("lot of help... Lucky guy.") */}
      {frame >= 565 && frame < 631 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("roto_shot07_briatore", frame - 565, 66)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 8: Rotoscoped Crimson Alonso ("not a sport") */}
      {frame >= 657 && frame < 736 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("roto_shot08_alonso", frame - 657, 79)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 10: Obsidian R26 + Ferrari F2006 Verdict Outro */}
      {frame >= 872 && frame < 940 && (
        <AbsoluteFill
          style={{
            zIndex: 3,
            pointerEvents: "none",
            opacity: isBrandStamp ? 0.35 : 1.0,
          }}
        >
          <Img
            src={seqFramePath("v2_renders/shot10_verdict_outro", frame - 872, 68)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Final 20-Frame Crisp Brand Lockup Stamp: DEDA [R26] CLIPS */}
      {isBrandStamp && (
        <AbsoluteFill
          style={{
            zIndex: 4,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            paddingBottom: 180,
          }}
        >
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 20,
              fontFamily: antonFamily,
              fontSize: 138,
              color: "#090304",
              letterSpacing: 3,
            }}
          >
            <span>DEDA</span>
            <span
              style={{
                backgroundColor: "#090304",
                color: "#FFFFFF",
                fontSize: 56,
                padding: "10px 22px",
                borderRadius: 12,
                letterSpacing: 4,
              }}
            >
              R26
            </span>
            <span>CLIPS</span>
          </div>
          <div
            style={{
              fontFamily: interFamily,
              fontSize: 28,
              fontWeight: 800,
              color: "#FFE6E8",
              letterSpacing: 4,
              marginTop: 8,
            }}
          >
            ENGINEERED · BANNED · PROVEN
          </div>
        </AbsoluteFill>
      )}

      {/* Z=4: Clean Subtle Quote Bar ONLY on Archival Voices (NO yellow subtitle blocks!) */}
      {currentQuote && (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 430,
            zIndex: 4,
            display: "flex",
            justifyContent: "center",
            padding: "0 64px",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(9, 3, 4, 0.88)",
              color: "#FFFFFF",
              fontFamily: interFamily,
              fontSize: 33,
              fontWeight: 700,
              padding: "12px 26px",
              borderRadius: 10,
              textAlign: "center",
              boxShadow: "0 10px 30px rgba(0,0,0,0.45)",
            }}
          >
            {currentQuote.text}
          </div>
        </div>
      )}

      {/* Z=4: Tiny Crisp @t4ctix Source/Context Footnote Above YouTube Chrome */}
      {!isBrandStamp && (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 350,
            zIndex: 4,
            display: "flex",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(9, 3, 4, 0.72)",
              padding: "6px 18px",
              borderRadius: 8,
              fontFamily: interFamily,
              fontSize: 25,
              fontWeight: 700,
              color: "rgba(255, 255, 255, 0.94)",
              letterSpacing: 0.5,
            }}
          >
            {currentShot.footnote}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

export { EP16_V2_FPS, EP16_V2_TOTAL_FRAMES };
