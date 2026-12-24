import React from "react";
import { Composition, type CalculateMetadataFunction } from "remotion";
import { MainVideo } from "./templates/_template/MainVideo";
import type { AutoVideoProps } from "./types";

const defaultProps: AutoVideoProps = {
  timeline: {
    fps: 30,
    width: 1080,
    height: 1920,
    total_frames: 150,
    audio_path: "",
    bgm_path: null,
    scenes: [
      {
        scene_id: "s01",
        start_frame: 0,
        duration_frames: 150,
        asset_path: "",
        transition: "cut",
      },
    ],
    subtitles: [
      {
        text: "auto-video-system template preview",
        start_frame: 0,
        end_frame: 150,
      },
    ],
    sfx_events: [],
  },
  brandDna: {
    channel_id: "ch_template_001",
    aspect_ratio: "9:16",
    language: "vi",
    color_palette: {
      background: "#121417",
      surface: "#1C2026",
      primary_text: "#F5F2EB",
      secondary_text: "#A6ADB8",
      accent: "#E85D2A",
    },
    typography: {
      heading_font: "Inter, sans-serif",
      body_font: "Inter, sans-serif",
      subtitle_font: "Inter, sans-serif",
    },
  },
  sceneCards: {
    s01: {
      scene_id: "s01",
      asset_type: "motion_card",
      headline: "AUTO-VIDEO-SYSTEM",
      body_hint: "Flat intentional editorial template (16:9 & 9:16)",
    },
  },
};

const calculateMetadata: CalculateMetadataFunction<AutoVideoProps> = async ({ props }) => {
  const tl = props.timeline;
  return {
    durationInFrames: Math.max(1, tl.total_frames),
    fps: tl.fps || 30,
    width: tl.width || 1080,
    height: tl.height || 1920,
  };
};

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="AutoVideoMain"
      component={MainVideo}
      durationInFrames={150}
      fps={30}
      width={1080}
      height={1920}
      defaultProps={defaultProps}
      calculateMetadata={calculateMetadata}
    />
  );
};
