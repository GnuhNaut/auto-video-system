import React, { useMemo } from "react";
import {
  AbsoluteFill,
  Freeze,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { evolvePath } from "@remotion/paths";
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

const CARD_BG = "rgba(9, 13, 22, 0.88)";
const CARD_BORDER = "1px solid rgba(255, 255, 255, 0.16)";
const RED_ACCENT = "#E11D48";
const GREEN_ACCENT = "#10B981";
const GOLD_ACCENT = "#FACC15";

type DisplayData = {
  card_type?: "versus_banner" | "stat_duel" | "trap_callout" | "score_verdict" | "tactical_freeze" | "hook_stamp" | string;
  accent_tone?: "red" | "green" | "gold" | string;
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
  cta_line?: string;
  // Cold-open bare kinetic stamp on action scene 1 (2.2s, no box)
  kicker?: string;
  stamp_line1?: string;
  stamp_line2?: string;
  // Sky Sports-style freeze-frame tactical pitch annotation (no opaque card)
  freeze_frame?: number;
  zone_x?: number;
  zone_y?: number;
  zone_r?: number;
  arrow_from_x?: number;
  arrow_from_y?: number;
  tag_label?: string;
  tag_sub?: string;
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
  const accent =
    data.accent_tone === "green"
      ? GREEN_ACCENT
      : data.accent_tone === "gold"
        ? GOLD_ACCENT
        : RED_ACCENT;
  const cardType = data.card_type || "trap_callout";
  // Fade container together with content from frame 0 (never show a blank dark box waiting for text)
  const cardOpacity = interpolate(frame, [0, 5], [0.45, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Flat Intentional Editorial Sports Broadcast surface (ZERO glassmorphism blur, ZERO neon glow)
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
        border: CARD_BORDER,
        borderLeft: `6px solid ${accent}`,
        borderRadius: 4,
        padding: "20px 26px",
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        gap: 12,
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
                  surfaceColor="rgba(248, 250, 252, 0.94)"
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
                  surfaceColor="rgba(248, 250, 252, 0.94)"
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
                  surfaceColor="rgba(248, 250, 252, 0.94)"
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
                  surfaceColor="rgba(248, 250, 252, 0.94)"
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
        <div style={{ width: "100%", display: "flex", flexDirection: "column", alignItems: "center", gap: 10 }}>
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
            crestSurfaceColor="rgba(248, 250, 252, 0.94)"
          />
          {data.cta_line ? (
            <EditorialReveal delayFrames={2}>
              <div
                style={{
                  fontFamily: bodyFont,
                  fontSize: 25,
                  fontWeight: 700,
                  color: "#E2E8F0",
                  textAlign: "center",
                  letterSpacing: "0.02em",
                  lineHeight: 1.15,
                  borderTop: "1px solid rgba(255,255,255,0.14)",
                  paddingTop: 8,
                  width: "100%",
                }}
              >
                {data.cta_line}
              </div>
            </EditorialReveal>
          ) : null}
        </div>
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
 * COLD-OPEN KINETIC HOOK STAMP (2.2s bare editorial typography on s01, ZERO glass card)
 * =========================== */

const HookStampOverlay: React.FC<{
  data: DisplayData;
  headingFont: string;
  bodyFont: string;
}> = ({ data, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const line1 = String(data.stamp_line1 || "").trim().toUpperCase();
  const line2 = String(data.stamp_line2 || "").trim().toUpperCase();
  const kicker = String(data.kicker || "").trim().toUpperCase();
  if (!line1) return null;

  const enterOp = interpolate(frame, [0, 4], [0.92, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const exitOp = interpolate(frame, [62, 74], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const slideY = interpolate(frame, [0, 6], [14, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: "29%",
        left: 56,
        right: 56,
        opacity: enterOp * exitOp,
        transform: `translateY(${slideY}px)`,
        display: "flex",
        flexDirection: "column",
        alignItems: "flex-start",
        gap: 8,
        zIndex: 24,
        pointerEvents: "none",
      }}
    >
      {kicker ? (
        <div
          style={{
            backgroundColor: RED_ACCENT,
            color: "#FFFFFF",
            fontFamily: bodyFont,
            fontSize: 24,
            fontWeight: 800,
            letterSpacing: "0.08em",
            padding: "5px 14px",
            borderRadius: 2,
          }}
        >
          {kicker}
        </div>
      ) : null}
      <div
        style={{
          fontFamily: headingFont,
          fontSize: 90,
          fontWeight: 700,
          lineHeight: 0.96,
          color: "#FFFFFF",
          letterSpacing: "0.01em",
          WebkitTextStroke: "2px #090C12",
          paintOrder: "stroke fill",
          textShadow: "0 8px 26px rgba(0,0,0,0.92)",
        }}
      >
        {line1}
      </div>
      {line2 ? (
        <div
          style={{
            fontFamily: headingFont,
            fontSize: 78,
            fontWeight: 700,
            lineHeight: 0.98,
            color: GOLD_ACCENT,
            letterSpacing: "0.01em",
            WebkitTextStroke: "2px #090C12",
            paintOrder: "stroke fill",
            textShadow: "0 8px 26px rgba(0,0,0,0.92)",
          }}
        >
          {line2}
        </div>
      ) : null}
    </div>
  );
};

/* ===========================
 * SKY SPORTS-STYLE TACTICAL FREEZE ANNOTATION (Crisp live pitch -> Freeze + SVG vector telestrator, NO opaque card)
 * =========================== */

const TacticalFreezeOverlay: React.FC<{
  data: DisplayData;
  headingFont: string;
  bodyFont: string;
}> = ({ data, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  const freezeAt = Number(data.freeze_frame ?? 6);
  const fLocal = Math.max(0, frame - freezeAt);
  const drawProg = interpolate(fLocal, [0, 14], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const tagOp = interpolate(fLocal, [0, 8], [0.4, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  // Keep telestrator ring + tag cleanly inside Golden Zone [34%..60%] (y: 655..1140 on 1920px height)
  const zx = Number(data.zone_x ?? 560);
  const zy = Number(data.zone_y ?? 970);
  const zr = Number(data.zone_r ?? 112);
  const ax = Number(data.arrow_from_x ?? 260);
  const ay = Number(data.arrow_from_y ?? 1090);
  const endX = zx - zr * 0.72;
  const endY = zy + 18;
  const ringD = `M ${zx - zr} ${zy} A ${zr} ${Math.round(zr * 0.54)} 0 1 0 ${zx + zr} ${zy} A ${zr} ${Math.round(zr * 0.54)} 0 1 0 ${zx - zr} ${zy}`;
  const arrowD = `M ${ax} ${ay} Q ${(ax + endX) / 2} ${Math.min(ay, endY) - 42} ${endX} ${endY}`;
  const evRing = evolvePath(drawProg, ringD);
  const evArrow = evolvePath(Math.max(0, Math.min(1, drawProg * 1.15 - 0.1)), arrowD);
  const headPts = `${endX + 12},${endY - 4} ${endX - 24},${endY - 12} ${endX - 16},${endY + 20}`;

  const tagLabel = String(data.tag_label || data.eyebrow || "").trim().toUpperCase();
  const tagSub = String(data.tag_sub || data.subline || "").trim().toUpperCase();

  return (
    <>
      <svg
        viewBox="0 0 1080 1920"
        style={{ position: "absolute", inset: 0, width: "100%", height: "100%", zIndex: 23, pointerEvents: "none" }}
      >
        <path
          d={ringD}
          fill="rgba(250, 204, 21, 0.14)"
          stroke={GOLD_ACCENT}
          strokeWidth={7}
          strokeLinecap="round"
          strokeDasharray={evRing.strokeDasharray}
          strokeDashoffset={evRing.strokeDashoffset}
        />
        <path
          d={arrowD}
          fill="none"
          stroke={RED_ACCENT}
          strokeWidth={8}
          strokeLinecap="round"
          strokeDasharray={evArrow.strokeDasharray}
          strokeDashoffset={evArrow.strokeDashoffset}
        />
        {drawProg > 0.65 ? (
          <polygon points={headPts} fill={RED_ACCENT} opacity={Math.min(1, (drawProg - 0.65) / 0.3)} />
        ) : null}
      </svg>

      {tagLabel ? (
        <div
          style={{
            position: "absolute",
            top: "35%",
            left: 56,
            right: 56,
            opacity: tagOp,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            textAlign: "center",
            gap: 8,
            zIndex: 25,
            pointerEvents: "none",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(9, 13, 22, 0.90)",
              borderLeft: `6px solid ${GOLD_ACCENT}`,
              borderTop: CARD_BORDER,
              borderRight: CARD_BORDER,
              borderBottom: CARD_BORDER,
              padding: "10px 24px",
              borderRadius: 2,
            }}
          >
            <span
              style={{
                fontFamily: headingFont,
                fontSize: 44,
                fontWeight: 700,
                color: GOLD_ACCENT,
                letterSpacing: "0.03em",
              }}
            >
              {tagLabel}
            </span>
          </div>
          {tagSub ? (
            <span
              style={{
                fontFamily: bodyFont,
                fontSize: 28,
                fontWeight: 800,
                color: "#FFFFFF",
                WebkitTextStroke: "2px #090C12",
                paintOrder: "stroke fill",
                textShadow: "0 4px 14px rgba(0,0,0,0.96)",
              }}
            >
              {tagSub}
            </span>
          ) : null}
        </div>
      ) : null}
    </>
  );
};

/* ===========================
 * PER-SCENE RENDERER (No <Loop>, snappy 4-frame micro-entrance, crisp live footage)
 * =========================== */

const SceneLayer: React.FC<{
  card: SceneCardMeta;
  badgeUrls?: Record<string, string>;
  headingFont: string;
  bodyFont: string;
}> = ({ card, badgeUrls, headingFont, bodyFont }) => {
  const frame = useCurrentFrame();
  // Crisp 4-frame micro-entrance + subtle organic drift on live action
  const microScale = interpolate(frame, [0, 4], [1.035, 1.0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const slowPush = interpolate(frame, [4, 110], [1.0, 1.03], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const activeScale = frame <= 4 ? microScale : slowPush;

  const data = (card.display_data ?? {}) as DisplayData;
  const isCenterData = card.visual_mode === "center_data";
  const isTacticalFreeze = isCenterData && data.card_type === "tactical_freeze";
  const isHookStamp = !isCenterData && data.card_type === "hook_stamp";
  const freezeAt = Number(data.freeze_frame ?? 6);
  const shouldFreeze = isTacticalFreeze && frame >= freezeAt;

  // Anti-Slop: NEVER blur(12px) live football into soup; keep pitch & players crisp with clean tonal dimming
  const videoFilter = isTacticalFreeze
    ? shouldFreeze
      ? "brightness(0.84) contrast(1.10) saturate(0.90)"
      : "contrast(1.05) saturate(1.05)"
    : isCenterData
      ? "brightness(0.58) contrast(1.08) saturate(0.86)"
      : "contrast(1.05) saturate(1.06)";

  const mediaEl =
    card.asset_type === "footage" && card.media_src ? (
      <OffthreadVideo
        src={card.media_src}
        muted
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${shouldFreeze ? 1.0 : activeScale})`,
          filter: videoFilter,
        }}
      />
    ) : card.asset_type === "image" && card.media_src ? (
      <Img
        src={card.media_src}
        style={{
          width: "100%",
          height: "100%",
          objectFit: "cover",
          transform: `scale(${activeScale})`,
          filter: videoFilter,
        }}
      />
    ) : null;

  return (
    <AbsoluteFill style={{ backgroundColor: "#080C12", overflow: "hidden" }}>
      {shouldFreeze ? <Freeze frame={freezeAt}>{mediaEl}</Freeze> : mediaEl}

      {/* Clean bottom subtitle scrim (keeps upper/middle football action 100% sharp) */}
      <AbsoluteFill
        style={{
          backgroundImage:
            "linear-gradient(180deg, rgba(8,12,18,0.18) 0%, rgba(8,12,18,0.0) 20%, rgba(8,12,18,0.0) 58%, rgba(8,12,18,0.72) 82%, rgba(8,12,18,0.90) 100%)",
        }}
      />

      {isHookStamp ? (
        <HookStampOverlay data={data} headingFont={headingFont} bodyFont={bodyFont} />
      ) : null}

      {isTacticalFreeze ? (
        <TacticalFreezeOverlay data={data} headingFont={headingFont} bodyFont={bodyFont} />
      ) : isCenterData ? (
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
