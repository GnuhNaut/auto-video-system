import React from "react";
import { AbsoluteFill, Img } from "remotion";
import type { AutoVideoProps, FontFaceEntry } from "../../types";

/**
 * Dedicated 9:16 Cover Composition (`FootballCover`, 1080x1920, 1 frame).
 *
 * Strictly zero subtitles, zero progress bar, zero scene counter (`01/06`).
 * Full-bleed close-up player photograph + controlled vignette + huge feed-legible
 * center typography (`124-138px` headline in `#FFD43B` with thick black outline + `#E63946` bar).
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

export const FootballCover: React.FC<AutoVideoProps> = ({
  fontUrls,
  thumbnailText,
  coverImageSrc,
  coverData,
}) => {
  const fontFaceCss = buildFontFaceCss(fontUrls);
  const leagueTag = (coverData?.league || "V-LEAGUE").trim().toUpperCase();
  const matchup = (coverData?.matchup || "CAHN vs BẮC NINH").trim().toUpperCase();
  const headline = (thumbnailText || coverData?.headline || "CẦN 5 BÀN").trim().toUpperCase();
  const subhead = (coverData?.subhead || "").trim().toUpperCase();

  // Scale headline between 124px and 138px depending on character length so 2-4 words fill 980px cleanly
  const headlineSize = headline.length <= 10 ? 138 : headline.length <= 13 ? 130 : 124;

  return (
    <AbsoluteFill style={{ backgroundColor: "#080C12", overflow: "hidden" }}>
      {fontFaceCss ? <style>{fontFaceCss}</style> : null}

      {/* Full-bleed sharpest close-up player portrait */}
      {coverImageSrc ? (
        <Img
          src={coverImageSrc}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            objectPosition: "center 24%",
            filter: "contrast(1.12) saturate(1.1)",
          }}
        />
      ) : null}

      {/* Controlled top/bottom dark vignette keeping upper player face bright and center-lower poster legible */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(180deg, rgba(6,9,14,0.52) 0%, rgba(6,9,14,0.06) 28%, rgba(6,9,14,0.48) 54%, rgba(6,9,14,0.90) 80%, rgba(6,9,14,0.96) 100%)",
        }}
      />

      {/* High-Impact Feed-Size Center-Lower Typography Cluster keeping upper player portrait & crest clear */}
      <AbsoluteFill
        style={{
          justifyContent: "flex-end",
          alignItems: "center",
          padding: "160px 48px 300px 48px",
        }}
      >
        <div
          style={{
            width: "100%",
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            textAlign: "center",
            gap: 16,
          }}
        >
          {/* Small League Badge + Matchup */}
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 14,
              backgroundColor: "rgba(10, 14, 20, 0.84)",
              border: "2px solid rgba(255, 255, 255, 0.24)",
              borderRadius: 6,
              padding: "8px 22px 8px 10px",
            }}
          >
            <span
              style={{
                backgroundColor: "#E63946",
                color: "#FFFFFF",
                fontFamily: '"Be Vietnam Pro", sans-serif',
                fontWeight: 800,
                fontSize: 24,
                letterSpacing: "0.06em",
                padding: "5px 14px",
                borderRadius: 4,
              }}
            >
              {leagueTag}
            </span>
            <span
              style={{
                fontFamily: '"Oswald", "Be Vietnam Pro", sans-serif',
                fontWeight: 700,
                fontSize: 38,
                letterSpacing: "0.03em",
                color: "#FFFFFF",
              }}
            >
              {matchup}
            </span>
          </div>

          {/* Giant 124-138px Headline (2-4 words) */}
          <div
            style={{
              fontFamily: '"Be Vietnam Pro", "Oswald", sans-serif',
              fontWeight: 900,
              fontSize: headlineSize,
              lineHeight: 0.98,
              letterSpacing: "-0.01em",
              color: "#FFD43B",
              WebkitTextStroke: "8px #070A0F",
              paintOrder: "stroke fill",
              textShadow: "0 10px 28px rgba(0, 0, 0, 0.96), 0 3px 8px rgba(0, 0, 0, 0.98)",
              padding: "6px 8px",
            }}
          >
            {headline}
          </div>

          {/* Sharp Crimson Accent Bar */}
          <div
            style={{
              width: 260,
              height: 10,
              backgroundColor: "#E63946",
              borderRadius: 2,
            }}
          />

          {/* Subhead (max 5 words, 44px, zero overlap with title) */}
          {subhead ? (
            <div
              style={{
                marginTop: 4,
                fontFamily: '"Be Vietnam Pro", sans-serif',
                fontWeight: 800,
                fontSize: 44,
                lineHeight: 1.18,
                color: "#FFFFFF",
                WebkitTextStroke: "4px #070A0F",
                paintOrder: "stroke fill",
                textShadow: "0 6px 18px rgba(0, 0, 0, 0.95)",
              }}
            >
              {subhead}
            </div>
          ) : null}
        </div>
      </AbsoluteFill>
    </AbsoluteFill>
  );
};
