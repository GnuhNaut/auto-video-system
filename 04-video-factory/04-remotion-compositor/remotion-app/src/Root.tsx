import React from "react";
import { Composition, type CalculateMetadataFunction } from "remotion";
import { MainVideo } from "./templates/_template/MainVideo";
import { EditorialFootball } from "./templates/football_reels_vi/EditorialFootball";
import { FootballCover } from "./templates/football_reels_vi/FootballCover";
import { DongTaMain } from "./templates/dong_ta/DongTaMain";
import { DongTaCover } from "./templates/dong_ta/DongTaCover";
import { HoangMain } from "./templates/hoang/HoangMain";
import { HoangCover } from "./templates/hoang/HoangCover";
import type { AutoVideoProps } from "./types";

/**
 * Multi-channel template registry.
 * Register custom per-channel components by channel_id here;
 * unregistered channels automatically fall back to `_template` (MainVideo).
 */
export const TEMPLATE_REGISTRY: Record<string, React.FC<AutoVideoProps>> = {
  _template: MainVideo,
  football_reels_vi: EditorialFootball,
  dong_ta: DongTaMain,
  hoang: HoangMain,
};

export const ChannelRouter: React.FC<AutoVideoProps> = (props) => {
  const channelId = props.brandDna?.channel_id || "_template";
  const TemplateComponent = TEMPLATE_REGISTRY[channelId] ?? TEMPLATE_REGISTRY._template;
  return <TemplateComponent {...props} />;
};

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
      heading_font: "Be Vietnam Pro",
      body_font: "Inter",
      subtitle_font: "Be Vietnam Pro",
    },
  },
  sceneCards: {
    s01: {
      scene_id: "s01",
      asset_type: "motion_card",
      headline: "AUTO-VIDEO-SYSTEM",
      body_hint: "",
    },
  },
  fontUrls: [],
  badgeUrls: {},
  thumbnailText: "CẦN THẮNG 5 BÀN",
  coverData: {
    league: "V-LEAGUE · ĐÁ BÙ VÒNG 8",
    home_team: "CAHN",
    away_team: "BẮC NINH",
    home_badge: "cahn",
    away_badge: "bac_ninh",
    home_color: "#E11D48",
    away_color: "#F59E0B",
    headline_top: "CẦN THẮNG",
    headline_accent: "5 BÀN",
    subhead: "BẪY CÁCH BIỆT HÀNG ĐẪY",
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
    <>
      <Composition
        id="AutoVideoMain"
        component={ChannelRouter}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
        calculateMetadata={calculateMetadata}
      />
      <Composition
        id="FootballCover"
        component={FootballCover}
        durationInFrames={1}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
      />
      <Composition
        id="DongTaMain"
        component={DongTaMain}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
        calculateMetadata={calculateMetadata}
      />
      <Composition
        id="DongTaCover"
        component={DongTaCover}
        durationInFrames={1}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
      />
      <Composition
        id="HoangMain"
        component={HoangMain}
        durationInFrames={150}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
        calculateMetadata={calculateMetadata}
      />
      <Composition
        id="HoangCover"
        component={HoangCover}
        durationInFrames={1}
        fps={30}
        width={1080}
        height={1920}
        defaultProps={defaultProps}
      />
    </>
  );
};
