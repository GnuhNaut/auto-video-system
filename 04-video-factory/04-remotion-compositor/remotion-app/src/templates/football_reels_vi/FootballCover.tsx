import React from "react";
import { AbsoluteFill, Img } from "remotion";
import { ClubCrest } from "../../components/BroadcastMotion";
import type { AutoVideoProps, FontFaceEntry } from "../../types";

/**
 * Magazine-Grade Native-Sharp 1080x1920 Poster Cover (`FootballCover`, v2.1).
 *
 * - Top 58%: Native 16:9 HD action/celebration photograph (`>= 1280px` wide -> downscaled cleanly
 *   into 1080px width for 100% native sharpness, zero upscaling blur), blended smoothly into `#090D16`
 *   between 42% and 58%.
 * - Middle & Lower Zone (`top: 44%` to `82%`):
 *   - Compact league label (`V-LEAGUE · ĐÁ BÙ VÒNG 8`)
 *   - 2 large `96px` real Club Crests flanking crimson `VS`
 *   - Giant 2-line Headline (`144px`, `lineHeight: 0.94`): white Line 1 + slanted crimson `#E11D48` Line 2
 *   - Wide-tracked subhead (`38px`, <= 5 words)
 * - Strictly 0 subtitles, 0 progress bar, 0 scene counters.
 */

function inferFontWeight(stem: string): number {
  const lower = stem.toLowerCase();
  if (lower.includes("black")) return 900;
  if (lower.includes("extrabold")) return 800;
  if (lower.includes("semibold")) return 600;
  if (lower.includes("bold")) return 700;
  if (lower.includes("medium")) return 500;
  if (lower.includes("light")) return 300;
  return 400;
}

function inferCanonicalFamily(stem: string): string | null {
  const compact = stem.toLowerCase().replace(/[^a-z0-9]/g, "");
  if (compact.startsWith("oswald")) return "Oswald";
  if (compact.startsWith("bevietnampro")) return "Be Vietnam Pro";
  return null;
}

function buildFontFaceCss(fontUrls?: FontFaceEntry[]): string {
  if (!fontUrls || fontUrls.length === 0) return "";
  const rules: string[] = [];
  for (const f of fontUrls) {
    const safeFamily = f.family.replace(/"/g, "");
    const safeUrl = f.url.replace(/"/g, "");
    const weight = inferFontWeight(safeFamily);
    rules.push(
      `@font-face { font-family: "${safeFamily}"; src: url("${safeUrl}"); font-weight: ${weight}; font-style: normal; font-display: block; }`
    );
    const canonical = inferCanonicalFamily(safeFamily);
    if (canonical && canonical.toLowerCase() !== safeFamily.toLowerCase()) {
      rules.push(
        `@font-face { font-family: "${canonical}"; src: url("${safeUrl}"); font-weight: ${weight}; font-style: normal; font-display: block; }`
      );
    }
  }
  return rules.join("\n");
}

function resolveBadge(rawRef: string | undefined, badgeUrls?: Record<string, string>): string | undefined {
  if (!rawRef) return undefined;
  if (rawRef.startsWith("http://") || rawRef.startsWith("https://")) return rawRef;
  if (!badgeUrls) return undefined;
  if (badgeUrls[rawRef]) return badgeUrls[rawRef];
  const stem = rawRef.replace(/\.(png|svg|webp)$/i, "").toLowerCase();
  return badgeUrls[stem];
}

export const FootballCover: React.FC<AutoVideoProps> = ({
  fontUrls,
  badgeUrls,
  thumbnailText,
  coverImageSrc,
  coverData,
}) => {
  const fontFaceCss = buildFontFaceCss(fontUrls);
  const league = (coverData?.league || "V-LEAGUE · ĐÁ BÙ VÒNG 8").trim().toUpperCase();
  const homeTeam = (coverData?.home_team || "CAHN").trim().toUpperCase();
  const awayTeam = (coverData?.away_team || "BẮC NINH").trim().toUpperCase();
  const homeColor = coverData?.home_color || "#E11D48";
  const awayColor = coverData?.away_color || "#F59E0B";

  const rawThumb = (thumbnailText || coverData?.headline || "CẦN THẮNG 5 BÀN").trim().toUpperCase();
  const thumbWords = rawThumb.split(/\s+/);
  const headlineTop = (
    coverData?.headline_top ||
    (thumbWords.length >= 3 ? thumbWords.slice(0, 2).join(" ") : rawThumb)
  )
    .trim()
    .toUpperCase();
  const headlineAccent = (
    coverData?.headline_accent ||
    (thumbWords.length >= 3 ? thumbWords.slice(2).join(" ") : "")
  )
    .trim()
    .toUpperCase();
  const subhead = (coverData?.subhead || "BẪY CÁCH BIỆT HÀNG ĐẪY").trim().toUpperCase();

  const homeBadgeSrc = resolveBadge(coverData?.home_badge || "cahn", badgeUrls);
  const awayBadgeSrc = resolveBadge(coverData?.away_badge || "bac_ninh", badgeUrls);

  return (
    <AbsoluteFill style={{ backgroundColor: "#090D16", overflow: "hidden" }}>
      {fontFaceCss ? <style>{fontFaceCss}</style> : null}

      {/* TOP 61%: Native 16:9 HD Action Photo (zero vertical upscale blur) */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          width: "100%",
          height: "61%",
          overflow: "hidden",
        }}
      >
        {coverImageSrc ? (
          <Img
            src={coverImageSrc}
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              objectPosition: "center 24%",
              filter: "contrast(1.08) saturate(1.1)",
            }}
          />
        ) : null}

        {/* Smooth mask fade from 45% -> 61% of full canvas into #090D16 */}
        <AbsoluteFill
          style={{
            backgroundImage:
              "linear-gradient(180deg, rgba(9,13,22,0.28) 0%, rgba(9,13,22,0.0) 24%, rgba(9,13,22,0.08) 58%, rgba(9,13,22,0.74) 78%, #090D16 100%)",
          }}
        />
      </div>

      {/* Lower dark canvas */}
      <div
        style={{
          position: "absolute",
          top: "61%",
          left: 0,
          right: 0,
          bottom: 0,
          backgroundColor: "#090D16",
        }}
      />

      {/* MIDDLE & LOWER POSTER ZONE (49% -> 90%: lowered ~5% to eliminate excess bottom dead space) */}
      <div
        style={{
          position: "absolute",
          top: "49%",
          bottom: "10%",
          left: 48,
          right: 48,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          justifyContent: "space-between",
          textAlign: "center",
          zIndex: 20,
        }}
      >
        {/* 1. Compact League Tag */}
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 12,
            backgroundColor: "rgba(9, 13, 22, 0.88)",
            border: "1.5px solid rgba(255, 255, 255, 0.22)",
            borderRadius: 6,
            padding: "9px 24px",
          }}
        >
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: 2,
              backgroundColor: "#E11D48",
            }}
          />
          <span
            style={{
              fontFamily: '"Be Vietnam Pro", sans-serif',
              fontSize: 24,
              fontWeight: 800,
              color: "#FFFFFF",
              letterSpacing: "0.1em",
            }}
          >
            {league}
          </span>
        </div>

        {/* 2. Face-Off Row with Two Large 96px Real Club Crests */}
        <div
          style={{
            width: "100%",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            gap: 28,
          }}
        >
          <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
            <ClubCrest src={homeBadgeSrc} label={homeTeam} accentColor={homeColor} size={96} surfaceColor="rgba(248, 250, 252, 0.94)" />
            <span
              style={{
                fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
                fontSize: 42,
                fontWeight: 700,
                color: "#FFFFFF",
                letterSpacing: "0.04em",
              }}
            >
              {homeTeam}
            </span>
          </div>

          <div
            style={{
              fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
              fontSize: 54,
              fontWeight: 700,
              color: "#E11D48",
              letterSpacing: "0.04em",
              padding: "0 6px",
            }}
          >
            VS
          </div>

          <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
            <ClubCrest src={awayBadgeSrc} label={awayTeam} accentColor={awayColor} size={96} surfaceColor="rgba(248, 250, 252, 0.94)" />
            <span
              style={{
                fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
                fontSize: 42,
                fontWeight: 700,
                color: "#FFFFFF",
                letterSpacing: "0.04em",
              }}
            >
              {awayTeam}
            </span>
          </div>
        </div>

        {/* 3. Giant 2-Line Headline (144px, lineHeight: 0.94) */}
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 10,
            width: "100%",
          }}
        >
          <div
            style={{
              fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
              fontWeight: 700,
              fontSize: 144,
              lineHeight: 0.94,
              color: "#FFFFFF",
              letterSpacing: "0.01em",
              textShadow: "0 8px 28px rgba(0, 0, 0, 0.9)",
            }}
          >
            {headlineTop}
          </div>

          {headlineAccent ? (
            <div
              style={{
                backgroundColor: "#E11D48",
                padding: "16px 40px 10px",
                transform: "skewX(-7deg)",
                borderRadius: 4,
              }}
            >
              <div
                style={{
                  transform: "skewX(7deg)",
                  fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
                  fontWeight: 700,
                  fontSize: 144,
                  lineHeight: 1.05,
                  color: "#FFFFFF",
                  letterSpacing: "0.02em",
                }}
              >
                {headlineAccent}
              </div>
            </div>
          ) : null}
        </div>

        {/* 4. Wide-Tracked Subhead (<= 5 words, 38px) */}
        {subhead ? (
          <div
            style={{
              fontFamily: '"Be Vietnam Pro", sans-serif',
              fontSize: 38,
              fontWeight: 800,
              color: "rgba(255, 255, 255, 0.90)",
              letterSpacing: "0.12em",
              lineHeight: 1.15,
            }}
          >
            {subhead}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};
