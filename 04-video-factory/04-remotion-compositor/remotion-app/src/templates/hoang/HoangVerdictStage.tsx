import React from "react";
import { AbsoluteFill, Img, OffthreadVideo, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { HOANG_PALETTE, resolveHoangAsset } from "./themes";

export type LineVerdictItem = {
  key: string;
  label: string;
  winner: "home" | "away" | "draw";
  mvp?: string;
};

export type HoangVerdictProps = {
  mediaSrc?: string;
  data: Record<string, unknown>;
  lines: LineVerdictItem[];
  headingFont: string;
  bodyFont: string;
  badgeUrls?: Record<string, string>;
  playerUrls?: Record<string, string>;
  homeTeam: string;
  awayTeam: string;
  homeBadge?: string;
  awayBadge?: string;
};

const HOME_TINT = "#0EA5E9";
const AWAY_TINT = "#F59E0B";

/**
 * 100% Unique Hoang Broadcast End Screen — "Sky Sports 4-Line Scorecard & Star Face-Off".
 * ZERO floating rounded AI box, ZERO similarity to `football_reels_vi` or `dong_ta`:
 *  1. Giant edge-to-edge Dual Star Cutouts flanking a massive raw typographic scoreline (`1 : 1`)
 *  2. Full-width 4-column Line Breakdown Ledger (`TM · HV · TV · TĐ`) with winning club crests
 *  3. Sharp left-rule editorial match-angle strip + 3-way TV Poll Bar for Facebook Reels comments
 */
export const HoangVerdictStage: React.FC<HoangVerdictProps> = ({
  mediaSrc,
  data,
  lines,
  headingFont,
  bodyFont,
  badgeUrls,
  playerUrls,
  homeTeam,
  awayTeam,
  homeBadge,
  awayBadge,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const zoom = interpolate(frame, [0, 90], [1.0, 1.03], { extrapolateRight: "clamp" });
  const heroPop = spring({ frame, fps, config: { damping: 15, stiffness: 170 } });

  const rawScore = String(data.predicted_score || "1 - 1").trim();
  const scoreParts = rawScore.split(/\s*[-–:]\s*/);
  const scoreHome = scoreParts[0] || "1";
  const scoreAway = scoreParts[1] || "1";

  const pickAngle = String(data.pick_angle || "").toUpperCase();
  const leftStarSrc = resolveHoangAsset(data.home_star_photo || "van_de_ven", playerUrls);
  const rightStarSrc = resolveHoangAsset(data.away_star_photo || "evanilson", playerUrls);
  const homeLogoSrc = resolveHoangAsset(homeBadge, badgeUrls);
  const awayLogoSrc = resolveHoangAsset(awayBadge, badgeUrls);

  const ledger: LineVerdictItem[] =
    lines.length === 4
      ? lines
      : [
          { key: "gk", label: "THỦ MÔN", winner: "home" },
          { key: "def", label: "HÀNG THỦ", winner: "home" },
          { key: "mid", label: "TUYẾN GIỮA", winner: "away" },
          { key: "fwd", label: "HÀNG CÔNG", winner: "away" },
        ];

  return (
    <AbsoluteFill style={{ backgroundColor: HOANG_PALETTE.bgDeep, overflow: "hidden" }}>
      {mediaSrc ? (
        <OffthreadVideo
          src={mediaSrc}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`, filter: "brightness(0.45) contrast(1.08)" }}
        />
      ) : null}

      {/* Dual club atmospheric wash (subtle studio depth, ZERO AI gradient box!) */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(180deg, rgba(6,13,26,0.72) 0%, rgba(6,13,26,0.38) 28%, rgba(6,13,26,0.88) 58%, rgba(6,13,26,0.96) 100%)",
        }}
      />

      {/* TIER 1 (15% -> 40%): Giant Dual Star Cutouts flanking Raw Massive Scoreline */}
      <div
        style={{
          position: "absolute",
          top: "16%",
          left: 0,
          right: 0,
          height: 450,
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "space-between",
          padding: "0 10px",
        }}
      >
        {leftStarSrc ? (
          <Img
            src={leftStarSrc}
            style={{
              height: 410,
              width: "auto",
              objectFit: "contain",
              transform: `translateX(${interpolate(heroPop, [0, 1], [-55, 0])}px)`,
              filter: "drop-shadow(0 12px 24px rgba(0,0,0,0.85))",
            }}
          />
        ) : <div style={{ width: 240 }} />}

        {/* Raw Giant Typographic Scoreline — ZERO enclosing box! */}
        <div
          style={{
            alignSelf: "center",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            transform: `scale(${interpolate(heroPop, [0, 1], [0.85, 1])})`,
            zIndex: 10,
          }}
        >
          <span style={{ fontFamily: bodyFont, fontSize: 20, fontWeight: 800, color: "#CBD5E1", letterSpacing: "0.18em", marginBottom: 4 }}>
            DỰ ĐOÁN HOANG
          </span>
          <div style={{ display: "flex", alignItems: "baseline", gap: 18, fontVariantNumeric: "tabular-nums" }}>
            <span style={{ fontFamily: headingFont, fontSize: 164, fontWeight: 700, color: HOME_TINT, lineHeight: 0.88, textShadow: "0 8px 28px rgba(0,0,0,0.95)" }}>
              {scoreHome}
            </span>
            <span style={{ fontFamily: headingFont, fontSize: 110, fontWeight: 700, color: "rgba(255,255,255,0.55)", lineHeight: 0.88 }}>
              :
            </span>
            <span style={{ fontFamily: headingFont, fontSize: 164, fontWeight: 700, color: AWAY_TINT, lineHeight: 0.88, textShadow: "0 8px 28px rgba(0,0,0,0.95)" }}>
              {scoreAway}
            </span>
          </div>
        </div>

        {rightStarSrc ? (
          <Img
            src={rightStarSrc}
            style={{
              height: 410,
              width: "auto",
              objectFit: "contain",
              transform: `translateX(${interpolate(heroPop, [0, 1], [55, 0])}px)`,
              filter: "drop-shadow(0 12px 24px rgba(0,0,0,0.85))",
            }}
          />
        ) : <div style={{ width: 240 }} />}
      </div>

      {/* TIER 2 (40% -> 55%): Edge-to-Edge 4-Column Line Breakdown Ledger (Signature of Hoang!) */}
      <div
        style={{
          position: "absolute",
          top: "40%",
          left: 0,
          right: 0,
          backgroundColor: "rgba(6, 13, 26, 0.94)",
          borderTop: "3px solid rgba(255,255,255,0.22)",
          borderBottom: "2px solid rgba(255,255,255,0.14)",
          display: "flex",
        }}
      >
        {ledger.map((item, idx) => {
          const isH = item.winner === "home";
          const isA = item.winner === "away";
          const accent = isH ? HOME_TINT : isA ? AWAY_TINT : HOANG_PALETTE.drawSlate;
          const crest = isH ? homeLogoSrc : isA ? awayLogoSrc : undefined;
          const teamTag = isH ? homeTeam.slice(0, 3) : isA ? awayTeam.slice(0, 3) : "HÒA";
          const itemOp = interpolate(frame, [idx * 3, idx * 3 + 7], [0.3, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

          return (
            <div
              key={item.key}
              style={{
                flex: 1,
                opacity: itemOp,
                borderRight: idx < 3 ? "1px solid rgba(255,255,255,0.12)" : "none",
                borderTop: `6px solid ${accent}`,
                padding: "16px 8px 18px",
                display: "flex",
                flexDirection: "column",
                alignItems: "center",
                gap: 8,
              }}
            >
              <span style={{ fontFamily: bodyFont, fontSize: 18, fontWeight: 800, color: "#94A3B8", letterSpacing: "0.06em" }}>
                {item.label}
              </span>
              <div
                style={{
                  width: 58,
                  height: 58,
                  borderRadius: 12,
                  backgroundColor: crest ? "rgba(248,250,252,0.96)" : "rgba(148,163,184,0.2)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  padding: 7,
                  boxSizing: "border-box",
                }}
              >
                {crest ? (
                  <Img src={crest} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
                ) : (
                  <span style={{ fontFamily: headingFont, fontSize: 22, fontWeight: 700, color: "#FFFFFF" }}>1-1</span>
                )}
              </div>
              <span style={{ fontFamily: headingFont, fontSize: 26, fontWeight: 700, color: accent }}>
                {isH || isA ? `+1 ${teamTag}` : "HÒA"}
              </span>
              {item.mvp ? (
                <span style={{ fontFamily: bodyFont, fontSize: 16, fontWeight: 700, color: "#E2E8F0", textAlign: "center" }}>
                  {item.mvp}
                </span>
              ) : null}
            </div>
          );
        })}
      </div>

      {/* TIER 3 (56.5% -> 69%): Asymmetric Editorial Match-Angle + 3-Way Interactive FB Comment Poll Bar */}
      <div
        style={{
          position: "absolute",
          top: "56.5%",
          left: 36,
          right: 36,
          display: "flex",
          flexDirection: "column",
          gap: 14,
        }}
      >
        {pickAngle ? (
          <div style={{ borderLeft: `8px solid ${AWAY_TINT}`, paddingLeft: 18 }}>
            <div style={{ fontFamily: bodyFont, fontSize: 18, fontWeight: 800, color: AWAY_TINT, letterSpacing: "0.1em" }}>
              GÓC THẾ TRẬN
            </div>
            <div style={{ fontFamily: headingFont, fontSize: 40, fontWeight: 700, color: "#FFFFFF", lineHeight: 1.08 }}>
              {pickAngle}
            </div>
          </div>
        ) : null}

        {/* 3-Way Comment Debate Strip (TV Poll aesthetic — zero AI card!) */}
        <div style={{ display: "flex", gap: 10 }}>
          {[
            { label: `${homeTeam} THẮNG`, col: HOME_TINT },
            { label: `HÒA ${scoreHome}-${scoreAway}`, col: "#FFFFFF" },
            { label: `${awayTeam} THẮNG`, col: AWAY_TINT },
          ].map((opt) => (
            <div
              key={opt.label}
              style={{
                flex: 1,
                borderTop: `4px solid ${opt.col}`,
                backgroundColor: "rgba(15, 29, 56, 0.85)",
                padding: "10px 8px",
                textAlign: "center",
                fontFamily: headingFont,
                fontSize: 23,
                fontWeight: 700,
                color: opt.col,
              }}
            >
              {opt.label}
            </div>
          ))}
        </div>

        <div style={{ textAlign: "center", fontFamily: bodyFont, fontSize: 22, fontWeight: 800, color: "#CBD5E1", letterSpacing: "0.04em" }}>
          BÌNH LUẬN TỶ SỐ CỦA ANH EM · THEO DÕI <span style={{ color: HOME_TINT }}>HOANG</span>
        </div>
      </div>
    </AbsoluteFill>
  );
};
