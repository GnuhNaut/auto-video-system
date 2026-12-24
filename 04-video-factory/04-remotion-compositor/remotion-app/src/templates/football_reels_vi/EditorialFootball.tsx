import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Img,
  Loop,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type {
  AutoVideoProps,
  BrandDnaData,
  FontFaceEntry,
  SceneCardMeta,
  TimelineSubtitleTrack,
  WordTimingEntry,
} from "../../types";

/**
 * Editorial Sports Broadcast template for `football_reels_vi` (v1.2 — Visual Standards Compliant).
 *
 * - Strictly ZERO fixed header bar (`LPBANK V-LEAGUE ... | 01/06` removed).
 * - Strictly ZERO oversized black box covering 35% of screen (footage occupies >= 80% of frame).
 * - Compact translucent data overlay at `top: 195px` (<= 20% height, `rgba(10,14,20,0.72)` + `blur(6px)`):
 *   4 streamlined types: `matchup_pill`, `stat_strip`, `key_factor` (max 3 items), `score_stamp`.
 * - Borderless centered Karaoke subtitles (`left: 64px`, `right: 64px`, `bottom: 350px`, `textAlign: "center"`):
 *   ZERO background box, ZERO left red bar; `58px` `Be Vietnam Pro ExtraBold`, `#FFFFFF`,
 *   `WebkitTextStroke: "3px #0A0D12"`, `paintOrder: "stroke fill"`, `textShadow: "0 4px 14px rgba(0,0,0,0.92)"`,
 *   grouped 5-7 words/beat in 1-2 balanced lines, live spoken word highlighted in `#FFD43B`.
 */

type ResolvedTheme = {
  bg: string;
  overlayBg: string;
  pillBg: string;
  border: string;
  primaryText: string;
  secondaryText: string;
  accent: string;
  gold: string;
  headingFont: string;
  bodyFont: string;
  subtitleFont: string;
};

type StatMetricItem = {
  label: string;
  value: string;
  highlight?: "gold" | "crimson" | "neutral" | string;
};

type DisplayData = {
  card_type?: "matchup_pill" | "stat_strip" | "key_factor" | "score_stamp" | string;
  league?: string;
  venue?: string;
  eyebrow?: string;
  home_team?: string;
  away_team?: string;
  home_note?: string;
  away_note?: string;
  badge?: string;
  metrics?: StatMetricItem[];
  takeaway?: string;
  title?: string;
  items?: string[];
  home_score?: number | string;
  away_score?: number | string;
  verdict?: string;
};

function buildFontStack(primary: string | undefined, fallback: string): string {
  const cleaned = (primary || "").replace(/"/g, "").trim();
  if (!cleaned) return fallback;
  if (fallback.toLowerCase().includes(`"${cleaned.toLowerCase()}"`)) return fallback;
  return `"${cleaned}", ${fallback}`;
}

function resolveTheme(brandDna: BrandDnaData): ResolvedTheme {
  const p = brandDna.color_palette;
  const t = brandDna.typography;

  return {
    bg: p?.background || "#080C12",
    overlayBg: "rgba(10, 14, 20, 0.72)",
    pillBg: "rgba(255, 255, 255, 0.08)",
    border: "rgba(255, 255, 255, 0.18)",
    primaryText: "#FFFFFF",
    secondaryText: "#E2E8F0",
    accent: p?.accent || "#E63946",
    gold: "#FFD43B",
    headingFont: buildFontStack(
      t?.heading_font || "Oswald",
      '"Oswald", "Be Vietnam Pro", sans-serif'
    ),
    bodyFont: buildFontStack(
      t?.body_font || "Be Vietnam Pro",
      '"Be Vietnam Pro", "Segoe UI", sans-serif'
    ),
    subtitleFont: buildFontStack(
      t?.subtitle_font || "Be Vietnam Pro",
      '"Be Vietnam Pro", "Segoe UI", sans-serif'
    ),
  };
}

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

/* ===========================
 * KARAOKE BEAT GROUPING (5-7 words/beat, 1-2 balanced lines, zero 2-3 word fragments)
 * =========================== */

type KaraokeBeat = {
  words: WordTimingEntry[];
  startSec: number;
  endSec: number;
};

function buildKaraokeBeats(
  alignmentWords: WordTimingEntry[] | undefined,
  subtitles: TimelineSubtitleTrack[],
  fps: number,
  totalFrames: number
): KaraokeBeat[] {
  const totalSec = totalFrames / Math.max(1, fps);

  if (alignmentWords && alignmentWords.length > 0) {
    const beats: KaraokeBeat[] = [];
    let current: WordTimingEntry[] = [];

    const flush = () => {
      if (current.length === 0) return;
      beats.push({
        words: current,
        startSec: current[0].start,
        endSec: current[current.length - 1].end,
      });
      current = [];
    };

    const isStrongEnd = (w: string) => /[.?!;:]$/.test(w);
    const isAnyPunct = (w: string) => /[.?!;:,]$/.test(w);

    for (let i = 0; i < alignmentWords.length; i++) {
      const w = alignmentWords[i];
      current.push(w);
      const next = i + 1 < alignmentWords.length ? alignmentWords[i + 1] : null;
      const remaining = alignmentWords.length - 1 - i;

      if (isStrongEnd(w.word) && current.length >= 4) {
        flush();
      } else if (w.word.endsWith(",") && current.length >= 5) {
        flush();
      } else if (current.length >= 7) {
        flush();
      } else if (current.length === 6) {
        if (next && isAnyPunct(next.word)) {
          continue;
        }
        if (remaining >= 4) {
          flush();
        }
      } else if (current.length === 5 && remaining >= 5 && isAnyPunct(w.word)) {
        flush();
      }
    }
    flush();

    // Merge any short (< 4 words) fragment into adjacent beat so beats stay balanced (5-7 words)
    for (let k = beats.length - 1; k > 0; k--) {
      if (beats[k].words.length <= 3 && beats[k - 1].words.length + beats[k].words.length <= 8) {
        beats[k - 1].words = [...beats[k - 1].words, ...beats[k].words];
        beats[k - 1].endSec = beats[k].endSec;
        beats.splice(k, 1);
      }
    }
    if (beats.length >= 2 && beats[0].words.length <= 3 && beats[0].words.length + beats[1].words.length <= 8) {
      beats[1].words = [...beats[0].words, ...beats[1].words];
      beats[1].startSec = beats[0].startSec;
      beats.shift();
    }

    if (beats.length > 0) {
      beats[beats.length - 1].endSec = Math.max(beats[beats.length - 1].endSec, totalSec);
    }
    return beats;
  }

  // Fallback from timeline.subtitles
  const fallback = subtitles.map((sub) => {
    const tokens = sub.text.trim().split(/\s+/).filter(Boolean);
    const startSec = sub.start_frame / fps;
    const endSec = Math.max(startSec + 0.1, sub.end_frame / fps);
    const step = (endSec - startSec) / Math.max(1, tokens.length);
    return {
      words: tokens.map((tok, idx) => ({
        word: tok,
        start: startSec + idx * step,
        end: startSec + (idx + 1) * step,
      })),
      startSec,
      endSec,
    };
  });
  if (fallback.length > 0) {
    fallback[fallback.length - 1].endSec = Math.max(fallback[fallback.length - 1].endSec, totalSec);
  }
  return fallback;
}

/* ===========================
 * LAYER 0: FULL-BLEED CLOSE-UP FOOTAGE (>= 80% unobstructed screen)
 * =========================== */

const FootageBackdrop: React.FC<{
  card: SceneCardMeta;
  durationInFrames: number;
  fps: number;
}> = ({ card, durationInFrames, fps }) => {
  const frame = useCurrentFrame();
  const slowZoom = interpolate(frame, [0, Math.max(1, durationInFrames)], [1.0, 1.045], {
    extrapolateRight: "clamp",
  });

  const clipFrames = Math.max(
    fps * 2,
    Math.round(((card.clip_seconds && card.clip_seconds > 1 ? card.clip_seconds : 4.0) - 0.1) * fps)
  );

  return (
    <AbsoluteFill style={{ backgroundColor: "#080C12", overflow: "hidden" }}>
      {card.asset_type === "footage" && card.media_src ? (
        <Loop durationInFrames={clipFrames}>
          <OffthreadVideo
            src={card.media_src}
            muted
            style={{
              width: "100%",
              height: "100%",
              objectFit: "cover",
              transform: `scale(${slowZoom})`,
            }}
          />
        </Loop>
      ) : card.asset_type === "image" && card.media_src ? (
        <Img
          src={card.media_src}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${slowZoom})`,
          }}
        />
      ) : null}

      {/* Light, clean vignette only at top/bottom edges so center pitch & players stay crisp and bright */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(180deg, rgba(6,10,16,0.46) 0%, rgba(6,10,16,0.10) 28%, rgba(6,10,16,0.06) 56%, rgba(6,10,16,0.68) 84%, rgba(6,10,16,0.84) 100%)",
        }}
      />
    </AbsoluteFill>
  );
};

/* ===========================
 * LAYER 1: MINIMALIST COMPACT OVERLAY AT top: 195px (<= 20% height)
 * =========================== */

const CompactOverlayShell: React.FC<{
  accentColor: string;
  theme: ResolvedTheme;
  children: React.ReactNode;
}> = ({ accentColor, theme, children }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const enter = spring({
    frame,
    fps,
    config: { damping: 200, stiffness: 280, mass: 0.65 },
  });
  const translateY = interpolate(enter, [0, 1], [8, 0]);
  const opacity = interpolate(frame, [0, Math.max(1, Math.round(fps * 0.1))], [0.92, 1], {
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        width: "100%",
        maxHeight: 370,
        overflow: "hidden",
        backgroundColor: theme.overlayBg,
        backdropFilter: "blur(6px)",
        WebkitBackdropFilter: "blur(6px)",
        border: `1px solid ${theme.border}`,
        borderTop: `4px solid ${accentColor}`,
        borderRadius: 8,
        padding: "16px 22px",
        display: "flex",
        flexDirection: "column",
        gap: 10,
        opacity,
        transform: `translateY(${translateY}px)`,
      }}
    >
      {children}
    </div>
  );
};

const MatchupPillOverlay: React.FC<{
  headline: string;
  data: DisplayData;
  theme: ResolvedTheme;
}> = ({ headline, data, theme }) => {
  const home = data.home_team || "CAHN";
  const away = data.away_team || "BẮC NINH";
  const badge = data.badge || headline;

  return (
    <CompactOverlayShell accentColor={theme.accent} theme={theme}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
        <span
          style={{
            backgroundColor: theme.accent,
            color: "#FFFFFF",
            fontFamily: theme.bodyFont,
            fontSize: 18,
            fontWeight: 800,
            padding: "3px 10px",
            borderRadius: 4,
            letterSpacing: "0.05em",
            textTransform: "uppercase",
          }}
        >
          {data.league || "V-LEAGUE · ĐÁ BÙ V8"}
        </span>
        {data.venue ? (
          <span
            style={{
              fontFamily: theme.bodyFont,
              fontSize: 19,
              fontWeight: 700,
              color: theme.secondaryText,
            }}
          >
            {data.venue}
          </span>
        ) : null}
      </div>

      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 12 }}>
        <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
          <span
            style={{
              fontFamily: theme.headingFont,
              fontSize: 46,
              fontWeight: 700,
              color: "#FFFFFF",
              lineHeight: 1,
              textTransform: "uppercase",
            }}
          >
            {home}
          </span>
          {data.home_note ? (
            <span style={{ fontFamily: theme.bodyFont, fontSize: 20, fontWeight: 800, color: theme.gold }}>
              {data.home_note}
            </span>
          ) : null}
        </div>

        <span
          style={{
            fontFamily: theme.headingFont,
            fontSize: 26,
            fontWeight: 700,
            color: theme.accent,
            padding: "2px 10px",
            backgroundColor: theme.pillBg,
            borderRadius: 4,
          }}
        >
          VS
        </span>

        <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
          {data.away_note ? (
            <span style={{ fontFamily: theme.bodyFont, fontSize: 20, fontWeight: 700, color: theme.secondaryText }}>
              {data.away_note}
            </span>
          ) : null}
          <span
            style={{
              fontFamily: theme.headingFont,
              fontSize: 46,
              fontWeight: 700,
              color: "#FFFFFF",
              lineHeight: 1,
              textTransform: "uppercase",
            }}
          >
            {away}
          </span>
        </div>
      </div>

      {badge ? (
        <div
          style={{
            backgroundColor: "rgba(230, 57, 70, 0.22)",
            borderLeft: `4px solid ${theme.gold}`,
            padding: "6px 14px",
            fontFamily: theme.bodyFont,
            fontSize: 23,
            fontWeight: 800,
            color: theme.gold,
            textTransform: "uppercase",
          }}
        >
          {badge}
        </div>
      ) : null}
    </CompactOverlayShell>
  );
};

const StatStripOverlay: React.FC<{
  headline: string;
  data: DisplayData;
  theme: ResolvedTheme;
}> = ({ headline, data, theme }) => {
  const metrics = Array.isArray(data.metrics) ? data.metrics.slice(0, 3) : [];

  return (
    <CompactOverlayShell accentColor={theme.gold} theme={theme}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 10 }}>
        <span
          style={{
            fontFamily: theme.bodyFont,
            fontSize: 20,
            fontWeight: 800,
            color: theme.gold,
            letterSpacing: "0.04em",
            textTransform: "uppercase",
          }}
        >
          {data.eyebrow || headline}
        </span>
      </div>

      {metrics.length > 0 ? (
        <div style={{ display: "flex", gap: 10, width: "100%" }}>
          {metrics.map((m, idx) => {
            const valColor =
              m.highlight === "gold"
                ? theme.gold
                : m.highlight === "crimson"
                  ? "#FF6B78"
                  : "#FFFFFF";
            return (
              <div
                key={`${m.label}-${idx}`}
                style={{
                  flex: 1,
                  backgroundColor: theme.pillBg,
                  border: `1px solid ${theme.border}`,
                  borderRadius: 6,
                  padding: "10px 14px",
                  display: "flex",
                  flexDirection: "column",
                  gap: 2,
                  fontVariantNumeric: "tabular-nums",
                }}
              >
                <span
                  style={{
                    fontFamily: theme.bodyFont,
                    fontSize: 18,
                    fontWeight: 700,
                    color: theme.secondaryText,
                    textTransform: "uppercase",
                  }}
                >
                  {m.label}
                </span>
                <span
                  style={{
                    fontFamily: theme.headingFont,
                    fontSize: 36,
                    fontWeight: 700,
                    color: valColor,
                    lineHeight: 1.05,
                  }}
                >
                  {m.value}
                </span>
              </div>
            );
          })}
        </div>
      ) : null}

      {data.takeaway ? (
        <div
          style={{
            fontFamily: theme.bodyFont,
            fontSize: 23,
            fontWeight: 800,
            color: "#FFFFFF",
          }}
        >
          {data.takeaway}
        </div>
      ) : null}
    </CompactOverlayShell>
  );
};

const KeyFactorOverlay: React.FC<{
  headline: string;
  data: DisplayData;
  theme: ResolvedTheme;
}> = ({ headline, data, theme }) => {
  const items = Array.isArray(data.items) ? data.items.slice(0, 3) : [];

  return (
    <CompactOverlayShell accentColor={theme.accent} theme={theme}>
      <div
        style={{
          fontFamily: theme.headingFont,
          fontSize: 32,
          fontWeight: 700,
          color: theme.gold,
          letterSpacing: "0.03em",
          textTransform: "uppercase",
          lineHeight: 1.08,
        }}
      >
        {data.title || headline}
      </div>

      <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
        {items.map((item, idx) => (
          <div
            key={`${idx}-${item}`}
            style={{
              display: "flex",
              alignItems: "center",
              gap: 10,
              fontFamily: theme.bodyFont,
              fontSize: 23,
              fontWeight: 700,
              color: "#FFFFFF",
              lineHeight: 1.22,
            }}
          >
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: 2,
                backgroundColor: idx === 0 ? theme.accent : theme.gold,
                flexShrink: 0,
              }}
            />
            <span>{item}</span>
          </div>
        ))}
      </div>
    </CompactOverlayShell>
  );
};

const ScoreStampOverlay: React.FC<{
  headline: string;
  data: DisplayData;
  theme: ResolvedTheme;
}> = ({ headline, data, theme }) => {
  const home = data.home_team || "CAHN";
  const away = data.away_team || "BẮC NINH";
  const hs = data.home_score ?? 3;
  const as = data.away_score ?? 1;

  return (
    <CompactOverlayShell accentColor={theme.gold} theme={theme}>
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          gap: 14,
        }}
      >
        <span
          style={{
            flex: 1,
            fontFamily: theme.headingFont,
            fontSize: 40,
            fontWeight: 700,
            color: "#FFFFFF",
            textTransform: "uppercase",
            textAlign: "right",
          }}
        >
          {home}
        </span>

        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 14,
            backgroundColor: "rgba(6, 9, 14, 0.85)",
            border: `2px solid ${theme.gold}`,
            borderRadius: 6,
            padding: "4px 22px",
            fontVariantNumeric: "tabular-nums",
          }}
        >
          <span style={{ fontFamily: theme.headingFont, fontSize: 68, fontWeight: 700, color: "#FFFFFF", lineHeight: 1 }}>
            {hs}
          </span>
          <span style={{ fontFamily: theme.headingFont, fontSize: 44, fontWeight: 700, color: theme.accent, lineHeight: 1 }}>
            -
          </span>
          <span style={{ fontFamily: theme.headingFont, fontSize: 68, fontWeight: 700, color: theme.gold, lineHeight: 1 }}>
            {as}
          </span>
        </div>

        <span
          style={{
            flex: 1,
            fontFamily: theme.headingFont,
            fontSize: 40,
            fontWeight: 700,
            color: "#FFFFFF",
            textTransform: "uppercase",
            textAlign: "left",
          }}
        >
          {away}
        </span>
      </div>

      {data.verdict || headline ? (
        <div
          style={{
            textAlign: "center",
            fontFamily: theme.bodyFont,
            fontSize: 22,
            fontWeight: 800,
            color: theme.gold,
            textTransform: "uppercase",
            letterSpacing: "0.03em",
          }}
        >
          {data.verdict || headline}
        </div>
      ) : null}
    </CompactOverlayShell>
  );
};

const DataOverlayRouter: React.FC<{
  card: SceneCardMeta;
  theme: ResolvedTheme;
}> = ({ card, theme }) => {
  const data = (card.display_data ?? {}) as DisplayData;
  const headline = (card.headline || "").trim();
  const ctype = data.card_type;

  if (ctype === "matchup_pill") {
    return <MatchupPillOverlay headline={headline} data={data} theme={theme} />;
  }
  if (ctype === "stat_strip") {
    return <StatStripOverlay headline={headline} data={data} theme={theme} />;
  }
  if (ctype === "key_factor") {
    return <KeyFactorOverlay headline={headline} data={data} theme={theme} />;
  }
  if (ctype === "score_stamp") {
    return <ScoreStampOverlay headline={headline} data={data} theme={theme} />;
  }

  if (!headline) return null;
  return (
    <CompactOverlayShell accentColor={theme.accent} theme={theme}>
      <div
        style={{
          fontFamily: theme.headingFont,
          fontSize: 34,
          fontWeight: 700,
          color: "#FFFFFF",
          textTransform: "uppercase",
          textAlign: "center",
        }}
      >
        {headline}
      </div>
    </CompactOverlayShell>
  );
};

/* ===========================
 * MAIN COMPOSITION (v1.2)
 * =========================== */

export const EditorialFootball: React.FC<AutoVideoProps> = ({
  timeline,
  brandDna,
  sceneCards,
  fontUrls,
  alignmentWords,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const theme = resolveTheme(brandDna);
  const fontFaceCss = buildFontFaceCss(fontUrls);
  const currentSec = frame / fps;

  const karaokeBeats = useMemo(
    () => buildKaraokeBeats(alignmentWords, timeline.subtitles, fps, timeline.total_frames),
    [alignmentWords, timeline.subtitles, fps, timeline.total_frames]
  );

  const activeBeat = useMemo(() => {
    const exact = karaokeBeats.find(
      (b) => currentSec >= b.startSec - 0.03 && currentSec <= b.endSec + 0.08
    );
    if (exact) return exact;
    return karaokeBeats.find(
      (b, idx) =>
        currentSec > b.endSec &&
        idx < karaokeBeats.length - 1 &&
        currentSec < karaokeBeats[idx + 1].startSec &&
        karaokeBeats[idx + 1].startSec - b.endSec <= 0.4
    );
  }, [karaokeBeats, currentSec]);

  const activeWordIdx = useMemo(() => {
    if (!activeBeat || activeBeat.words.length === 0) return -1;
    const hit = activeBeat.words.findIndex(
      (w) => currentSec >= w.start - 0.02 && currentSec <= w.end + 0.02
    );
    if (hit !== -1) return hit;
    let lastStarted = 0;
    for (let i = 0; i < activeBeat.words.length; i++) {
      if (currentSec >= activeBeat.words[i].start) {
        lastStarted = i;
      }
    }
    return lastStarted;
  }, [activeBeat, currentSec]);

  return (
    <AbsoluteFill style={{ backgroundColor: theme.bg, overflow: "hidden" }}>
      {fontFaceCss ? <style>{fontFaceCss}</style> : null}

      {/* LAYER 0 & LAYER 1: Fast-paced close-up footage + compact top:195px translucent overlay */}
      {timeline.scenes.map((scene) => {
        const card: SceneCardMeta = sceneCards[scene.scene_id] ?? {
          scene_id: scene.scene_id,
          asset_type: "motion_card",
          headline: "",
          body_hint: "",
        };

        return (
          <Sequence
            key={scene.scene_id}
            from={scene.start_frame}
            durationInFrames={scene.duration_frames}
            premountFor={Math.min(fps, 12)}
          >
            <FootageBackdrop
              card={card}
              durationInFrames={scene.duration_frames}
              fps={fps}
            />

            <div
              style={{
                position: "absolute",
                top: 195,
                left: 52,
                right: 52,
                zIndex: 20,
              }}
            >
              <DataOverlayRouter card={card} theme={theme} />
            </div>
          </Sequence>
        );
      })}

      {/* LAYER 2: Borderless Centered Karaoke Subtitles (5-7 words/beat, 58px ExtraBold, thick stroke + shadow) */}
      {activeBeat && activeBeat.words.length > 0 ? (
        <div
          style={{
            position: "absolute",
            left: 64,
            right: 64,
            bottom: 350,
            zIndex: 40,
            display: "flex",
            justifyContent: "center",
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              maxWidth: 920,
              textAlign: "center",
              fontFamily: theme.subtitleFont,
              fontSize: 58,
              fontWeight: 800,
              lineHeight: 1.24,
              color: "#FFFFFF",
              WebkitTextStroke: "3px #0A0D12",
              paintOrder: "stroke fill",
              textShadow: "0 4px 14px rgba(0,0,0,0.92), 0 2px 4px rgba(0,0,0,0.96)",
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {activeBeat.words.map((w, idx) => {
              const isCurrent = idx === activeWordIdx;
              return (
                <React.Fragment key={`${w.start}-${idx}`}>
                  <span
                    style={{
                      color: isCurrent ? "#FFD43B" : "#FFFFFF",
                    }}
                  >
                    {w.word}
                  </span>
                  {idx < activeBeat.words.length - 1 ? " " : ""}
                </React.Fragment>
              );
            })}
          </div>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
