export type TimelineSceneTrack = {
  scene_id: string;
  start_frame: number;
  duration_frames: number;
  asset_path: string;
  transition?: string | null;
};

export type TimelineSubtitleTrack = {
  text: string;
  start_frame: number;
  end_frame: number;
};

export type WordTimingEntry = {
  word: string;
  start: number;
  end: number;
};

export type TimelineSfxEvent = {
  sfx_tag: string;
  start_frame: number;
  volume_db: number;
};

export type TimelineData = {
  fps: number;
  width: number;
  height: number;
  total_frames: number;
  audio_path: string;
  bgm_path?: string | null;
  scenes: TimelineSceneTrack[];
  subtitles: TimelineSubtitleTrack[];
  sfx_events: TimelineSfxEvent[];
};

export type BrandDnaData = {
  channel_id: string;
  aspect_ratio: "16:9" | "9:16";
  language: string;
  color_palette: {
    background: string;
    surface: string;
    primary_text: string;
    secondary_text: string;
    accent: string;
  };
  typography: {
    heading_font: string;
    body_font: string;
    subtitle_font: string;
  };
};

export type SceneCardMeta = {
  scene_id: string;
  asset_type: "motion_card" | "image" | "footage";
  headline: string;
  body_hint: string;
  media_src?: string;
  clip_seconds?: number;
  display_data?: Record<string, unknown> | null;
};

export type FontFaceEntry = {
  family: string;
  url: string;
};

export type CoverData = {
  league?: string;
  matchup: string;
  headline?: string;
  subhead?: string;
};

export type AutoVideoProps = {
  timeline: TimelineData;
  brandDna: BrandDnaData;
  sceneCards: Record<string, SceneCardMeta>;
  fontUrls?: FontFaceEntry[];
  alignmentWords?: WordTimingEntry[];
  thumbnailText?: string;
  coverImageSrc?: string;
  coverData?: CoverData;
};
