import React from "react";
import { AbsoluteFill, Img } from "remotion";
import { ClubCrest } from "../../components/BroadcastMotion";
import type { AutoVideoProps } from "../../types";
import { buildDongTaFontCss, getDongTaTheme, resolveMapAsset } from "./themes";

/**
 * Editorial Magazine Poster Cover for `dong_ta` (1080x1920, Native-Sharp 16:9 HD Photo).
 * Supports `editorial_print` (warm broadsheet paper `#F4EFE6` — 180° opposite of dark `football_reels_vi`),
 * plus `split_slash`, `pitch_spotlight`, `stat_poster`.
 * Strictly 0 subtitles, 0 progress bar, 0 scene counter.
 */
export const DongTaCover: React.FC<AutoVideoProps> = ({
  fontUrls,
  badgeUrls,
  brandingUrls,
  thumbnailText,
  coverImageSrc,
  coverData,
  channelPayload,
}) => {
  const fontCss = buildDongTaFontCss(fontUrls);
  const theme = getDongTaTheme(channelPayload?.theme_id);
  const variant = String(channelPayload?.cover_variant || "editorial_print");

  const league = String(coverData?.league || "PREMIER LEAGUE").toUpperCase();
  const homeTeam = String(coverData?.home_team || "NEWCASTLE").toUpperCase();
  const awayTeam = String(coverData?.away_team || "MAN CITY").toUpperCase();
  const homeBadge = resolveMapAsset(coverData?.home_badge, badgeUrls);
  const awayBadge = resolveMapAsset(coverData?.away_badge, badgeUrls);
  const avatarSrc = resolveMapAsset("dong_ta_avatar", brandingUrls);

  const rawThumb = String(thumbnailText || coverData?.headline || "HỞ SƯỜN SÂN KHÁCH").trim().toUpperCase();
  const parts = rawThumb.split(/\s+/);
  const headTop = String(coverData?.headline_top || (parts.length >= 3 ? parts.slice(0, 2).join(" ") : rawThumb)).toUpperCase();
  const headAccent = String(coverData?.headline_accent || (parts.length >= 3 ? parts.slice(2).join(" ") : "")).toUpperCase();
  const subhead = String(coverData?.subhead || "").toUpperCase();

  // Default Human-Editor Broadsheet Magazine Print Cover (Warm Cream Paper `#F4EFE6` + Ink Black `#141414` + Crimson `#C81E1E`)
  if (variant === "editorial_print") {
    const PAPER = "#F4EFE6";
    const INK = "#141414";
    const CRIMSON = "#C81E1E";
    return (
      <AbsoluteFill style={{ backgroundColor: PAPER, color: INK, overflow: "hidden" }}>
        {fontCss ? <style>{fontCss}</style> : null}

        {/* Top 56%: Crisp Native 16:9 HD Photo with diagonal editorial magazine cut */}
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            width: "100%",
            height: "57%",
            overflow: "hidden",
            clipPath: "polygon(0 0, 100% 0, 100% 91%, 0 100%)",
          }}
        >
          {coverImageSrc ? (
            <Img
              src={coverImageSrc}
              style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 22%", filter: "contrast(1.06) saturate(1.08)" }}
            />
          ) : null}
          <AbsoluteFill
            style={{ backgroundImage: "linear-gradient(180deg, rgba(0,0,0,0.42) 0%, rgba(0,0,0,0.0) 32%, rgba(0,0,0,0.18) 100%)" }}
          />
        </div>

        {/* Clean Top Editorial Masthead */}
        <div style={{ position: "absolute", top: 64, left: 56, right: 56, display: "flex", alignItems: "center", justifyContent: "space-between", zIndex: 25 }}>
          <div style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
            {avatarSrc ? <Img src={avatarSrc} style={{ width: 44, height: 44, borderRadius: "50%", objectFit: "cover", border: "2px solid #FFFFFF" }} /> : null}
            <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 30, fontWeight: 700, color: "#FFFFFF", letterSpacing: "0.08em", textShadow: "0 2px 10px rgba(0,0,0,0.9)" }}>
              ĐÔNG TÀ
            </span>
          </div>
          <span style={{ backgroundColor: CRIMSON, color: "#FFFFFF", fontFamily: '"Be Vietnam Pro", sans-serif', fontSize: 20, fontWeight: 800, padding: "6px 16px", letterSpacing: "0.06em" }}>
            {league}
          </span>
        </div>

        {/* Lower Broadsheet Magazine Typography Zone (54% -> 92%) */}
        <div
          style={{
            position: "absolute",
            top: "54%",
            bottom: "7%",
            left: 58,
            right: 58,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "space-between",
            textAlign: "center",
            zIndex: 20,
          }}
        >
          {/* Club Crests + Matchup on clean ink rule */}
          <div style={{ width: "100%", borderTop: `3px solid ${INK}`, borderBottom: `2px solid rgba(20,20,20,0.22)`, padding: "14px 0", display: "flex", alignItems: "center", justifyContent: "space-around" }}>
            <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
              {homeBadge ? <Img src={homeBadge} style={{ width: 72, height: 72, objectFit: "contain" }} /> : null}
              <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 40, fontWeight: 700, color: INK }}>{homeTeam}</span>
            </div>
            <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 36, fontWeight: 700, color: CRIMSON }}>VS</span>
            <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
              <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 40, fontWeight: 700, color: INK }}>{awayTeam}</span>
              {awayBadge ? <Img src={awayBadge} style={{ width: 72, height: 72, objectFit: "contain" }} /> : null}
            </div>
          </div>

          {/* Bold Print Headline + Yellow/Crimson Marker Emphasis (diacritic-safe padding) */}
          <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 12 }}>
            <div style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontWeight: 700, fontSize: 134, lineHeight: 0.96, color: INK, letterSpacing: "0.01em" }}>
              {headTop}
            </div>
            {headAccent ? (
              <div style={{ backgroundColor: CRIMSON, padding: "18px 42px 10px", transform: "skewX(-5deg)" }}>
                <div style={{ transform: "skewX(5deg)", fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontWeight: 700, fontSize: 134, lineHeight: 1.05, color: "#FFFFFF" }}>
                  {headAccent}
                </div>
              </div>
            ) : null}
          </div>

          {/* Sharp Editorial Kicker on Yellow Highlighter */}
          {subhead ? (
            <div style={{ backgroundColor: "#FDE047", padding: "10px 26px", borderLeft: `6px solid ${INK}` }}>
              <span style={{ fontFamily: '"Be Vietnam Pro", sans-serif', fontSize: 32, fontWeight: 800, color: INK, letterSpacing: "0.04em" }}>
                {subhead}
              </span>
            </div>
          ) : null}
        </div>
      </AbsoluteFill>
    );
  }

  // Fallback variants (`split_slash` / `pitch_spotlight` / `stat_poster`)
  return (
    <AbsoluteFill style={{ backgroundColor: theme.deepBg, overflow: "hidden" }}>
      {fontCss ? <style>{fontCss}</style> : null}
      <div style={{ position: "absolute", top: 0, left: 0, width: "100%", height: "58%", overflow: "hidden", clipPath: variant === "split_slash" ? "polygon(0 0, 100% 0, 100% 88%, 0 100%)" : undefined }}>
        {coverImageSrc ? <Img src={coverImageSrc} style={{ width: "100%", height: "100%", objectFit: "cover", objectPosition: "center 22%" }} /> : null}
        <AbsoluteFill style={{ backgroundImage: `linear-gradient(180deg, rgba(8,12,18,0.45) 0%, rgba(8,12,18,0.05) 30%, ${theme.deepBg} 100%)` }} />
      </div>
      <div style={{ position: "absolute", top: "49%", bottom: "9%", left: 52, right: 52, display: "flex", flexDirection: "column", alignItems: "center", justifyContent: "space-between", textAlign: "center", zIndex: 20 }}>
        <div style={{ width: "100%", display: "flex", alignItems: "center", justifyContent: "center", gap: 30 }}>
          <ClubCrest src={homeBadge} label={homeTeam} accentColor={theme.primary} size={92} />
          <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 52, fontWeight: 700, color: theme.alert }}>VS</span>
          <ClubCrest src={awayBadge} label={awayTeam} accentColor={theme.highlight} size={92} />
        </div>
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
          <div style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontWeight: 700, fontSize: 132, lineHeight: 0.96, color: "#FFFFFF" }}>{headTop}</div>
          {headAccent ? (
            <div style={{ backgroundColor: theme.alert, padding: "16px 38px 10px", transform: "skewX(-6deg)", borderRadius: 6 }}>
              <div style={{ transform: "skewX(6deg)", fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontWeight: 700, fontSize: 132, lineHeight: 1.05, color: "#FFFFFF" }}>{headAccent}</div>
            </div>
          ) : null}
        </div>
        {subhead ? <div style={{ fontFamily: '"Be Vietnam Pro", sans-serif', fontSize: 34, fontWeight: 800, color: theme.highlight }}>{subhead}</div> : null}
      </div>
    </AbsoluteFill>
  );
};
