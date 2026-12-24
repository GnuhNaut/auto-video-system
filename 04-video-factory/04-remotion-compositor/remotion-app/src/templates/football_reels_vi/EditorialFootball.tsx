import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { AlertTriangle, ShieldAlert, Target, TrendingUp } from "lucide-react";
import {
  AnimatedCounter,
  AnimatedStatBar,
  ClubCrest,
  EditorialReveal,
  ScoreSlamCard,
} from "../../components/BroadcastMotion";
import type {
  AutoVideoProps,
  BrandDnaData,
  FontFaceEntry,
  SceneCardMeta,
  TimelineSubtitleTrack,
  WordTimingEntry,
} from "../../types";

/**
 * Production-Grade Editorial Sports Broadcast Template v2.1 (`football_reels_vi`).
 *
 * - ZERO `<Loop>` (every sliced clip >= scene_dur + 1.5s, min 6s -> smooth single pass).
 * - ZERO top bars or cards at `top < 28%`.
 * - Strict `<Sequence from={scene.start_frame} durationInFrames={scene.duration_frames}>` (0 drift, 0 overlap)
 *   with snappy 4-frame micro-entrance (`scale: 1.04 -> 1.0`).
 * - Alternating `visual_mode`:
 *   - `"action"`: 100% full-bleed crisp football action + bottom subtitle scrim only.
 *   - `"center_data"`: blurred/dimmed footage (`blur(12px) brightness(0.30)`) + BroadcastMotion card
 *     locked inside Golden Zone (`top: 34%`, `maxHeight: 26%`, `left: 52px`, `right: 52px`) with real ClubCrests
 *     and strictly 1 accent color per card (`#E11D48` or `#10B981`).
 * - Borderless centered Karaoke subtitles at `bottom: 340px`, `left: 60px`, `right: 60px`, `56px` ExtraBold,
 *   `WebkitTextStroke: "3px #090C12"`, `paintOrder: "stroke fill"`, live word highlighted in `#FACC15`.
 */

const CARD_BG = "rgba(11, 15, 23, 0.94)";
const CARD_BORDER = "1px solid rgba(255, 255, 255, 0.16)";
const RED_ACCENT = "#E11D48";
const GREEN_ACCENT = "#10B981";

type DisplayData = {
  card_type?: "versus_banner" | "stat_duel" | "trap_callout" | "score_verdict" | string;
  accent_tone?: "red" | "green" | string;
  eyebrow?: string;
  home_team?: string;
  away_team?: string;
  home_badge?: string;
  away_badge?: string;
  home_note?: string;
  away_note?: string;
  subline?: string;
  left_label?: string;
  left_badge?: string;
  left_value?: number;
  left_prefix?: string;
  left_suffix?: string;
  right_label?: string;
  right_badge?: string;
  right_value?: number;
  right_prefix?: string;
  right_suffix?: string;
  takeaway?: string;
  big_number?: number;
  big_prefix?: string;
  big_suffix?: string;
  big_text?: string;
  home_score?: number;
  away_score?: number;
  verdict?: string;
};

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

function resolveBadgeSrc(
  rawRef: string | undefined,
  badgeUrls?: Record<string, string>
): string | undefined {
  if (!rawRef) return undefined;
  if (rawRef.startsWith("http://") || rawRef.startsWith("https://")) return rawRef;
  if (!badgeUrls) return undefined;
  if (badgeUrls[rawRef]) return badgeUrls[rawRef];
  const stem = rawRef.replace(/\.(png|svg|webp)$/i, "").toLowerCase();
  return badgeUrls[stem];
}

/* ===========================
 * PUNCTUATION-SYNCED KARAOKE BEATS
 * Uses timeline.subtitles (already chunked punctuation-first 4-6 words by timeline_builder.py)
 * mapped 1:1 to exact alignmentWords for frame-accurate #FACC15 live word glow.
 * =========================== */

type KaraokeBeat = {
  words: WordTimingEntry[];
  startFrame: number;
  endFrame: number;
};

function buildSyncedKaraokeBeats(
  subtitles: TimelineSubtitleTrack[],
  alignmentWords: WordTimingEntry[] | undefined,
  fps: number,
  totalFrames: number
): KaraokeBeat[] {
  const beats: KaraokeBeat[] = [];
  let cursor = 0;

  for (let i = 0; i < subtitles.length; i++) {
    const sub = subtitles[i];
    const tokens = sub.text.trim().split(/\s+/).filter(Boolean);
    const isLast = i === subtitles.length - 1;
    const endFrame = isLast ? totalFrames : sub.end_frame;

    if (alignmentWords && cursor + tokens.length <= alignmentWords.length) {
      const slice = alignmentWords.slice(cursor, cursor + tokens.length);
      cursor += tokens.length;
      beats.push({ words: slice, startFrame: sub.start_frame, endFrame });
    } else {
      const startSec = sub.start_frame / fps;
      const endSec = Math.max(startSec + 0.1, endFrame / fps);
      const step = (endSec - startSec) / Math.max(1, tokens.length);
      beats.push({
        words: tokens.map((tok, idx) => ({
          word: tok,
          start: startSec + idx * step,
          end: startSec + (idx + 1) * step,
        })),
        startFrame: sub.start_frame,
        endFrame,
      });
    }
  }
  return beats;
}

/* ===========================
 * GOLDEN-ZONE CENTER DATA CARDS (top: 34%, maxHeight: 26%, left: 52px, right: 52px)
 * =========================== */

const CenterDataCard: React.FC<{
  card: SceneCardMeta;
  badgeUrls?: Record<string, string>;
  headingFont: string;
  bodyFont: string;
}> = ({ card, badgeUrls, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const data = (card.display_data ?? {}) as DisplayData;
  const accent = data.accent_tone === "green" ? GREEN_ACCENT : RED_ACCENT;
  const cardType = data.card_type || "trap_callout";
  // Fade container together with content from frame 0 (never show a blank dark box waiting for text)
  const cardOpacity = interpolate(frame, [0, 5], [0.45, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: "34%",
        left: 52,
        right: 52,
        maxHeight: "26%",
        boxSizing: "border-box",
        overflow: "hidden",
        backgroundColor: CARD_BG,
        backdropFilter: "blur(12px)",
        WebkitBackdropFilter: "blur(12px)",
        border: CARD_BORDER,
        borderTop: `5px solid ${accent}`,
        borderRadius: 12,
        padding: "22px 26px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        gap: 14,
        opacity: cardOpacity,
        zIndex: 25,
      }}
    >
      {cardType === "versus_banner" ? (
        <>
          {data.eyebrow ? (
            <EditorialReveal delayFrames={0}>
              <div
                style={{
                  textAlign: "center",
                  fontFamily: bodyFont,
                  fontSize: 26,
                  fontWeight: 800,
                  color: "#94A3B8",
                  letterSpacing: "0.06em",
                  textTransform: "uppercase",
                  lineHeight: 1.15,
                }}
              >
                {data.eyebrow}
              </div>
            </EditorialReveal>
          ) : null}

          <EditorialReveal delayFrames={0}>
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                gap: 16,
              }}
            >
              <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 6 }}>
                <ClubCrest
                  src={resolveBadgeSrc(data.home_badge, badgeUrls)}
                  label={data.home_team || "CAHN"}
                  accentColor={accent}
                  size={74}
                />
                <span
                  style={{
                    fontFamily: headingFont,
                    fontSize: 38,
                    fontWeight: 700,
                    color: "#FFFFFF",
                    textTransform: "uppercase",
                    lineHeight: 1.05,
                  }}
                >
                  {data.home_team || "CAHN"}
                </span>
                {data.home_note ? (
                  <span style={{ fontFamily: bodyFont, fontSize: 26, fontWeight: 700, color: "#CBD5E1", lineHeight: 1.15 }}>
                    {data.home_note}
                  </span>
                ) : null}
              </div>

              <div
                style={{
                  fontFamily: headingFont,
                  fontSize: 40,
                  fontWeight: 700,
                  color: "#FFFFFF",
                  backgroundColor: accent,
                  padding: "6px 18px",
                  borderRadius: 6,
                }}
              >
                VS
              </div>

              <div style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 6 }}>
                <ClubCrest
                  src={resolveBadgeSrc(data.away_badge, badgeUrls)}
                  label={data.away_team || "BẮC NINH"}
                  accentColor="#94A3B8"
                  size={74}
                />
                <span
                  style={{
                    fontFamily: headingFont,
                    fontSize: 38,
                    fontWeight: 700,
                    color: "#FFFFFF",
                    textTransform: "uppercase",
                    lineHeight: 1.05,
                  }}
                >
                  {data.away_team || "BẮC NINH"}
                </span>
                {data.away_note ? (
                  <span style={{ fontFamily: bodyFont, fontSize: 26, fontWeight: 700, color: "#CBD5E1", lineHeight: 1.15 }}>
                    {data.away_note}
                  </span>
                ) : null}
              </div>
            </div>
          </EditorialReveal>

          {data.subline || card.headline ? (
            <EditorialReveal delayFrames={2}>
              <div
                style={{
                  textAlign: "center",
                  fontFamily: bodyFont,
                  fontSize: 28,
                  fontWeight: 800,
                  color: "#FFFFFF",
                  borderTop: "1px solid rgba(255,255,255,0.12)",
                  paddingTop: 10,
                  lineHeight: 1.18,
                }}
              >
                {data.subline || card.headline}
              </div>
            </EditorialReveal>
          ) : null}
        </>
      ) : cardType === "stat_duel" ? (
        <>
          <EditorialReveal delayFrames={0}>
            <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
              <TrendingUp size={26} color={accent} strokeWidth={2.6} />
              <span
                style={{
                  fontFamily: bodyFont,
                  fontSize: 26,
                  fontWeight: 800,
                  color: "#CBD5E1",
                  letterSpacing: "0.05em",
                  textTransform: "uppercase",
                  lineHeight: 1.15,
                }}
              >
                {data.eyebrow || card.headline}
              </span>
            </div>
          </EditorialReveal>

          <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
            {/* Row 1 */}
            <EditorialReveal delayFrames={0}>
              <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                <ClubCrest
                  src={resolveBadgeSrc(data.left_badge, badgeUrls)}
                  label={data.left_label || "CAHN"}
                  accentColor={accent}
                  size={58}
                />
                <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 6 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                    <span style={{ fontFamily: bodyFont, fontSize: 28, fontWeight: 800, color: "#FFFFFF" }}>
                      {data.left_label || "CAHN"}
                    </span>
                    <AnimatedCounter
                      target={typeof data.left_value === "number" ? data.left_value : 9}
                      prefix={data.left_prefix || ""}
                      suffix={data.left_suffix || ""}
                      durationFrames={14}
                      style={{ fontFamily: headingFont, fontSize: 44, fontWeight: 700, color: accent, lineHeight: 1 }}
                    />
                  </div>
                  <AnimatedStatBar
                    value={typeof data.left_value === "number" ? data.left_value : 9}
                    maxValue={Math.max(1, Number(data.left_value ?? 9), Number(data.right_value ?? 12))}
                    color={accent}
                    delayFrames={0}
                  />
                </div>
              </div>
            </EditorialReveal>

            {/* Row 2 */}
            <EditorialReveal delayFrames={1}>
              <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
                <ClubCrest
                  src={resolveBadgeSrc(data.right_badge, badgeUrls)}
                  label={data.right_label || "NAM ĐỊNH"}
                  accentColor="#FFFFFF"
                  size={58}
                />
                <div style={{ flex: 1, display: "flex", flexDirection: "column", gap: 6 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline" }}>
                    <span style={{ fontFamily: bodyFont, fontSize: 28, fontWeight: 800, color: "#FFFFFF" }}>
                      {data.right_label || "NAM ĐỊNH"}
                    </span>
                    <AnimatedCounter
                      target={typeof data.right_value === "number" ? data.right_value : 12}
                      prefix={data.right_prefix || ""}
                      suffix={data.right_suffix || ""}
                      durationFrames={14}
                      delayFrames={2}
                      style={{ fontFamily: headingFont, fontSize: 44, fontWeight: 700, color: "#FFFFFF", lineHeight: 1 }}
                    />
                  </div>
                  <AnimatedStatBar
                    value={typeof data.right_value === "number" ? data.right_value : 12}
                    maxValue={Math.max(1, Number(data.left_value ?? 9), Number(data.right_value ?? 12))}
                    color="rgba(255, 255, 255, 0.72)"
                    delayFrames={2}
                  />
                </div>
              </div>
            </EditorialReveal>
          </div>

          {data.takeaway ? (
            <EditorialReveal delayFrames={2}>
              <div
                style={{
                  borderTop: "1px solid rgba(255,255,255,0.12)",
                  paddingTop: 10,
                  fontFamily: bodyFont,
                  fontSize: 28,
                  fontWeight: 800,
                  color: accent,
                  textAlign: "center",
                  textTransform: "uppercase",
                  lineHeight: 1.15,
                }}
              >
                {data.takeaway}
              </div>
            </EditorialReveal>
          ) : null}
        </>
      ) : cardType === "score_verdict" ? (
        <ScoreSlamCard
          homeTeam={data.home_team || "CAHN"}
          awayTeam={data.away_team || "BẮC NINH"}
          homeScore={typeof data.home_score === "number" ? data.home_score : 3}
          awayScore={typeof data.away_score === "number" ? data.away_score : 1}
          homeBadge={resolveBadgeSrc(data.home_badge, badgeUrls)}
          awayBadge={resolveBadgeSrc(data.away_badge, badgeUrls)}
          accentColor={accent}
          verdict={data.verdict || card.headline}
          headingFont={headingFont}
          bodyFont={bodyFont}
        />
      ) : (
        /* trap_callout: massive centered stat/figure + sharp insight */
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", textAlign: "center", gap: 10 }}>
          <EditorialReveal delayFrames={0}>
            <div style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
              {data.accent_tone === "green" ? (
                <Target size={28} color={accent} strokeWidth={2.6} />
              ) : (
                <AlertTriangle size={28} color={accent} strokeWidth={2.6} />
              )}
              <span
                style={{
                  fontFamily: bodyFont,
                  fontSize: 26,
                  fontWeight: 800,
                  color: "#CBD5E1",
                  letterSpacing: "0.06em",
                  textTransform: "uppercase",
                  lineHeight: 1.15,
                }}
              >
                {data.eyebrow || card.headline}
              </span>
            </div>
          </EditorialReveal>

          <EditorialReveal delayFrames={0}>
            <div
              style={{
                fontFamily: headingFont,
                fontSize: 108,
                fontWeight: 700,
                lineHeight: 0.96,
                color: accent,
                letterSpacing: "0.01em",
                textTransform: "uppercase",
                fontVariantNumeric: "tabular-nums",
              }}
            >
              {typeof data.big_number === "number" ? (
                <AnimatedCounter
                  target={data.big_number}
                  prefix={data.big_prefix || ""}
                  suffix={data.big_suffix || ""}
                  durationFrames={14}
                />
              ) : (
                data.big_text || card.headline
              )}
            </div>
          </EditorialReveal>

          {data.subline ? (
            <EditorialReveal delayFrames={2}>
              <div
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 8,
                  fontFamily: bodyFont,
                  fontSize: 28,
                  fontWeight: 800,
                  color: "#FFFFFF",
                  lineHeight: 1.2,
                }}
              >
                <ShieldAlert size={24} color="#CBD5E1" strokeWidth={2.4} style={{ flexShrink: 0 }} />
                <span>{data.subline}</span>
              </div>
            </EditorialReveal>
          ) : null}
        </div>
      )}
    </div>
  );
};

/* ===========================
 * PER-SCENE RENDERER (No <Loop>, snappy 4-frame micro-entrance)
 * =========================== */

const SceneLayer: React.FC<{
  card: SceneCardMeta;
  badgeUrls?: Record<string, string>;
  headingFont: string;
  bodyFont: string;
}> = ({ card, badgeUrls, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  // Crisp 4-frame micro-entrance scale (1.04 -> 1.0) with zero overlap
  const microScale = interpolate(frame, [0, 4], [1.04, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const isCenterData = card.visual_mode === "center_data";

  return (
    <AbsoluteFill style={{ backgroundColor: "#080C12", overflow: "hidden" }}>
      {card.asset_type === "footage" && card.media_src ? (
        <OffthreadVideo
          src={card.media_src}
          muted
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${microScale})`,
            filter: isCenterData ? "blur(12px) brightness(0.30)" : "contrast(1.04) saturate(1.04)",
          }}
        />
      ) : card.asset_type === "image" && card.media_src ? (
        <Img
          src={card.media_src}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${microScale})`,
            filter: isCenterData ? "blur(12px) brightness(0.30)" : "none",
          }}
        />
      ) : null}

      {/* Bottom subtitle scrim only (keeps 100% of upper/middle football action unobstructed in action mode) */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(180deg, rgba(8,12,18,0.0) 0%, rgba(8,12,18,0.0) 58%, rgba(8,12,18,0.72) 82%, rgba(8,12,18,0.88) 100%)",
        }}
      />

      {isCenterData ? (
        <CenterDataCard
          card={card}
          badgeUrls={badgeUrls}
          headingFont={headingFont}
          bodyFont={bodyFont}
        />
      ) : null}
    </AbsoluteFill>
  );
};

/* ===========================
 * MAIN COMPOSITION
 * =========================== */

export const EditorialFootball: React.FC<AutoVideoProps> = ({
  timeline,
  brandDna,
  sceneCards,
  fontUrls,
  badgeUrls,
  alignmentWords,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const fontFaceCss = buildFontFaceCss(fontUrls);
  const headingFont = `"${brandDna.typography?.heading_font || "Oswald"}", "Oswald", "Be Vietnam Pro", sans-serif`;
  const bodyFont = `"${brandDna.typography?.body_font || "Be Vietnam Pro"}", "Be Vietnam Pro", sans-serif`;
  const subtitleFont = `"${brandDna.typography?.subtitle_font || "Be Vietnam Pro"}", "Be Vietnam Pro", sans-serif`;
  const currentSec = frame / fps;

  const karaokeBeats = useMemo(
    () => buildSyncedKaraokeBeats(timeline.subtitles, alignmentWords, fps, timeline.total_frames),
    [timeline.subtitles, alignmentWords, fps, timeline.total_frames]
  );

  const activeBeat = useMemo(() => {
    const exact = karaokeBeats.find((b) => frame >= b.startFrame && frame < b.endFrame);
    if (exact) return exact;
    // Hold gently across tiny natural inter-clause breaths (<= 10 frames)
    return karaokeBeats.find(
      (b, idx) =>
        frame >= b.endFrame &&
        idx < karaokeBeats.length - 1 &&
        frame < karaokeBeats[idx + 1].startFrame &&
        karaokeBeats[idx + 1].startFrame - b.endFrame <= 10
    );
  }, [karaokeBeats, frame]);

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
    <AbsoluteFill style={{ backgroundColor: "#080C12", overflow: "hidden" }}>
      {fontFaceCss ? <style>{fontFaceCss}</style> : null}

      {timeline.scenes.map((scene) => {
        const card: SceneCardMeta = sceneCards[scene.scene_id] ?? {
          scene_id: scene.scene_id,
          asset_type: "motion_card",
          visual_mode: "action",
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
            <SceneLayer
              card={card}
              badgeUrls={badgeUrls}
              headingFont={headingFont}
              bodyFont={bodyFont}
            />
          </Sequence>
        );
      })}

      {/* Borderless Centered Karaoke Subtitles (bottom: 340px, left: 60px, right: 60px, 56px ExtraBold) */}
      {activeBeat && activeBeat.words.length > 0 ? (
        <div
          style={{
            position: "absolute",
            left: 60,
            right: 60,
            bottom: 340,
            zIndex: 40,
            display: "flex",
            justifyContent: "center",
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              maxWidth: 940,
              textAlign: "center",
              fontFamily: subtitleFont,
              fontSize: 56,
              fontWeight: 800,
              lineHeight: 1.24,
              color: "#FFFFFF",
              WebkitTextStroke: "3px #090C12",
              paintOrder: "stroke fill",
              textShadow: "0 5px 16px rgba(0, 0, 0, 0.96), 0 2px 4px rgba(0, 0, 0, 0.98)",
              fontVariantNumeric: "tabular-nums",
            }}
          >
            {activeBeat.words.map((w, idx) => {
              const isCurrent = idx === activeWordIdx;
              return (
                <React.Fragment key={`${w.start}-${idx}`}>
                  <span style={{ color: isCurrent ? "#FACC15" : "#FFFFFF" }}>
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
