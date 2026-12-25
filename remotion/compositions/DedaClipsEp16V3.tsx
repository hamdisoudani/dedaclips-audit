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
  EP16_V3_FPS,
  EP16_V3_HEADLINES,
  EP16_V3_QUOTES,
  EP16_V3_SHOTS,
  EP16_V3_TOTAL_FRAMES,
} from "../data/ep16V3Data";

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
  return staticFile(`dedaclips/ep16_v3/${folder}/f_${pad4(idx)}.png`);
};

const FiaProofCard: React.FC<{
  variant: "legal" | "appeal";
  localFrame: number;
}> = ({ variant, localFrame }) => {
  const isLegal = variant === "legal";
  const snapScale = interpolate(localFrame, [0, 3], [1.12, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const creepZoom = interpolate(localFrame, [0, 60], [1.0, 1.08], {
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

const CtaPill: React.FC<{
  showFrom: number;
  frame: number;
  badge: string;
  label: string;
  highlight?: boolean;
}> = ({ showFrom, frame, badge, label, highlight }) => {
  if (frame < showFrom) return null;
  const local = frame - showFrom;
  const pop = interpolate(local, [0, 4], [0.86, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const op = interpolate(local, [0, 3], [0.0, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  return (
    <div
      style={{
        opacity: op,
        transform: `scale(${pop})`,
        backgroundColor: "#090304",
        border: `3px solid ${highlight ? "#FFFFFF" : "#FF1E2B"}`,
        borderRadius: 14,
        padding: "12px 22px",
        display: "flex",
        alignItems: "center",
        gap: 12,
        boxShadow: "0 14px 32px rgba(0,0,0,0.58)",
      }}
    >
      <span
        style={{
          backgroundColor: highlight ? "#EE0D18" : "#FFFFFF",
          color: highlight ? "#FFFFFF" : "#090304",
          fontFamily: interFamily,
          fontWeight: 800,
          fontSize: 22,
          padding: "4px 12px",
          borderRadius: 8,
          letterSpacing: 1,
        }}
      >
        {badge}
      </span>
      <span
        style={{
          fontFamily: interFamily,
          fontWeight: 800,
          fontSize: 25,
          color: "#FFFFFF",
          letterSpacing: 0.4,
        }}
      >
        {label}
      </span>
    </div>
  );
};

export const DedaClipsEp16V3: React.FC = () => {
  const frame = useCurrentFrame();

  // Hoist ALL useMemo hooks BEFORE any conditional returns
  const currentShot = useMemo(
    () =>
      EP16_V3_SHOTS.find((s) => frame >= s.startFrame && frame < s.endFrame) ??
      EP16_V3_SHOTS[EP16_V3_SHOTS.length - 1],
    [frame]
  );

  const currentHeadline = useMemo(
    () => EP16_V3_HEADLINES.find((h) => frame >= h.startFrame && frame < h.endFrame) ?? null,
    [frame]
  );

  const currentQuote = useMemo(
    () => EP16_V3_QUOTES.find((q) => frame >= q.startFrame && frame < q.endFrame) ?? null,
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

  const isBrandStamp = frame >= 1025;
  const isCtaActive = frame >= 958 && frame < 1025;

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#EE0D18",
        overflow: "hidden",
      }}
    >
      {/* Master Audio Bus (-13.9 LUFS, zero silent gaps, continuous @t4ctix bed + Andrew + Real 2006 Voices) */}
      <Audio src={staticFile("dedaclips/ep16_v3/ep16_v3_master_audio.wav")} />

      {/* Z=1: Unified Luminous Radial Crimson Backdrop */}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 48%, rgb(${Math.round(
            246 + kickPulse * 9
          )}, 18, 28) 0%, #DF0A15 56%, #9E0008 100%)`,
          zIndex: 1,
        }}
      />

      {/* Full-bleed Crimson Moving Footage Layers */}
      {/* Shot 2 (85..191): Hungary R26 Hunt + Bahrain Wheel-to-Wheel Battle */}
      <Sequence from={85} durationInFrames={106}>
        <AbsoluteFill style={{ zIndex: 1 }}>
          <OffthreadVideo
            src={staticFile("dedaclips/ep16_v3/crimson_shot02_dominance.mp4")}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      </Sequence>

      {/* Shot 5b (462..486): Ferrari China '06 Wet Surge */}
      <Sequence from={462} durationInFrames={24}>
        <AbsoluteFill style={{ zIndex: 1 }}>
          <OffthreadVideo
            src={staticFile("dedaclips/ep16_v3/crimson_shot05_collapse.mp4")}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      </Sequence>

      {/* Shot 9 (797..923): Moving Interlagos '06 Onboard + Alonso Cockpit Celebration */}
      <Sequence from={797} durationInFrames={126}>
        <AbsoluteFill style={{ zIndex: 1 }}>
          <OffthreadVideo
            src={staticFile("dedaclips/ep16_v3/crimson_shot09_brazil_moving.mp4")}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
          <div
            style={{
              position: "absolute",
              inset: 0,
              pointerEvents: "none",
              background:
                "linear-gradient(to top, rgba(16, 0, 2, 0.90) 0%, rgba(16, 0, 2, 0.45) 10%, transparent 20%)",
            }}
          />
        </AbsoluteFill>
      </Sequence>

      {/* Z=2: Giant Condensed Anton Headlines BEHIND 3D Cars & Rotoscoped Speakers */}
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
              color: currentHeadline.whiteText ? "#FFFFFF" : "#090304",
              textAlign: "center",
              letterSpacing: -2,
              maxWidth: 1010,
              transform: `scale(${headlinePop})`,
              textShadow: currentHeadline.whiteText
                ? "0 8px 28px rgba(0,0,0,0.85)"
                : "none",
            }}
          >
            {currentHeadline.headline}
          </div>
        </AbsoluteFill>
      )}

      {/* Z=3: Foreground Transparent 3D Blender Sequences, Proof Cards, & Rotoscoped Speakers */}
      {/* Shot 1 (0..85): 3D Obsidian 2006 Renault R26 Hook */}
      {frame >= 0 && frame < 85 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v2_renders/shot01_hook_r26", frame, 101)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 3 (191..305): Extended 114f 3D White CAD Wireframe Cutaway + Bouncing 9kg Tungsten Mass Damper */}
      {frame >= 191 && frame < 305 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v3_renders/shot03_wireframe_cutaway", frame - 191, 114)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 4 (305..420): Crimson FIA Proof Cards -> ZERO AIR? Wireframe Punch-cut */}
      {frame >= 305 && frame < 342 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <FiaProofCard variant="legal" localFrame={frame - 305} />
        </AbsoluteFill>
      )}
      {frame >= 342 && frame < 406 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <FiaProofCard variant="appeal" localFrame={frame - 342} />
        </AbsoluteFill>
      )}
      {frame >= 406 && frame < 420 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v3_renders/shot03_wireframe_cutaway", 98 + (frame - 406), 114)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 5a (420..462): 3D Championship Lead Collapse Graph */}
      {frame >= 420 && frame < 462 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v2_renders/shot05a_graph", frame - 420, 50)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 5c (486..533): Obsidian R26 vs Dark-Crimson Ferrari F2006 Face-off */}
      {frame >= 486 && frame < 533 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("v2_renders/shot05b_faceoff", frame - 486, 48)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 6 (533..589): Rotoscoped Crimson Briatore ("interfering the sport") */}
      {frame >= 533 && frame < 589 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("roto_shot06_briatore", frame - 533, 58)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 7a (589..654): Rotoscoped Crimson Briatore ("lot of help... Lucky guy.") */}
      {frame >= 589 && frame < 654 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("roto_shot07_briatore", frame - 589, 66)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 7b (654..720): Rotoscoped Crimson Michael Schumacher Monza '06 spoken voice */}
      {frame >= 654 && frame < 720 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("roto_shot07b_schumi", frame - 654, 66)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 8 (720..797): Rotoscoped Crimson Alonso ("not a sport") */}
      {frame >= 720 && frame < 797 && (
        <AbsoluteFill style={{ zIndex: 3, pointerEvents: "none" }}>
          <Img
            src={seqFramePath("roto_shot08_alonso", frame - 720, 79)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Shot 10 (923..1043): Extended 120f 3D Verdict Outro */}
      {frame >= 923 && frame < 1043 && (
        <AbsoluteFill
          style={{
            zIndex: 3,
            pointerEvents: "none",
            opacity: isBrandStamp ? 0.35 : 1.0,
          }}
        >
          <Img
            src={seqFramePath("v3_renders/shot10_verdict_outro", frame - 923, 120)}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </AbsoluteFill>
      )}

      {/* Z=4: Binary Engagement CTA Pills during Andrew's Spoken Call to Action (958..1025) */}
      {isCtaActive && (
        <div
          style={{
            position: "absolute",
            left: 0,
            right: 0,
            bottom: 430,
            zIndex: 4,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 14,
            padding: "0 48px",
          }}
        >
          <CtaPill
            showFrom={958}
            frame={frame}
            badge="LIKE"
            label="IF ALONSO PROVED THEM WRONG"
            highlight
          />
          <CtaPill
            showFrom={1000}
            frame={frame}
            badge="COMMENT"
            label="FAIR BAN OR RIGGED FOR FERRARI?"
          />
        </div>
      )}

      {/* Final 18-Frame Brand Lockup Stamp: DEDA [R26] CLIPS */}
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

      {/* Z=4: Clean Subtle Quote Bar on Archival Voices */}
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

      {/* Z=4: Tiny Crisp Context Footnote Above YouTube Chrome */}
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
              letterSpacing: 0.6,
            }}
          >
            {currentShot.footnote}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};

export const EP16_V3_COMP_META = {
  id: "DedaClipsEp16V3",
  fps: EP16_V3_FPS,
  durationInFrames: EP16_V3_TOTAL_FRAMES,
  width: 1080,
  height: 1920,
};
