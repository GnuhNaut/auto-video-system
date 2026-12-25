import React, { useMemo } from "react";
import { AbsoluteFill, Img, OffthreadVideo, Sequence, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import type { AutoVideoProps, SceneCardMeta, TimelineSubtitleTrack, WordTimingEntry } from "../../types";
import { CounterArrowsGraphic, PitchFractureGraphic, PollShatterHero, StaminaDrainGraphic } from "./MotionPrimitivesA";
import { FormRadarGraphic, MomentumSparklineGraphic, OdometerStatGraphic, VerdictStampGraphic } from "./MotionPrimitivesB";
import { buildDongTaFontCss, getDongTaTheme, resolveMapAsset } from "./themes";

type Beat = { words: WordTimingEntry[]; startFrame: number; endFrame: number };

function buildSyncedBeats(subs: TimelineSubtitleTrack[], align: WordTimingEntry[] | undefined, fps: number, total: number): Beat[] {
  const out: Beat[] = [];
  let cursor = 0;
  for (let i = 0; i < subs.length; i++) {
    const sub = subs[i];
    const toks = sub.text.trim().split(/\s+/).filter(Boolean);
    const ef = i === subs.length - 1 ? total : sub.end_frame;
    if (align && cursor + toks.length <= align.length) {
      out.push({ words: align.slice(cursor, cursor + toks.length), startFrame: sub.start_frame, endFrame: ef });
      cursor += toks.length;
    } else {
      const step = Math.max(0.1, (ef - sub.start_frame) / fps) / Math.max(1, toks.length);
      out.push({
        words: toks.map((w, idx) => ({ word: w, start: sub.start_frame / fps + idx * step, end: sub.start_frame / fps + (idx + 1) * step })),
        startFrame: sub.start_frame,
        endFrame: ef,
      });
    }
  }
  return out;
}

const BeatLayer: React.FC<{
  card: SceneCardMeta;
  theme: ReturnType<typeof getDongTaTheme>;
  headingFont: string;
  bodyFont: string;
  badgeUrls?: Record<string, string>;
  pivotLocalFrame?: number;
}> = ({ card, theme, headingFont, bodyFont, badgeUrls, pivotLocalFrame }) => {
  const frame = useCurrentFrame();
  const punch = interpolate(frame, [0, 5], [1.06, 1.0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const dd = (card.display_data || {}) as Record<string, unknown>;
  const prim = String(dd.motion_primitive || "odometer_stat");

  const graphic =
    prim === "poll_shatter" ? (
      <PollShatterHero data={dd} theme={theme} headingFont={headingFont} bodyFont={bodyFont} pivotLocalFrame={pivotLocalFrame} />
    ) : prim === "pitch_fracture" ? (
      <PitchFractureGraphic data={dd} theme={theme} headingFont={headingFont} bodyFont={bodyFont} />
    ) : prim === "stamina_drain" ? (
      <StaminaDrainGraphic data={dd} theme={theme} headingFont={headingFont} bodyFont={bodyFont} />
    ) : prim === "counter_arrows" ? (
      <CounterArrowsGraphic data={dd} theme={theme} headingFont={headingFont} bodyFont={bodyFont} />
    ) : prim === "momentum_sparkline" ? (
      <MomentumSparklineGraphic data={dd} theme={theme} headingFont={headingFont} bodyFont={bodyFont} />
    ) : prim === "form_radar" ? (
      <FormRadarGraphic data={dd} theme={theme} headingFont={headingFont} bodyFont={bodyFont} />
    ) : prim === "verdict_stamp" ? (
      <VerdictStampGraphic data={dd} theme={theme} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} />
    ) : (
      <OdometerStatGraphic data={dd} theme={theme} headingFont={headingFont} bodyFont={bodyFont} />
    );

  return (
    <AbsoluteFill style={{ backgroundColor: theme.deepBg, overflow: "hidden" }}>
      {card.media_src ? (
        <OffthreadVideo src={card.media_src} muted style={{ width: "100%", height: "100%", objectFit: "cover", transform: `scale(${punch})`, filter: "brightness(0.86) contrast(1.06)" }} />
      ) : null}
      <AbsoluteFill style={{ backgroundImage: "linear-gradient(180deg, rgba(6,10,16,0.45) 0%, rgba(6,10,16,0.08) 22%, rgba(6,10,16,0.12) 60%, rgba(6,10,16,0.84) 100%)" }} />
      <div style={{ position: "absolute", top: "23%", left: 56, right: 56, maxHeight: "31%", display: "flex", alignItems: "center", justifyContent: "center", zIndex: 20 }}>
        {graphic}
      </div>
    </AbsoluteFill>
  );
};

export const DongTaMain: React.FC<AutoVideoProps> = ({
  timeline,
  brandDna,
  sceneCards,
  fontUrls,
  badgeUrls,
  brandingUrls,
  alignmentWords,
  coverData,
  channelPayload,
  pivotFrame,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const theme = getDongTaTheme(channelPayload?.theme_id);
  const fontCss = buildDongTaFontCss(fontUrls);
  const headingFont = `"${brandDna.typography?.heading_font || "Oswald"}", "Oswald", "Be Vietnam Pro", sans-serif`;
  const bodyFont = `"${brandDna.typography?.body_font || "Be Vietnam Pro"}", "Be Vietnam Pro", sans-serif`;

  const avatarSrc = resolveMapAsset("dong_ta_avatar", brandingUrls);
  const homeBadgeSrc = resolveMapAsset(coverData?.home_badge, badgeUrls);
  const awayBadgeSrc = resolveMapAsset(coverData?.away_badge, badgeUrls);
  const league = String(coverData?.league || "BÓNG ĐÁ CHÂU ÂU").toUpperCase();
  const progressPct = interpolate(frame, [0, Math.max(1, timeline.total_frames - 1)], [0, 100], { extrapolateRight: "clamp" });

  const loopOpacity = interpolate(frame, [timeline.total_frames - 6, timeline.total_frames - 1], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const firstCard = timeline.scenes[0] ? sceneCards[timeline.scenes[0].scene_id] : undefined;

  const beats = useMemo(() => buildSyncedBeats(timeline.subtitles, alignmentWords, fps, timeline.total_frames), [timeline.subtitles, alignmentWords, fps, timeline.total_frames]);
  const currentSec = frame / fps;
  const activeBeat = useMemo(() => beats.find((b) => frame >= b.startFrame && frame < b.endFrame) || beats.find((b) => frame >= b.startFrame - 2 && frame <= b.endFrame + 8), [beats, frame]);

  return (
    <AbsoluteFill style={{ backgroundColor: theme.deepBg, overflow: "hidden" }}>
      {fontCss ? <style>{fontCss}</style> : null}
      {timeline.scenes.map((sc, idx) => {
        const card = sceneCards[sc.scene_id] || { scene_id: sc.scene_id, asset_type: "footage", headline: "", body_hint: "" };
        return (
          <Sequence key={sc.scene_id} from={sc.start_frame} durationInFrames={sc.duration_frames}>
            <BeatLayer card={card} theme={theme} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} pivotLocalFrame={idx === 0 && typeof pivotFrame === "number" ? Math.max(8, pivotFrame - sc.start_frame) : undefined} />
          </Sequence>
        );
      })}
      {loopOpacity > 0 && firstCard?.media_src ? (
        <Sequence from={Math.max(0, timeline.total_frames - 6)} durationInFrames={6}>
          <AbsoluteFill style={{ opacity: loopOpacity }}>
            <OffthreadVideo src={firstCard.media_src} muted style={{ width: "100%", height: "100%", objectFit: "cover", filter: "brightness(0.86) contrast(1.06)" }} />
          </AbsoluteFill>
        </Sequence>
      ) : null}

      <div style={{ position: "absolute", top: 178, left: 56, right: 56, height: 48, display: "flex", alignItems: "center", justifyContent: "space-between", zIndex: 30 }}>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 10, backgroundColor: "rgba(9,13,22,0.72)", border: `1px solid ${theme.border}`, borderRadius: 999, padding: "4px 16px 4px 5px" }}>
          {avatarSrc ? <Img src={avatarSrc} style={{ width: 38, height: 38, borderRadius: "50%", objectFit: "cover", border: `2px solid ${theme.primary}` }} /> : null}
          <span style={{ fontFamily: headingFont, fontSize: 22, fontWeight: 700, color: "#FFFFFF", letterSpacing: "0.06em" }}>ĐÔNG TÀ</span>
          <span style={{ fontFamily: bodyFont, fontSize: 16, fontWeight: 700, color: theme.primary }}>· {league}</span>
        </div>
        <div style={{ display: "inline-flex", alignItems: "center", gap: 8, backgroundColor: "rgba(9,13,22,0.72)", border: "1px solid rgba(255,255,255,0.18)", borderRadius: 999, padding: "5px 14px" }}>
          {homeBadgeSrc ? <Img src={homeBadgeSrc} style={{ width: 32, height: 32, objectFit: "contain" }} /> : null}
          <span style={{ fontFamily: headingFont, fontSize: 20, fontWeight: 700, color: theme.alert }}>VS</span>
          {awayBadgeSrc ? <Img src={awayBadgeSrc} style={{ width: 32, height: 32, objectFit: "contain" }} /> : null}
        </div>
      </div>

      <div style={{ position: "absolute", top: 234, left: 56, right: 56, height: 3, backgroundColor: "rgba(255,255,255,0.22)", borderRadius: 2, zIndex: 30 }}>
        <div style={{ width: `${progressPct}%`, height: "100%", backgroundColor: theme.primary, borderRadius: 2 }} />
      </div>

      {activeBeat ? (
        <div style={{ position: "absolute", bottom: 345, left: 64, right: 64, textAlign: "center", zIndex: 40, display: "flex", flexWrap: "wrap", justifyContent: "center", columnGap: 14, rowGap: 6 }}>
          {activeBeat.words.map((w, idx) => {
            const cur = currentSec >= w.start - 0.02 && currentSec <= w.end + 0.04;
            return (
              <span key={`${w.word}-${idx}`} style={{ display: "inline-block", fontFamily: bodyFont, fontSize: 54, fontWeight: 800, lineHeight: 1.18, color: cur ? theme.highlight : "#FFFFFF", transform: cur ? "scale(1.08)" : "scale(1)", WebkitTextStroke: "3px #070B12", paintOrder: "stroke fill", textShadow: cur ? `0 4px 18px ${theme.glow}, 0 4px 12px rgba(0,0,0,0.95)` : "0 4px 14px rgba(0,0,0,0.95)" }}>
                {w.word}
              </span>
            );
          })}
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
