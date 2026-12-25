import React from "react";
import { AbsoluteFill, Freeze, Img, OffthreadVideo, interpolate, useCurrentFrame } from "remotion";
import { evolvePath } from "@remotion/paths";
import { ClubCrest } from "../../components/BroadcastMotion";
import { resolveMapAsset } from "./themes";

export type HumanSceneProps = {
  mediaSrc?: string;
  data: Record<string, unknown>;
  headingFont: string;
  bodyFont: string;
  badgeUrls?: Record<string, string>;
};

const PAPER_BG = "#F4EFE6";
const INK = "#141414";
const CRIMSON = "#C81E1E";
const MARKER_YELLOW = "#FDE047";

/* 1. RAW_ACTION — Unobstructed full-bleed 1080p match footage (optional bare editorial title stamp on Beat 1) */
export const RawActionScene: React.FC<HumanSceneProps> = ({ mediaSrc, data, headingFont }) => {
  const frame = useCurrentFrame();
  const zoom = interpolate(frame, [0, 75], [1.0, 1.035], { extrapolateRight: "clamp" });
  const stamp = String(data.title_stamp || "").trim().toUpperCase();
  const kicker = String(data.kicker || "").trim().toUpperCase();
  const stampOp = interpolate(frame, [0, 6], [0.4, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B0E12", overflow: "hidden" }}>
      {mediaSrc ? (
        <OffthreadVideo
          src={mediaSrc}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${zoom})`,
            filter: "contrast(1.05) saturate(1.06)",
          }}
        />
      ) : null}

      {/* Minimal bottom vignette purely for crisp subtitle readability */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(180deg, rgba(0,0,0,0.22) 0%, rgba(0,0,0,0.0) 18%, rgba(0,0,0,0.0) 68%, rgba(0,0,0,0.68) 100%)",
        }}
      />

      {/* Optional bare editorial title stamp on cold open — NO glass card, NO box border */}
      {stamp ? (
        <div
          style={{
            position: "absolute",
            top: "27%",
            left: 56,
            right: 56,
            opacity: stampOp,
            textAlign: "left",
          }}
        >
          {kicker ? (
            <div
              style={{
                display: "inline-block",
                backgroundColor: CRIMSON,
                color: "#FFFFFF",
                fontFamily: headingFont,
                fontSize: 24,
                fontWeight: 700,
                letterSpacing: "0.08em",
                padding: "4px 12px",
                marginBottom: 8,
              }}
            >
              {kicker}
            </div>
          ) : null}
          <div
            style={{
              fontFamily: headingFont,
              fontSize: 82,
              fontWeight: 700,
              lineHeight: 0.98,
              color: "#FFFFFF",
              textShadow: "0 6px 24px rgba(0,0,0,0.88), 0 2px 6px rgba(0,0,0,0.95)",
              letterSpacing: "0.01em",
            }}
          >
            {stamp}
          </div>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

/* 2. FREEZE_ANNOTATE — Plays live 8 frames, freezes real pitch frame, draws chalk SVG circles & arrows directly on field */
export const FreezeAnnotateScene: React.FC<HumanSceneProps> = ({ mediaSrc, data, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const freezeAt = Number(data.freeze_frame ?? 8);
  const isFrozen = frame >= freezeAt;
  const fLocal = Math.max(0, frame - freezeAt);
  const drawProg = interpolate(fLocal, [0, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const circleX = Number(data.circle_x ?? 540);
  const circleY = Number(data.circle_y ?? 880);
  const circleR = Number(data.circle_r ?? 130);
  const label = String(data.callout_label || "").toUpperCase();
  const subLabel = String(data.callout_sub || "").toUpperCase();
  const arrowEndX = circleX - 35;
  const arrowEndY = circleY + 25;
  const arrowD = String(data.arrow_path || `M ${circleX - 240} ${circleY + 180} Q ${circleX - 110} ${circleY + 60} ${arrowEndX} ${arrowEndY}`);
  const headPts = `${arrowEndX + 8},${arrowEndY - 4} ${arrowEndX - 28},${arrowEndY - 6} ${arrowEndX - 12},${arrowEndY + 24}`;

  // Hand-drawn slightly imperfect chalk oval path
  const r = circleR;
  const ringD = `M ${circleX - r} ${circleY} C ${circleX - r} ${circleY - r * 0.68}, ${circleX + r} ${circleY - r * 0.72}, ${circleX + r} ${circleY} C ${circleX + r} ${circleY + r * 0.72}, ${circleX - r} ${circleY + r * 0.68}, ${circleX - r} ${circleY + 4}`;
  const evRing = evolvePath(drawProg, ringD);
  const evArrow = evolvePath(Math.max(0, Math.min(1, drawProg * 1.15 - 0.15)), arrowD);
  const labelOp = interpolate(fLocal, [4, 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const videoEl = mediaSrc ? (
    <OffthreadVideo
      src={mediaSrc}
      muted
      style={{
        width: "100%",
        height: "100%",
        objectFit: "cover",
        filter: isFrozen ? "brightness(0.84) contrast(1.12) saturate(0.82)" : "contrast(1.05) saturate(1.06)",
      }}
    />
  ) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B0E12", overflow: "hidden" }}>
      {isFrozen ? <Freeze frame={freezeAt}>{videoEl}</Freeze> : videoEl}

      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(180deg, rgba(0,0,0,0.28) 0%, rgba(0,0,0,0.0) 20%, rgba(0,0,0,0.0) 68%, rgba(0,0,0,0.72) 100%)",
        }}
      />

      {isFrozen ? (
        <svg viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}>
          <path
            d={ringD}
            fill="rgba(200, 30, 30, 0.14)"
            stroke="#FDE047"
            strokeWidth={9}
            strokeLinecap="round"
            strokeDasharray={evRing.strokeDasharray}
            strokeDashoffset={evRing.strokeDashoffset}
          />
          <path
            d={arrowD}
            fill="none"
            stroke="#EF4444"
            strokeWidth={10}
            strokeLinecap="round"
            strokeDasharray={evArrow.strokeDasharray}
            strokeDashoffset={evArrow.strokeDashoffset}
          />
          {drawProg > 0.72 ? <polygon points={headPts} fill="#EF4444" opacity={Math.min(1, (drawProg - 0.72) / 0.25)} /> : null}
        </svg>
      ) : null}

      {isFrozen && label ? (
        <div
          style={{
            position: "absolute",
            top: Math.max(460, circleY - circleR - 145),
            left: 56,
            right: 56,
            opacity: labelOp,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            textAlign: "center",
            gap: 6,
          }}
        >
          <span
            style={{
              backgroundColor: "#FDE047",
              color: INK,
              fontFamily: headingFont,
              fontSize: 42,
              fontWeight: 700,
              padding: "6px 20px 4px",
              letterSpacing: "0.03em",
              boxShadow: "0 8px 24px rgba(0,0,0,0.5)",
            }}
          >
            {label}
          </span>
          {subLabel ? (
            <span
              style={{
                fontFamily: bodyFont,
                fontSize: 28,
                fontWeight: 800,
                color: "#FFFFFF",
                textShadow: "0 3px 12px rgba(0,0,0,0.95)",
              }}
            >
              {subLabel}
            </span>
          ) : null}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};

/* 3. PAPER_STAT — Full-Screen Light Editorial Newspaper Cutout (180° break from dark footage, ZERO glass box) */
export const PaperStatScene: React.FC<HumanSceneProps> = ({ data, headingFont, bodyFont, badgeUrls }) => {
  const frame = useCurrentFrame();
  const kicker = String(data.kicker || "SỐ LIỆU THỰC CHIẾN").toUpperCase();
  const bigStat = String(data.big_stat || "1.29");
  const statUnit = String(data.stat_unit || "BÀN THUA / TRẬN SÂN KHÁCH").toUpperCase();
  const compareStat = String(data.compare_stat || "");
  const compareUnit = String(data.compare_unit || "").toUpperCase();
  const note = String(data.note || "").toUpperCase();
  const badgeSrc = resolveMapAsset(data.badge, badgeUrls);
  const badge2Src = resolveMapAsset(data.badge_right, badgeUrls);

  const lineProg = interpolate(frame, [2, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const underD = "M 20 18 Q 220 8 440 16 T 820 12";
  const evUnder = evolvePath(lineProg, underD);
  const hlScale = interpolate(frame, [4, 14], [0.1, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  return (
    <AbsoluteFill style={{ backgroundColor: PAPER_BG, color: INK, overflow: "hidden" }}>
      {/* Subtle editorial grid rules like print broadsheet */}
      <svg viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.08 }}>
        {[280, 440, 1420, 1520].map((y) => (
          <line key={y} x1={56} y1={y} x2={1024} y2={y} stroke={INK} strokeWidth={3} />
        ))}
        <line x1={56} y1={280} x2={56} y2={1520} stroke={INK} strokeWidth={2} />
        <line x1={1024} y1={280} x2={1024} y2={1520} stroke={INK} strokeWidth={2} />
      </svg>

      {/* Main print layout inside safe [22%..64%] */}
      <div
        style={{
          position: "absolute",
          top: "22%",
          left: 72,
          right: 72,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          textAlign: "center",
          gap: 20,
        }}
      >
        {/* Top masthead rule */}
        <div style={{ width: "100%", borderTop: `4px solid ${INK}`, borderBottom: `2px solid ${INK}`, padding: "10px 0", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          <span style={{ fontFamily: bodyFont, fontSize: 24, fontWeight: 800, letterSpacing: "0.1em", color: CRIMSON }}>
            ● {kicker}
          </span>
          <div style={{ display: "flex", gap: 10, alignItems: "center" }}>
            {badgeSrc ? <Img src={badgeSrc} style={{ width: 42, height: 42, objectFit: "contain" }} /> : null}
            {badge2Src ? <Img src={badge2Src} style={{ width: 42, height: 42, objectFit: "contain" }} /> : null}
          </div>
        </div>

        {/* Giant Print Numeral(s) */}
        {compareStat ? (
          <div style={{ width: "100%", display: "flex", alignItems: "center", justifyContent: "space-around", marginTop: 18 }}>
            <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center" }}>
              <span style={{ fontFamily: headingFont, fontSize: 146, fontWeight: 700, color: INK, lineHeight: 0.92 }}>{bigStat}</span>
              <span style={{ fontFamily: bodyFont, fontSize: 26, fontWeight: 800, color: "#44403C", marginTop: 12 }}>{statUnit}</span>
            </div>
            <div style={{ width: 3, height: 170, backgroundColor: "rgba(20,20,20,0.22)" }} />
            <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center" }}>
              <span style={{ fontFamily: headingFont, fontSize: 146, fontWeight: 700, color: CRIMSON, lineHeight: 0.92 }}>{compareStat}</span>
              <span style={{ fontFamily: bodyFont, fontSize: 26, fontWeight: 800, color: CRIMSON, marginTop: 12 }}>{compareUnit}</span>
            </div>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", marginTop: 14 }}>
            <div style={{ fontFamily: headingFont, fontSize: 210, fontWeight: 700, color: CRIMSON, lineHeight: 0.88, letterSpacing: "-0.02em" }}>
              {bigStat}
            </div>
            <svg viewBox="0 0 840 30" style={{ width: 620, height: 26, marginTop: 6 }}>
              <path d={underD} fill="none" stroke={INK} strokeWidth={8} strokeLinecap="round" strokeDasharray={evUnder.strokeDasharray} strokeDashoffset={evUnder.strokeDashoffset} />
            </svg>
            <div style={{ fontFamily: headingFont, fontSize: 44, fontWeight: 700, color: INK, marginTop: 10, letterSpacing: "0.02em" }}>
              {statUnit}
            </div>
          </div>
        )}

        {/* Hand-drawn yellow highlighter band behind sharp editorial takeaway */}
        {note ? (
          <div style={{ position: "relative", display: "inline-block", marginTop: 18, padding: "10px 26px" }}>
            <div
              style={{
                position: "absolute",
                inset: 0,
                backgroundColor: MARKER_YELLOW,
                transform: `skewX(-5deg) scaleX(${hlScale})`,
                transformOrigin: "left center",
              }}
            />
            <span style={{ position: "relative", fontFamily: bodyFont, fontSize: 32, fontWeight: 800, color: INK }}>
              {note}
            </span>
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

/* 4. EDITORIAL_OUTRO — Clean footage + Broadsheet Newspaper Prediction Slip (discreet soi-kèo + follow CTA, ZERO AI glass box) */
export const EditorialOutroScene: React.FC<HumanSceneProps> = ({ mediaSrc, data, headingFont, bodyFont, badgeUrls }) => {
  const frame = useCurrentFrame();
  const zoom = interpolate(frame, [0, 90], [1.0, 1.03], { extrapolateRight: "clamp" });
  const op = interpolate(frame, [0, 6], [0.45, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const popScale = interpolate(frame, [0, 8], [1.06, 1.0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const hlScale = interpolate(frame, [4, 14], [0.15, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });

  const homeTeam = String(data.home_team || "NEWCASTLE").toUpperCase();
  const awayTeam = String(data.away_team || "MAN CITY").toUpperCase();
  const kicker = String(data.prediction_kicker || "GÓC DỰ ĐOÁN · ĐÔNG TÀ").toUpperCase();
  const predictedScore = String(data.predicted_score || "").trim();
  const pickAngle = String(data.pick_angle || "").trim().toUpperCase();
  const question = String(data.question_cta || "");

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B0E12", overflow: "hidden" }}>
      {mediaSrc ? (
        <OffthreadVideo
          src={mediaSrc}
          muted
          style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${zoom})`, filter: "brightness(0.76) contrast(1.06)" }}
        />
      ) : null}
      <AbsoluteFill
        style={{
          backgroundImage: "linear-gradient(180deg, rgba(0,0,0,0.28) 0%, rgba(0,0,0,0.16) 45%, rgba(0,0,0,0.82) 100%)",
        }}
      />

      {/* Broadsheet Newspaper Prediction Slip inside safe [24%..57%] */}
      <div
        style={{
          position: "absolute",
          top: "24%",
          left: 56,
          right: 56,
          opacity: op,
          transform: `scale(${popScale})`,
          backgroundColor: PAPER_BG,
          border: `3.5px solid ${INK}`,
          boxShadow: `10px 10px 0px ${INK}`,
          padding: "0 0 18px 0",
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          textAlign: "center",
        }}
      >
        {/* Top Crimson Stamp Header */}
        <div
          style={{
            width: "100%",
            backgroundColor: CRIMSON,
            color: "#FFFFFF",
            fontFamily: headingFont,
            fontSize: 28,
            fontWeight: 700,
            letterSpacing: "0.08em",
            padding: "8px 20px",
            boxSizing: "border-box",
            borderBottom: `3px solid ${INK}`,
          }}
        >
          ● {kicker}
        </div>

        {/* Club Crests + Bold Ink Predicted Scoreline */}
        <div
          style={{
            width: "100%",
            padding: "18px 24px 12px",
            boxSizing: "border-box",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 6 }}>
            <ClubCrest src={resolveMapAsset(data.home_badge, badgeUrls)} label={homeTeam} accentColor={INK} size={74} />
            <span style={{ fontFamily: headingFont, fontSize: 30, fontWeight: 700, color: INK }}>{homeTeam}</span>
          </div>

          <div
            style={{
              fontFamily: headingFont,
              fontSize: predictedScore ? 92 : 48,
              fontWeight: 700,
              color: predictedScore ? CRIMSON : INK,
              lineHeight: 0.92,
              letterSpacing: "0.02em",
              padding: "0 8px",
            }}
          >
            {predictedScore || "VS"}
          </div>

          <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 6 }}>
            <ClubCrest src={resolveMapAsset(data.away_badge, badgeUrls)} label={awayTeam} accentColor={INK} size={74} />
            <span style={{ fontFamily: headingFont, fontSize: 30, fontWeight: 700, color: INK }}>{awayTeam}</span>
          </div>
        </div>

        {/* Yellow Hand-Highlighter Discreet Angle Pick */}
        {pickAngle ? (
          <div style={{ position: "relative", display: "inline-block", margin: "2px 20px 10px", padding: "8px 20px" }}>
            <div
              style={{
                position: "absolute",
                inset: 0,
                backgroundColor: MARKER_YELLOW,
                transform: `skewX(-4deg) scaleX(${hlScale})`,
                transformOrigin: "left center",
              }}
            />
            <span style={{ position: "relative", fontFamily: bodyFont, fontSize: 27, fontWeight: 800, color: INK }}>
              {pickAngle}
            </span>
          </div>
        ) : null}

        {/* Bottom Comment & Follow Callout */}
        {question ? (
          <div
            style={{
              width: "90%",
              borderTop: `2px solid rgba(20,20,20,0.22)`,
              paddingTop: 10,
              fontFamily: bodyFont,
              fontSize: 26,
              fontWeight: 800,
              color: INK,
              lineHeight: 1.24,
            }}
          >
            {question}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
