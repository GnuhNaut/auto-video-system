import React from "react";
import { AbsoluteFill, Img } from "remotion";
import { ClubCrest } from "../../components/BroadcastMotion";
import type { AutoVideoProps } from "../../types";
import { buildDongTaFontCss, getDongTaTheme, resolveMapAsset } from "./themes";

/**
 * Rotating 3-Variant Magazine Poster Cover for `dong_ta` (1080x1920, Native-Sharp 16:9 HD Photo).
 * Variants: `split_slash` | `pitch_spotlight` | `stat_poster`.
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
  const variant = String(channelPayload?.cover_variant || "split_slash");

  const league = String(coverData?.league || "BÓNG ĐÁ CHÂU ÂU").toUpperCase();
  const homeTeam = String(coverData?.home_team || "INTER").toUpperCase();
  const awayTeam = String(coverData?.away_team || "LAZIO").toUpperCase();
  const homeBadge = resolveMapAsset(coverData?.home_badge, badgeUrls);
  const awayBadge = resolveMapAsset(coverData?.away_badge, badgeUrls);
  const avatarSrc = resolveMapAsset("dong_ta_avatar", brandingUrls);

  const rawThumb = String(thumbnailText || coverData?.headline || "ĐỨT TRỤC DỌC").trim().toUpperCase();
  const parts = rawThumb.split(/\s+/);
  const headTop = String(coverData?.headline_top || (parts.length >= 3 ? parts.slice(0, 2).join(" ") : rawThumb)).toUpperCase();
  const headAccent = String(coverData?.headline_accent || (parts.length >= 3 ? parts.slice(2).join(" ") : "")).toUpperCase();
  const subhead = String(coverData?.subhead || "").toUpperCase();
  const crowdQuote = String((channelPayload?.crowd_view as Record<string, unknown> | undefined)?.text || "");

  const BrandPill = (
    <div
      style={{
        display: "inline-flex",
        alignItems: "center",
        gap: 12,
        backgroundColor: "rgba(9, 13, 22, 0.86)",
        border: `1.5px solid ${theme.primary}`,
        borderRadius: 999,
        padding: "6px 22px 6px 8px",
      }}
    >
      {avatarSrc ? (
        <Img src={avatarSrc} style={{ width: 46, height: 46, borderRadius: "50%", objectFit: "cover", border: `2px solid ${theme.primary}` }} />
      ) : null}
      <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 28, fontWeight: 700, color: "#FFFFFF", letterSpacing: "0.06em" }}>
        ĐÔNG TÀ
      </span>
      <span style={{ fontFamily: '"Be Vietnam Pro", sans-serif', fontSize: 20, fontWeight: 800, color: theme.primary }}>
        · {league}
      </span>
    </div>
  );

  return (
    <AbsoluteFill style={{ backgroundColor: theme.deepBg, overflow: "hidden" }}>
      {fontCss ? <style>{fontCss}</style> : null}

      {/* TOP NATIVE 16:9 HD PHOTO (zero vertical upscale blur) */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: variant === "stat_poster" ? "54%" : "58%",
          overflow: "hidden",
          clipPath: variant === "split_slash" ? "polygon(0 0, 100% 0, 100% 88%, 0 100%)" : undefined,
        }}
      >
        {coverImageSrc ? (
          <Img
            src={coverImageSrc}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              objectPosition: "center 22%",
              filter: "contrast(1.08) saturate(1.08)",
            }}
          />
        ) : null}
        <AbsoluteFill
          style={{
            backgroundImage: `linear-gradient(180deg, rgba(8,12,18,0.45) 0%, rgba(8,12,18,0.05) 30%, rgba(8,12,18,0.18) 65%, ${theme.deepBg} 100%)`,
          }}
        />
        {variant === "pitch_spotlight" ? (
          <svg viewBox="0 0 1080 1080" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.25 }}>
            <rect x={48} y={130} width={984} height={780} fill="none" stroke={theme.primary} strokeWidth={3} />
            <circle cx={540} cy={520} r={180} fill="none" stroke={theme.primary} strokeWidth={3} />
            <line x1={48} y1={520} x2={1032} y2={520} stroke={theme.primary} strokeWidth={3} />
          </svg>
        ) : null}
      </div>

      {/* Top Brand Pill */}
      <div style={{ position: "absolute", top: 68, left: 48, right: 48, display: "flex", justifyContent: "center", zIndex: 25 }}>
        {BrandPill}
      </div>

      {/* LOWER MAGAZINE POSTER CONTENT (49% -> 91%) */}
      <div
        style={{
          position: "absolute",
          top: "49%",
          bottom: "9%",
          left: 52,
          right: 52,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "space-between",
          textAlign: "center",
          zIndex: 20,
        }}
      >
        {/* Club Crests Face-off */}
        <div style={{ width: "100%", display: "flex", alignItems: "center", justifyContent: "center", gap: 30 }}>
          <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
            <ClubCrest src={homeBadge} label={homeTeam} accentColor={theme.primary} size={92} />
            <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 38, fontWeight: 700, color: "#FFFFFF" }}>{homeTeam}</span>
          </div>
          <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 52, fontWeight: 700, color: theme.alert }}>VS</span>
          <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 8 }}>
            <ClubCrest src={awayBadge} label={awayTeam} accentColor={theme.highlight} size={92} />
            <span style={{ fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif', fontSize: 38, fontWeight: 700, color: "#FFFFFF" }}>{awayTeam}</span>
          </div>
        </div>

        {/* Variant-specific accent row */}
        {variant === "split_slash" && crowdQuote ? (
          <div style={{ position: "relative", padding: "8px 16px" }}>
            <span style={{ fontFamily: '"Be Vietnam Pro", sans-serif', fontSize: 30, fontWeight: 800, color: "#94A3B8" }}>
              “{crowdQuote}”
            </span>
            <svg viewBox="0 0 880 60" style={{ position: "absolute", inset: 0, width: "100%", height: "100%" }}>
              <path d="M 10 42 Q 420 14 870 28" fill="none" stroke={theme.alert} strokeWidth={8} strokeLinecap="round" />
            </svg>
          </div>
        ) : null}

        {/* Giant 2-Line Headline (diacritic-safe top padding >= 16px) */}
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
          <div
            style={{
              fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
              fontWeight: 700,
              fontSize: variant === "stat_poster" ? 156 : 132,
              lineHeight: 0.96,
              color: "#FFFFFF",
              textShadow: "0 8px 28px rgba(0,0,0,0.92)",
            }}
          >
            {headTop}
          </div>
          {headAccent ? (
            <div
              style={{
                backgroundColor: theme.alert,
                padding: "16px 38px 10px",
                transform: "skewX(-6deg)",
                borderRadius: 6,
                border: `2px solid ${theme.primary}`,
              }}
            >
              <div
                style={{
                  transform: "skewX(6deg)",
                  fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
                  fontWeight: 700,
                  fontSize: 132,
                  lineHeight: 1.05,
                  color: "#FFFFFF",
                }}
              >
                {headAccent}
              </div>
            </div>
          ) : null}
        </div>

        {subhead ? (
          <div style={{ fontFamily: '"Be Vietnam Pro", sans-serif', fontSize: 36, fontWeight: 800, color: theme.highlight, letterSpacing: "0.08em" }}>
            {subhead}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
