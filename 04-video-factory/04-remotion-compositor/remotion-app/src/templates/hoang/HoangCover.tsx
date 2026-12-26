import React from "react";
import { AbsoluteFill, Img } from "remotion";
import type { AutoVideoProps } from "../../types";
import { HOANG_PALETTE, buildHoangFontCss, resolveHoangAsset } from "./themes";

const CoverCrestShield: React.FC<{ src?: string; label: string; accentColor: string }> = ({ src, label, accentColor }) => (
  <div
    style={{
      width: 100,
      height: 100,
      borderRadius: 20,
      backgroundColor: "rgba(248, 250, 252, 0.96)",
      border: `3px solid ${accentColor}`,
      display: "flex",
      alignItems: "center",
      justifyContent: "center",
      padding: 12,
      boxSizing: "border-box",
      boxShadow: "0 10px 26px rgba(0, 0, 0, 0.5)",
    }}
  >
    {src ? (
      <Img src={src} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
    ) : (
      <span style={{ fontWeight: 800, fontSize: 34, color: HOANG_PALETTE.bgDeep }}>{label.slice(0, 3)}</span>
    )}
  </div>
);

/**
 * Dedicated 9:16 Poster Cover for channel `hoang` (Hoang — So Kè 4 Tuyến 1v1).
 * Native 16:9 HD photo top half + Tactical Cobalt & Amber typography lower half.
 * Strictly 0 subtitles, 0 progress bar, 0 slide counter (`01/04`).
 */
export const HoangCover: React.FC<AutoVideoProps> = ({
  fontUrls,
  badgeUrls,
  thumbnailText,
  coverImageSrc,
  coverData,
}) => {
  const fontCss = buildHoangFontCss(fontUrls);
  const headingFont = '"Oswald", "Be Vietnam Pro", sans-serif';
  const bodyFont = '"Be Vietnam Pro", sans-serif';

  const league = String(coverData?.league || "PREMIER LEAGUE").toUpperCase();
  const homeTeam = String(coverData?.home_team || "CHELSEA").toUpperCase();
  const awayTeam = String(coverData?.away_team || "ASTON VILLA").toUpperCase();
  const homeBadge = resolveHoangAsset(coverData?.home_badge, badgeUrls);
  const awayBadge = resolveHoangAsset(coverData?.away_badge, badgeUrls);

  const rawThumb = String(thumbnailText || coverData?.headline || "AI HƠN AI").trim().toUpperCase();
  const parts = rawThumb.split(/\s+/);
  const headTop = String(coverData?.headline_top || (parts.length >= 2 ? parts.slice(0, Math.ceil(parts.length / 2)).join(" ") : rawThumb)).toUpperCase();
  const headAccent = String(coverData?.headline_accent || (parts.length >= 2 ? parts.slice(Math.ceil(parts.length / 2)).join(" ") : "")).toUpperCase();
  const subhead = String(coverData?.subhead || "SO KÈ 4 TUYẾN 1V1").toUpperCase();

  return (
    <AbsoluteFill style={{ backgroundColor: HOANG_PALETTE.bgDeep, color: HOANG_PALETTE.inkLight, overflow: "hidden" }}>
      {fontCss ? <style>{fontCss}</style> : null}

      {/* Top 56%: Crisp Native 16:9 HD Photo with angled Cobalt broadcast edge */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: "56%",
          overflow: "hidden",
          clipPath: "polygon(0 0, 100% 0, 100% 90%, 0 100%)",
        }}
      >
        {coverImageSrc ? (
          <Img
            src={coverImageSrc}
            style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 20%", filter: "contrast(1.06) saturate(1.08)" }}
          />
        ) : null}
        <AbsoluteFill
          style={{ backgroundImage: "linear-gradient(180deg, rgba(8,18,36,0.46) 0%, rgba(8,18,36,0.05) 36%, rgba(8,18,36,0.55) 100%)" }}
        />
      </div>

      {/* Top Masthead: HOANG + League Badge */}
      <div style={{ position: "absolute", top: 64, left: 56, right: 56, display: "flex", alignItems: "center", justifyContent: "space-between", zIndex: 25 }}>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
          <div style={{ width: 12, height: 34, backgroundColor: HOANG_PALETTE.cobalt, borderRadius: 2 }} />
          <span style={{ fontFamily: headingFont, fontSize: 36, fontWeight: 700, letterSpacing: "0.1em", color: "#FFFFFF", textShadow: "0 2px 10px rgba(0,0,0,0.9)" }}>
            HOANG
          </span>
        </div>
        <span style={{ backgroundColor: HOANG_PALETTE.amber, color: HOANG_PALETTE.bgDeep, fontFamily: bodyFont, fontSize: 20, fontWeight: 800, padding: "6px 16px", borderRadius: 4, letterSpacing: "0.06em" }}>
          {league}
        </span>
      </div>

      {/* Lower Tactical Cobalt & Amber Poster Zone */}
      <div
        style={{
          position: "absolute",
          top: "52%",
          bottom: "7%",
          left: 56,
          right: 56,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "space-between",
          textAlign: "center",
          zIndex: 20,
        }}
      >
        {/* Opposing Club Crests on crisp light broadcast shields */}
        <div style={{ width: "100%", display: "flex", alignItems: "center", justifyContent: "center", gap: 32 }}>
          <CoverCrestShield src={homeBadge} label={homeTeam} accentColor={HOANG_PALETTE.cobalt} />
          <span style={{ fontFamily: headingFont, fontSize: 48, fontWeight: 700, color: HOANG_PALETTE.amber }}>VS</span>
          <CoverCrestShield src={awayBadge} label={awayTeam} accentColor={HOANG_PALETTE.amber} />
        </div>

        {/* 4 Tactical Line Badges (Visual signature of Hoang) */}
        <div style={{ display: "flex", alignItems: "center", justifyContent: "center", gap: 12 }}>
          {["THỦ MÔN", "HÀNG THỦ", "TUYẾN GIỮA", "HÀNG CÔNG"].map((lbl) => (
            <span
              key={lbl}
              style={{
                backgroundColor: "rgba(14, 165, 233, 0.16)",
                border: `1.5px solid ${HOANG_PALETTE.cobalt}`,
                color: HOANG_PALETTE.inkLight,
                fontFamily: bodyFont,
                fontSize: 19,
                fontWeight: 800,
                padding: "6px 14px",
                borderRadius: 4,
              }}
            >
              {lbl}
            </span>
          ))}
        </div>

        {/* Giant Feed-Readable Headline (<= 3 words total) */}
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
          <div style={{ fontFamily: headingFont, fontWeight: 700, fontSize: 132, lineHeight: 0.96, color: "#FFFFFF" }}>
            {headTop}
          </div>
          {headAccent ? (
            <div style={{ backgroundColor: HOANG_PALETTE.cobalt, padding: "26px 40px 12px", transform: "skewX(-5deg)", borderRadius: 6 }}>
              <div style={{ transform: "skewX(5deg)", fontFamily: headingFont, fontWeight: 700, fontSize: 132, lineHeight: 1.05, color: HOANG_PALETTE.bgDeep }}>
                {headAccent}
              </div>
            </div>
          ) : null}
        </div>

        {/* Amber Subhead Strip */}
        {subhead ? (
          <div style={{ backgroundColor: HOANG_PALETTE.amber, color: HOANG_PALETTE.bgDeep, fontFamily: bodyFont, fontSize: 30, fontWeight: 800, padding: "8px 26px", borderRadius: 4, letterSpacing: "0.04em" }}>
            {subhead}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
