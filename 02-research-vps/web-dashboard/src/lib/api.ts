export const API_URL =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") || "http://127.0.0.1:8000";
export const API_SECRET =
  process.env.NEXT_PUBLIC_API_SECRET || "change_me_secret";

export interface OutlierItem {
  video_id: string;
  channel_id: string;
  channel_name: string;
  title: string;
  thumbnail_url: string;
  published_at: string | null;
  duration_sec: number;
  view_count: number;
  subscriber_count: number;
  outlier_score: number;
  views_per_24h: number;
  view_to_sub_ratio: number;
  is_short: boolean;
  language: string;
  title_formula: string;
  url: string;
}

export interface JobComment {
  author: string;
  text: string;
  likes: number;
}

export interface JobItem {
  id: number;
  video_id: string;
  url: string;
  title: string;
  channel_name: string;
  language: string;
  outlier_score: number;
  target_channel_id: string | null;
  status: string;
  notes: string;
  transcript_text: string;
  comments_json: string;
  comments?: (JobComment | string)[];
  topic_brief_json: string;
  error_message: string;
  created_at: string;
  updated_at: string;
}

export interface SeedItem {
  id: number;
  kind: "keyword" | "channel";
  value: string;
  language: string;
  enabled: boolean;
  created_at: string;
  last_run_at: string | null;
  last_status: string | null;
}

export interface HarvesterRunItem {
  id: number;
  started_at: string;
  finished_at: string | null;
  status: string;
  channels_synced: number;
  videos_upserted: number;
  message: string;
}

async function apiFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-API-Key": API_SECRET,
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export function fetchOutliers(params: {
  language?: string;
  is_short?: string;
  min_outlier_score?: number;
}) {
  const qs = new URLSearchParams();
  if (params.language) qs.set("language", params.language);
  if (params.is_short === "true" || params.is_short === "false") {
    qs.set("is_short", params.is_short);
  }
  if (params.min_outlier_score && params.min_outlier_score > 0) {
    qs.set("min_outlier_score", String(params.min_outlier_score));
  }
  const suffix = qs.toString() ? `?${qs.toString()}` : "";
  return apiFetch<{ count: number; items: OutlierItem[] }>(`/api/outliers${suffix}`);
}

export function queueVideoJob(payload: {
  video_id?: string;
  url?: string;
  language?: string;
  target_channel_id?: string;
}) {
  return apiFetch<JobItem>("/api/jobs/from-video", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function fetchJobs(status?: string) {
  const suffix = status ? `?status=${encodeURIComponent(status)}` : "";
  return apiFetch<{ count: number; items: JobItem[] }>(`/api/jobs${suffix}`);
}

export function fetchJobDetail(id: number) {
  return apiFetch<JobItem>(`/api/jobs/${id}`);
}

export function patchJob(
  id: number,
  payload: { target_channel_id?: string; notes?: string; status?: string }
) {
  return apiFetch<JobItem>(`/api/jobs/${id}`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function fetchTopicBrief(id: number) {
  return apiFetch<Record<string, unknown>>(`/api/jobs/${id}/topic-brief`);
}

export function fetchSeeds() {
  return apiFetch<{ count: number; items: SeedItem[] }>("/api/seeds");
}

export function createSeed(payload: {
  kind: "keyword" | "channel";
  value: string;
  language: string;
}) {
  return apiFetch<SeedItem>("/api/seeds", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteSeed(id: number) {
  return apiFetch<{ deleted: boolean }>(`/api/seeds/${id}`, {
    method: "DELETE",
  });
}

export function runHarvester() {
  return apiFetch<Record<string, unknown>>("/api/harvester/run", {
    method: "POST",
  });
}

export function fetchHarvesterRuns() {
  return apiFetch<{ items: HarvesterRunItem[] }>("/api/harvester/runs");
}
