import React from "react";
import {
  AbsoluteFill,
  Img,
  OffthreadVideo,
  Sequence,
  interpolate,
  spring,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import type { AutoVideoProps, BrandDnaData, FontFaceEntry, SceneCardMeta } from "../../types";

const VI_SAFE_FALLBACK = '"Be Vietnam Pro", "Inter", "Segoe UI", system-ui, sans-serif';

function buildFontStack(primary: string | undefined): string {
  const cleaned = (primary || "").trim();
  if (!cleaned) {
    return VI_SAFE_FALLBACK;
  }
  return `"${cleaned}", ${VI_SAFE_FALLBACK}`;
}

function buildFontFaceCss(fontUrls?: FontFaceEntry[]): string {
  if (!fontUrls || fontUrls.length === 0) {
    return "";
  }
  return fontUrls
    .map(
      (f) =>
        `@font-face { font-family: "${f.family.replace(/"/g, "")}"; src: url("${f.url}"); font-display: block; }`
    )
    .join("\n");
}

type SceneViewProps = {
  card: SceneCardMeta;
  brandDna: BrandDnaData;
  isVertical: boolean;
};

const SceneView: React.FC<SceneViewProps> = ({ card, brandDna, isVertical }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const palette = brandDna.color_palette;

  const entrance = spring({
    frame,
    fps,
    config: { damping: 200 },
  });
  const translateY = interpolate(entrance, [0, 1], [28, 0]);
  const opacity = interpolate(frame, [0, Math.max(1, Math.round(fps * 0.25))], [0, 1], {
    extrapolateRight: "clamp",
  });

  if (card.asset_type === "image" && card.media_src) {
    const scale = interpolate(frame, [0, fps * 4], [1.0, 1.04], {
      extrapolateRight: "clamp",
    });
    return (
      <AbsoluteFill style={{ backgroundColor: palette.background }}>
        <Img
          src={card.media_src}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale})`,
          }}
        />
        {card.headline ? (
          <div
            style={{
              position: "absolute",
              top: isVertical ? 140 : 64,
              left: isVertical ? 56 : 80,
              right: isVertical ? 56 : 80,
              opacity,
              transform: `translateY(${translateY}px)`,
            }}
          >
            <span
              style={{
                display: "inline-block",
                backgroundColor: palette.accent,
                color: "#FFFFFF",
                padding: "10px 22px",
                borderRadius: 8,
                fontSize: isVertical ? 42 : 36,
                fontWeight: 800,
                fontFamily: buildFontStack(brandDna.typography.heading_font),
              }}
            >
              {card.headline}
            </span>
          </div>
        ) : null}
      </AbsoluteFill>
    );
  }

  if (card.asset_type === "footage" && card.media_src) {
    return (
      <AbsoluteFill
        style={{
          backgroundColor: palette.background,
          padding: isVertical ? "140px 44px 320px 44px" : "60px 96px 140px 96px",
          justifyContent: "center",
          alignItems: "center",
        }}
      >
        <div
          style={{
            width: "100%",
            height: "100%",
            borderRadius: 20,
            overflow: "hidden",
            border: `4px solid ${palette.accent}`,
            backgroundColor: palette.surface,
          }}
        >
          <OffthreadVideo
            src={card.media_src}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
          />
        </div>
      </AbsoluteFill>
    );
  }

  // Default: Intentional flat editorial motion card (no AI gradients)
  return (
    <AbsoluteFill
      style={{
        backgroundColor: palette.background,
        justifyContent: "center",
        alignItems: "center",
        padding: isVertical ? "180px 72px 340px 72px" : "96px 140px 180px 140px",
      }}
    >
      {/* Subtle flat editorial framing bar */}
      <div
        style={{
          position: "absolute",
          top: isVertical ? 96 : 56,
          left: isVertical ? 72 : 120,
          width: 72,
          height: 8,
          backgroundColor: palette.accent,
          borderRadius: 4,
        }}
      />
      <div
        style={{
          width: "100%",
          backgroundColor: palette.surface,
          borderLeft: `10px solid ${palette.accent}`,
          borderRadius: 16,
          padding: isVertical ? "56px 48px" : "64px 72px",
          opacity,
          transform: `translateY(${translateY}px)`,
        }}
      >
        <div
          style={{
            fontSize: isVertical ? 68 : 64,
            lineHeight: 1.15,
            fontWeight: 800,
            color: palette.primary_text,
            fontFamily: buildFontStack(brandDna.typography.heading_font),
            letterSpacing: "-0.02em",
          }}
        >
          {card.headline}
        </div>
        {card.body_hint ? (
          <div
            style={{
              marginTop: 24,
              fontSize: isVertical ? 32 : 28,
              lineHeight: 1.4,
              fontWeight: 500,
              color: palette.secondary_text,
              fontFamily: buildFontStack(brandDna.typography.body_font),
            }}
          >
            {card.body_hint}
          </div>
        ) : null}
      </div>
    </AbsoluteFill>
  );
};

export const MainVideo: React.FC<AutoVideoProps> = ({
  timeline,
  brandDna,
  sceneCards,
  fontUrls,
}) => {
  const frame = useCurrentFrame();
  const { width, height, fps } = useVideoConfig();
  const isVertical = height > width;
  const palette = brandDna.color_palette;
  const fontFaceCss = buildFontFaceCss(fontUrls);

  const activeSubtitle = timeline.subtitles.find(
    (sub) => frame >= sub.start_frame && frame < sub.end_frame
  );

  return (
    <AbsoluteFill style={{ backgroundColor: palette.background }}>
      {fontFaceCss ? <style>{fontFaceCss}</style> : null}
      {timeline.scenes.map((scene) => {
        const card: SceneCardMeta = sceneCards[scene.scene_id] ?? {
          scene_id: scene.scene_id,
          asset_type: "motion_card",
          headline: scene.scene_id.toUpperCase(),
          body_hint: "",
        };
        return (
          <Sequence
            key={scene.scene_id}
            from={scene.start_frame}
            durationInFrames={scene.duration_frames}
            premountFor={fps}
          >
            <SceneView card={card} brandDna={brandDna} isVertical={isVertical} />
          </Sequence>
        );
      })}

      {/* UI Safe-Zone Subtitle Overlay */}
      {activeSubtitle ? (
        <div
          style={{
            position: "absolute",
            left: isVertical ? 64 : 160,
            right: isVertical ? 64 : 160,
            bottom: isVertical ? 260 : 68,
            display: "flex",
            justifyContent: "center",
          }}
        >
          <div
            style={{
              backgroundColor: "rgba(18, 20, 23, 0.88)",
              border: `2px solid ${palette.accent}`,
              color: palette.primary_text,
              padding: isVertical ? "18px 28px" : "14px 26px",
              borderRadius: 12,
              fontSize: isVertical ? 44 : 38,
              fontWeight: 800,
              textAlign: "center",
              lineHeight: 1.25,
              fontFamily: buildFontStack(brandDna.typography.subtitle_font),
            }}
          >
            {activeSubtitle.text}
          </div>
        </div>
      ) : null}
    </AbsoluteFill>
  );
};
