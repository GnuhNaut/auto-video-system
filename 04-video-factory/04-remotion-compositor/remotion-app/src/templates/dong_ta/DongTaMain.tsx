import React, { useMemo } from "react";
import { AbsoluteFill, Img, OffthreadVideo, Sequence, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import type { AutoVideoProps, SceneCardMeta, TimelineSubtitleTrack, WordTimingEntry } from "../../types";
import { EditorialOutroScene, FreezeAnnotateScene, PaperStatScene, RawActionScene } from "./HumanEditorScenes";
import { CounterArrowsGraphic, PitchFractureGraphic, PollShatterHero, StaminaDrainGraphic } from "./MotionPrimitivesA";
import { FormRadarGraphic, MomentumSparklineGraphic, OdometerStatGraphic, VerdictStampGraphic } from "./MotionPrimitivesB";
import { buildDongTaFontCss, getDongTaTheme, resolveMapAsset } from "./themes";

const HUMAN_PRIMITIVES = new Set(["raw_action", "freeze_annotate", "paper_stat", "editorial_outro"]);

const BeatLayer: React.FC<{
  card: SceneCardMeta;
  theme: ReturnType<typeof getDongTaTheme>;
  headingFont: string;
  bodyFont: string;
  badgeUrls?: Record<string, string>;
  pivotLocalFrame?: number;
}> = ({ card, theme, headingFont, bodyFont, badgeUrls, pivotLocalFrame }) => {
  const frame = useCurrentFrame();
  const dd = (card.display_data || {}) as Record<string, unknown>;
  const prim = String(dd.motion_primitive || "raw_action");

  if (prim === "raw_action") {
    return <RawActionScene mediaSrc={card.media_src} data={dd} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} />;
  }
  if (prim === "freeze_annotate") {
    return <FreezeAnnotateScene mediaSrc={card.media_src} data={dd} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} />;
  }
  if (prim === "paper_stat") {
    return <PaperStatScene mediaSrc={card.media_src} data={dd} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} />;
  }
  if (prim === "editorial_outro") {
    return <EditorialOutroScene mediaSrc={card.media_src} data={dd} headingFont={headingFont} bodyFont={bodyFont} badgeUrls={badgeUrls} />;
  }

  // Legacy 5-beat SVG mode preserved for backwards compatibility
  const punch = interpolate(frame, [0, 5], [1.06, 1.0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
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
  coverData,
  channelPayload,
  pivotFrame,
}) => {
  const frame = useCurrentFrame();
  const theme = getDongTaTheme(channelPayload?.theme_id);
  const fontCss = buildDongTaFontCss(fontUrls);
  const headingFont = `"${brandDna.typography?.heading_font || "Oswald"}", "Oswald", "Be Vietnam Pro", sans-serif`;
  const bodyFont = `"${brandDna.typography?.body_font || "Be Vietnam Pro"}", "Be Vietnam Pro", sans-serif`;

  const avatarSrc = resolveMapAsset("dong_ta_avatar", brandingUrls);
  const isHumanEditor = String(channelPayload?.style_mode || "") === "human_editor" ||
    timeline.scenes.some((sc) => HUMAN_PRIMITIVES.has(String(((sceneCards[sc.scene_id]?.display_data || {}) as Record<string, unknown>).motion_primitive || "")));

  // Determine whether current frame is on a bright light paper_stat screen (flips watermark & subtitle to ink dark!)
  const activeSceneTrack = useMemo(
    () => timeline.scenes.find((s) => frame >= s.start_frame && frame < s.start_frame + s.duration_frames) || timeline.scenes[timeline.scenes.length - 1],
    [timeline.scenes, frame]
  );
  const activePrim = String(((activeSceneTrack ? sceneCards[activeSceneTrack.scene_id]?.display_data : undefined) as Record<string, unknown> | undefined)?.motion_primitive || "");
  const isLightPaper = activePrim === "paper_stat";

  // Clean minimalist TV-style subtitles (NO per-word karaoke jump or neon chasing!)
  const activeSub: TimelineSubtitleTrack | undefined = useMemo(
    () => timeline.subtitles.find((s) => frame >= s.start_frame && frame < s.end_frame) ||
      timeline.subtitles.find((s) => frame >= s.start_frame - 1 && frame <= s.end_frame + 6),
    [timeline.subtitles, frame]
  );

  // Subtle fade-in (3 frames) for clean human-edited subtitle feel
  const subOp = activeSub
    ? interpolate(frame, [activeSub.start_frame, activeSub.start_frame + 3], [0.55, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" })
    : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#0B0E12", overflow: "hidden" }}>
      {fontCss ? <style>{fontCss}</style> : null}

      {timeline.scenes.map((sc, idx) => {
        const card = sceneCards[sc.scene_id] || { scene_id: sc.scene_id, asset_type: "footage", headline: "", body_hint: "" };
        return (
          <Sequence key={sc.scene_id} from={sc.start_frame} durationInFrames={sc.duration_frames}>
            <BeatLayer
              card={card}
              theme={theme}
              headingFont={headingFont}
              bodyFont={bodyFont}
              badgeUrls={badgeUrls}
              pivotLocalFrame={idx === 0 && typeof pivotFrame === "number" ? Math.max(8, pivotFrame - sc.start_frame) : undefined}
            />
          </Sequence>
        );
      })}

      {/* Minimalist subtle TV/Creator corner watermark (NO bulky pill box, NO progress bar!) */}
      <div
        style={{
          position: "absolute",
          top: 184,
          left: 56,
          display: "inline-flex",
          alignItems: "center",
          gap: 10,
          opacity: 0.88,
          zIndex: 30,
        }}
      >
        {avatarSrc ? (
          <Img
            src={avatarSrc}
            style={{
              width: 34,
              height: 34,
              borderRadius: "50%",
              objectFit: "cover",
              border: isLightPaper ? "2px solid #141414" : "1.5px solid rgba(255,255,255,0.75)",
            }}
          />
        ) : null}
        <span
          style={{
            fontFamily: headingFont,
            fontSize: 22,
            fontWeight: 700,
            letterSpacing: "0.08em",
            color: isLightPaper ? "#141414" : "#FFFFFF",
            textShadow: isLightPaper ? "none" : "0 2px 8px rgba(0,0,0,0.85)",
          }}
        >
          ĐÔNG TÀ
        </span>
        {!isHumanEditor && coverData?.league ? (
          <span style={{ fontFamily: bodyFont, fontSize: 16, fontWeight: 700, color: theme.primary }}>
            · {String(coverData.league).toUpperCase()}
          </span>
        ) : null}
      </div>

      {/* Minimalist Clean TV Subtitles (bottom: 345px, NO per-word jumping/glowing karaoke!) */}
      {activeSub ? (
        <div
          style={{
            position: "absolute",
            bottom: 345,
            left: 68,
            right: 68,
            textAlign: "center",
            opacity: subOp,
            zIndex: 40,
          }}
        >
          <span
            style={{
              fontFamily: bodyFont,
              fontSize: 46,
              fontWeight: 800,
              lineHeight: 1.24,
              color: isLightPaper ? "#141414" : "#FFFFFF",
              WebkitTextStroke: isLightPaper ? "0px transparent" : "2.4px #0A0D12",
              paintOrder: "stroke fill",
              textShadow: isLightPaper
                ? "none"
                : "0 3px 12px rgba(0,0,0,0.92), 0 1px 4px rgba(0,0,0,0.95)",
            }}
          >
            {activeSub.text}
          </span>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
