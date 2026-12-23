"use client";

import { useCallback, useEffect, useState } from "react";
import {
  createSeed,
  deleteSeed,
  fetchHarvesterRuns,
  fetchJobDetail,
  fetchJobs,
  fetchOutliers,
  fetchSeeds,
  fetchTopicBrief,
  HarvesterRunItem,
  JobItem,
  OutlierItem,
  patchJob,
  queueVideoJob,
  runHarvester,
  SeedItem,
} from "@/lib/api";

type TabId = "outliers" | "deep-dive" | "backlog" | "seeds";

const JOB_STATUSES = [
  "NEED_SCRAPE",
  "SCRAPING",
  "READY_FOR_AGENT",
  "APPROVED",
  "RENDERING",
  "DONE",
  "FAILED",
];

const STATUS_BADGE_STYLE: Record<string, string> = {
  NEW: "bg-slate-100 text-slate-700 border-slate-200",
  NEED_SCRAPE: "bg-amber-50 text-amber-700 border-amber-200",
  SCRAPING: "bg-sky-50 text-sky-700 border-sky-200",
  READY_FOR_AGENT: "bg-emerald-50 text-emerald-700 border-emerald-200",
  APPROVED: "bg-indigo-50 text-indigo-700 border-indigo-200",
  RENDERING: "bg-violet-50 text-violet-700 border-violet-200",
  DONE: "bg-slate-100 text-slate-600 border-slate-200",
  FAILED: "bg-rose-50 text-rose-700 border-rose-200",
};

function fmtNum(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`;
  return String(Math.round(n));
}

export default function ResearchDashboardPage() {
  const [activeTab, setActiveTab] = useState<TabId>("outliers");
  const [notice, setNotice] = useState<string>("");
  const [error, setError] = useState<string>("");

  // 1. Outliers state
  const [outliers, setOutliers] = useState<OutlierItem[]>([]);
  const [langFilter, setLangFilter] = useState<string>("");
  const [formatFilter, setFormatFilter] = useState<string>("");
  const [minScore, setMinScore] = useState<number>(1.5);
  const [manualUrl, setManualUrl] = useState<string>("");
  const [manualLang, setManualLang] = useState<string>("en");

  // 2 & 3. Jobs & Deep Dive state
  const [jobs, setJobs] = useState<JobItem[]>([]);
  const [selectedJob, setSelectedJob] = useState<JobItem | null>(null);
  const [topicBriefText, setTopicBriefText] = useState<string>("");
  const [channelEdits, setChannelEdits] = useState<Record<number, string>>({});

  // 4. Seeds & Harvester state
  const [seeds, setSeeds] = useState<SeedItem[]>([]);
  const [runs, setRuns] = useState<HarvesterRunItem[]>([]);
  const [seedKind, setSeedKind] = useState<"keyword" | "channel">("keyword");
  const [seedValue, setSeedValue] = useState<string>("");
  const [seedLang, setSeedLang] = useState<string>("en");
  const [runningHarvest, setRunningHarvest] = useState<boolean>(false);

  const flash = (msg: string) => {
    setError("");
    setNotice(msg);
    setTimeout(() => setNotice(""), 4000);
  };

  const loadOutliers = useCallback(async () => {
    try {
      const res = await fetchOutliers({
        language: langFilter || undefined,
        is_short: formatFilter || undefined,
        min_outlier_score: minScore,
      });
      setOutliers(res.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể tải danh sách Outlier");
    }
  }, [langFilter, formatFilter, minScore]);

  const loadJobs = useCallback(async () => {
    try {
      const res = await fetchJobs();
      setJobs(res.items);
      const map: Record<number, string> = {};
      for (const j of res.items) {
        map[j.id] = j.target_channel_id || "";
      }
      setChannelEdits(map);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể tải hàng đợi Jobs");
    }
  }, []);

  const loadSeedsAndRuns = useCallback(async () => {
    try {
      const [sRes, rRes] = await Promise.all([fetchSeeds(), fetchHarvesterRuns()]);
      setSeeds(sRes.items);
      setRuns(rRes.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể tải Seeds");
    }
  }, []);

  useEffect(() => {
    loadOutliers();
    loadJobs();
    loadSeedsAndRuns();
  }, [loadOutliers, loadJobs, loadSeedsAndRuns]);

  const handleQueueOutlier = async (videoId: string) => {
    try {
      const job = await queueVideoJob({ video_id: videoId });
      flash(`Đã đưa video ${videoId} vào hàng đợi (Job #${job.id} · NEED_SCRAPE).`);
      loadJobs();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể tạo job");
    }
  };

  const handleManualUrlSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!manualUrl.trim()) return;
    try {
      const job = await queueVideoJob({ url: manualUrl.trim(), language: manualLang });
      setManualUrl("");
      flash(`Đã tạo Job #${job.id} (NEED_SCRAPE) từ URL nhập tay.`);
      loadJobs();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể tạo job từ URL");
    }
  };

  const openDeepDive = async (jobId: number) => {
    try {
      const [detail, brief] = await Promise.all([
        fetchJobDetail(jobId),
        fetchTopicBrief(jobId),
      ]);
      setSelectedJob(detail);
      setTopicBriefText(JSON.stringify(brief, null, 2));
      setActiveTab("deep-dive");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể mở Deep Dive");
    }
  };

  const handleCopyBrief = async () => {
    if (!topicBriefText) return;
    await navigator.clipboard.writeText(topicBriefText);
    flash("Đã copy topic_brief.json vào clipboard cho 02-strategist.");
  };

  const handleDownloadBrief = () => {
    if (!topicBriefText || !selectedJob) return;
    const blob = new Blob([topicBriefText], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `topic_brief_job_${selectedJob.id}.json`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const handleUpdateJob = async (
    jobId: number,
    updates: { status?: string; target_channel_id?: string }
  ) => {
    try {
      await patchJob(jobId, updates);
      flash(`Đã cập nhật Job #${jobId}.`);
      loadJobs();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Không thể cập nhật job");
    }
  };

  const handleCreateSeed = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!seedValue.trim()) return;
    try {
      await createSeed({ kind: seedKind, value: seedValue.trim(), language: seedLang });
      setSeedValue("");
      flash("Đã thêm seed mới.");
      loadSeedsAndRuns();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể thêm seed");
    }
  };

  const handleDeleteSeed = async (id: number) => {
    try {
      await deleteSeed(id);
      flash(`Đã xóa seed #${id}.`);
      loadSeedsAndRuns();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không thể xóa seed");
    }
  };

  const handleTriggerHarvester = async () => {
    setRunningHarvest(true);
    try {
      const res = await runHarvester();
      flash(`Kết quả quét: ${String(res.status || "DONE")} — ${String(res.message || "")}`);
      loadSeedsAndRuns();
      loadOutliers();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Lỗi chạy Harvester");
    } finally {
      setRunningHarvest(false);
    }
  };

  const topOutlierScore = outliers.length
    ? Math.max(...outliers.map((o) => o.outlier_score))
    : 0;
  const needScrapeCount = jobs.filter((j) => j.status === "NEED_SCRAPE").length;
  const readyCount = jobs.filter(
    (j) => j.status === "READY_FOR_AGENT" || j.status === "APPROVED"
  ).length;

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      {/* Top Sticky Navigation Bar */}
      <header className="sticky top-0 z-20 border-b border-slate-200/80 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3.5 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-slate-900 text-sm font-bold text-white shadow-sm">
              AV
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h1 className="text-base font-bold tracking-tight text-slate-900">
                  auto-video-system
                </h1>
                <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-700 ring-1 ring-inset ring-emerald-200">
                  Local-first
                </span>
              </div>
              <p className="text-xs text-slate-500">
                Outlier Research · Deep Dive · Topic Backlog · Seed Manager
              </p>
            </div>
          </div>

          <nav className="flex flex-wrap items-center gap-1 rounded-xl bg-slate-100 p-1">
            {(
              [
                ["outliers", "Outlier Feed", outliers.length],
                ["deep-dive", "Deep Dive", null],
                ["backlog", "Topic Backlog", jobs.length],
                ["seeds", "Seeds & Cron", seeds.length],
              ] as [TabId, string, number | null][]
            ).map(([id, label, count]) => {
              const active = activeTab === id;
              return (
                <button
                  key={id}
                  onClick={() => setActiveTab(id)}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-sm font-medium transition-all ${
                    active
                      ? "bg-white text-slate-900 shadow-sm ring-1 ring-slate-200/80"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  <span>{label}</span>
                  {count !== null && (
                    <span
                      className={`rounded-full px-1.5 py-0.5 text-[11px] font-semibold tabular-nums ${
                        active
                          ? "bg-slate-900 text-white"
                          : "bg-slate-200/80 text-slate-600"
                      }`}
                    >
                      {count}
                    </span>
                  )}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {/* Notifications */}
        {notice && (
          <div className="mb-5 flex items-center justify-between rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm font-medium text-emerald-800 shadow-sm">
            <span>{notice}</span>
            <button
              onClick={() => setNotice("")}
              className="text-xs font-semibold text-emerald-600 hover:text-emerald-900"
            >
              Đóng
            </button>
          </div>
        )}
        {error && (
          <div className="mb-5 flex items-center justify-between rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm font-medium text-rose-800 shadow-sm">
            <span>{error}</span>
            <button
              onClick={() => setError("")}
              className="text-xs font-semibold text-rose-600 hover:text-rose-900"
            >
              Đóng
            </button>
          </div>
        )}

        {/* KPI Summary Cards */}
        <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Video đột biến</div>
            <div className="mt-1 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">
              {outliers.length}
            </div>
          </div>
          <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Outlier cao nhất</div>
            <div className="mt-1 text-2xl font-bold tracking-tight text-orange-600 tabular-nums">
              {topOutlierScore > 0 ? `${topOutlierScore.toFixed(1)}x` : "—"}
            </div>
          </div>
          <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Chờ Home-IP kéo</div>
            <div className="mt-1 text-2xl font-bold tracking-tight text-amber-600 tabular-nums">
              {needScrapeCount}
            </div>
          </div>
          <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm">
            <div className="text-xs font-medium text-slate-500">Sẵn sàng cho Strategist</div>
            <div className="mt-1 text-2xl font-bold tracking-tight text-emerald-600 tabular-nums">
              {readyCount}
            </div>
          </div>
        </div>

        {/* TAB 1: OUTLIER FEED */}
        {activeTab === "outliers" && (
          <section className="space-y-4">
            {/* Quick Manual URL Card */}
            <form
              onSubmit={handleManualUrlSubmit}
              className="flex flex-col gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm sm:flex-row sm:items-center"
            >
              <div className="flex-1">
                <input
                  type="url"
                  required
                  placeholder="Dán URL YouTube bất kỳ để tạo job NEED_SCRAPE và test kéo bằng home-ip-worker..."
                  value={manualUrl}
                  onChange={(e) => setManualUrl(e.target.value)}
                  className="w-full rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5 text-sm text-slate-900 placeholder-slate-400 transition focus:border-slate-400 focus:bg-white focus:outline-none focus:ring-2 focus:ring-slate-900/5"
                />
              </div>
              <div className="flex items-center gap-2">
                <select
                  value={manualLang}
                  onChange={(e) => setManualLang(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2.5 text-sm font-medium text-slate-700 focus:border-slate-400 focus:bg-white focus:outline-none"
                >
                  <option value="en">EN</option>
                  <option value="vi">VI</option>
                  <option value="fr">FR</option>
                  <option value="es">ES</option>
                  <option value="ja">JA</option>
                </select>
                <button
                  type="submit"
                  className="whitespace-nowrap rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800 active:scale-[0.99]"
                >
                  + Đưa URL vào hàng đợi
                </button>
              </div>
            </form>

            {/* Filter Bar */}
            <div className="flex flex-wrap items-center gap-3 rounded-2xl border border-slate-200/80 bg-white px-4 py-3 text-sm shadow-sm">
              <label className="flex items-center gap-2 text-slate-600">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Ngôn ngữ
                </span>
                <select
                  value={langFilter}
                  onChange={(e) => setLangFilter(e.target.value)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-sm font-medium text-slate-800 focus:border-slate-400 focus:outline-none"
                >
                  <option value="">Tất cả</option>
                  <option value="en">English (EN)</option>
                  <option value="vi">Tiếng Việt (VI)</option>
                </select>
              </label>

              <label className="flex items-center gap-2 text-slate-600">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Định dạng
                </span>
                <select
                  value={formatFilter}
                  onChange={(e) => setFormatFilter(e.target.value)}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-sm font-medium text-slate-800 focus:border-slate-400 focus:outline-none"
                >
                  <option value="">Tất cả (16:9 & 9:16)</option>
                  <option value="true">Shorts (9:16)</option>
                  <option value="false">Long-form (16:9)</option>
                </select>
              </label>

              <label className="flex items-center gap-2 text-slate-600">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Outlier &ge;
                </span>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  value={minScore}
                  onChange={(e) => setMinScore(Number(e.target.value) || 0)}
                  className="w-20 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-sm font-medium text-slate-800 tabular-nums focus:border-slate-400 focus:outline-none"
                />
              </label>

              <button
                onClick={loadOutliers}
                className="ml-auto rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-50"
              >
                Làm mới
              </button>
            </div>

            {/* Outliers Table */}
            <div className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="px-5 py-3.5">Video & Kênh</th>
                      <th className="px-3 py-3.5">Outlier</th>
                      <th className="px-3 py-3.5">View / Sub</th>
                      <th className="px-3 py-3.5">View / 24h</th>
                      <th className="px-3 py-3.5">Định dạng</th>
                      <th className="px-5 py-3.5 text-right">Thao tác</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {outliers.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="px-5 py-12 text-center text-slate-400">
                          Không có video đột biến nào khớp bộ lọc hiện tại.
                        </td>
                      </tr>
                    ) : (
                      outliers.map((item) => (
                        <tr
                          key={item.video_id}
                          className="transition-colors hover:bg-slate-50/80"
                        >
                          <td className="px-5 py-3.5">
                            <div className="flex items-start gap-3.5">
                              {item.thumbnail_url && (
                                <img
                                  src={item.thumbnail_url}
                                  alt={item.title}
                                  className="h-14 w-24 shrink-0 rounded-lg border border-slate-200 object-cover"
                                />
                              )}
                              <div className="min-w-0">
                                <a
                                  href={item.url}
                                  target="_blank"
                                  rel="noreferrer"
                                  className="line-clamp-2 font-semibold text-slate-900 transition hover:text-orange-600"
                                >
                                  {item.title}
                                </a>
                                <div className="mt-1 flex flex-wrap items-center gap-1.5 text-xs text-slate-500">
                                  <span className="font-medium text-slate-700">
                                    {item.channel_name}
                                  </span>
                                  <span>·</span>
                                  <span className="tabular-nums">
                                    {fmtNum(item.view_count)} views
                                  </span>
                                  <span>·</span>
                                  <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-slate-600">
                                    {item.language}
                                  </span>
                                  {item.title_formula && item.title_formula !== "Unclassified" && (
                                    <span className="rounded bg-orange-50 px-1.5 py-0.5 text-[10px] font-medium text-orange-700">
                                      {item.title_formula}
                                    </span>
                                  )}
                                </div>
                              </div>
                            </div>
                          </td>
                          <td className="px-3 py-3.5">
                            <span className="inline-flex items-center rounded-lg bg-orange-50 px-2.5 py-1 text-sm font-bold text-orange-700 tabular-nums ring-1 ring-inset ring-orange-200/70">
                              {item.outlier_score.toFixed(2)}x
                            </span>
                          </td>
                          <td className="px-3 py-3.5 font-medium text-slate-700 tabular-nums">
                            {item.view_to_sub_ratio.toFixed(2)}x
                          </td>
                          <td className="px-3 py-3.5 font-semibold text-emerald-700 tabular-nums">
                            +{fmtNum(item.views_per_24h)}/24h
                          </td>
                          <td className="px-3 py-3.5">
                            <span
                              className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                                item.is_short
                                  ? "bg-sky-50 text-sky-700 ring-1 ring-inset ring-sky-200"
                                  : "bg-slate-100 text-slate-700 ring-1 ring-inset ring-slate-200"
                              }`}
                            >
                              {item.is_short ? "9:16 Short" : "16:9 Long"}
                            </span>
                          </td>
                          <td className="px-5 py-3.5 text-right">
                            <button
                              onClick={() => handleQueueOutlier(item.video_id)}
                              className="rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-800 shadow-sm transition hover:border-slate-900 hover:bg-slate-900 hover:text-white"
                            >
                              Đưa vào hàng đợi phân tích
                            </button>
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}

        {/* TAB 2: DEEP DIVE PANEL */}
        {activeTab === "deep-dive" && (
          <section className="space-y-4">
            {!selectedJob ? (
              <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center shadow-sm">
                <p className="text-sm font-medium text-slate-600">
                  Chưa chọn job nào để xem Deep Dive.
                </p>
                <p className="mt-1 text-xs text-slate-400">
                  Mở tab <strong>Topic Backlog</strong> và bấm <strong>Mở Deep Dive</strong> trên bất kỳ job nào để đọc transcript, bình luận và xuất{" "}
                  <code>topic_brief.json</code>.
                </p>
                <button
                  onClick={() => setActiveTab("backlog")}
                  className="mt-4 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  Đi tới Topic Backlog
                </button>
              </div>
            ) : (
              <div className="space-y-4">
                <div className="flex flex-col justify-between gap-4 rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm sm:flex-row sm:items-center">
                  <div>
                    <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
                      <span className="font-mono font-semibold text-slate-700">
                        Job #{selectedJob.id}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[11px] font-semibold ${
                          STATUS_BADGE_STYLE[selectedJob.status] ||
                          "bg-slate-100 text-slate-700 border-slate-200"
                        }`}
                      >
                        {selectedJob.status}
                      </span>
                      <span>·</span>
                      <span>{selectedJob.channel_name}</span>
                    </div>
                    <h2 className="mt-1.5 text-lg font-bold text-slate-900">
                      {selectedJob.title}
                    </h2>
                  </div>
                  <div className="flex shrink-0 gap-2">
                    <button
                      onClick={handleCopyBrief}
                      className="rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-slate-800"
                    >
                      Copy topic_brief.json
                    </button>
                    <button
                      onClick={handleDownloadBrief}
                      className="rounded-xl border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 shadow-sm transition hover:bg-slate-50"
                    >
                      Tải JSON
                    </button>
                  </div>
                </div>

                <div className="grid gap-4 lg:grid-cols-2">
                  <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
                    <h3 className="mb-3 text-sm font-bold text-slate-900">
                      Transcript sạch
                    </h3>
                    <div className="max-h-[28rem] overflow-y-auto rounded-xl border border-slate-100 bg-slate-50 p-4">
                      <pre className="whitespace-pre-wrap font-sans text-sm leading-relaxed text-slate-700">
                        {selectedJob.transcript_text ||
                          "(Chưa có transcript — hãy chạy home-ip-worker --once để kéo từ YouTube)"}
                      </pre>
                    </div>
                  </div>

                  <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
                    <h3 className="mb-3 text-sm font-bold text-slate-900">
                      Bình luận nổi bật ({selectedJob.comments?.length || 0})
                    </h3>
                    <div className="max-h-[28rem] space-y-2.5 overflow-y-auto pr-1 text-sm">
                      {(selectedJob.comments || []).length === 0 ? (
                        <p className="rounded-xl border border-slate-100 bg-slate-50 p-4 text-xs text-slate-400">
                          (Chưa có bình luận)
                        </p>
                      ) : (
                        (selectedJob.comments || []).map((c, idx) =>
                          typeof c === "string" ? (
                            <div
                              key={idx}
                              className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-slate-700"
                            >
                              {c}
                            </div>
                          ) : (
                            <div
                              key={idx}
                              className="rounded-xl border border-slate-100 bg-slate-50 p-3.5"
                            >
                              <div className="mb-1 flex items-center justify-between text-xs">
                                <span className="font-semibold text-slate-900">
                                  {c.author}
                                </span>
                                <span className="rounded-full bg-white px-2 py-0.5 font-medium text-slate-500 ring-1 ring-slate-200/70 tabular-nums">
                                  {c.likes} likes
                                </span>
                              </div>
                              <p className="text-xs leading-relaxed text-slate-700">
                                {c.text}
                              </p>
                            </div>
                          )
                        )
                      )}
                    </div>
                  </div>
                </div>
              </div>
            )}
          </section>
        )}

        {/* TAB 3: TOPIC BACKLOG */}
        {activeTab === "backlog" && (
          <section className="space-y-3">
            <div className="flex items-center justify-between">
              <p className="text-xs text-slate-500">
                Quản lý luồng từ <code>NEED_SCRAPE</code> &rarr; <code>READY_FOR_AGENT</code>{" "}
                &rarr; <code>RENDERING</code> &rarr; <code>DONE</code>
              </p>
              <button
                onClick={loadJobs}
                className="rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50"
              >
                Làm mới hàng đợi
              </button>
            </div>

            <div className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white shadow-sm">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead className="border-b border-slate-200 bg-slate-50/80 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    <tr>
                      <th className="px-4 py-3.5">ID</th>
                      <th className="px-4 py-3.5">Chủ đề / Video</th>
                      <th className="px-3 py-3.5">Kênh đích (target_channel_id)</th>
                      <th className="px-3 py-3.5">Trạng thái</th>
                      <th className="px-4 py-3.5 text-right">Deep Dive</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {jobs.map((job) => (
                      <tr key={job.id} className="transition-colors hover:bg-slate-50/80">
                        <td className="px-4 py-3.5 font-mono text-xs font-semibold text-slate-500">
                          #{job.id}
                        </td>
                        <td className="px-4 py-3.5">
                          <div className="font-semibold text-slate-900">
                            {job.title || job.video_id}
                          </div>
                          <div className="mt-0.5 text-xs text-slate-500">
                            {job.channel_name} ·{" "}
                            <span className="uppercase">{job.language}</span>
                            {job.error_message ? (
                              <span className="ml-2 font-medium text-rose-600">
                                Lỗi: {job.error_message}
                              </span>
                            ) : null}
                          </div>
                        </td>
                        <td className="px-3 py-3.5">
                          <div className="flex items-center gap-1.5">
                            <input
                              type="text"
                              placeholder="vd: ch_vi_01"
                              value={channelEdits[job.id] ?? ""}
                              onChange={(e) =>
                                setChannelEdits((prev) => ({
                                  ...prev,
                                  [job.id]: e.target.value,
                                }))
                              }
                              className="w-36 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-800 focus:border-slate-400 focus:bg-white focus:outline-none"
                            />
                            <button
                              onClick={() =>
                                handleUpdateJob(job.id, {
                                  target_channel_id: channelEdits[job.id] || "",
                                })
                              }
                              className="rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                            >
                              Lưu
                            </button>
                          </div>
                        </td>
                        <td className="px-3 py-3.5">
                          <select
                            value={job.status}
                            onChange={(e) =>
                              handleUpdateJob(job.id, { status: e.target.value })
                            }
                            className={`rounded-lg border px-2.5 py-1 text-xs font-semibold focus:outline-none ${
                              STATUS_BADGE_STYLE[job.status] ||
                              "bg-slate-50 text-slate-700 border-slate-200"
                            }`}
                          >
                            {JOB_STATUSES.map((st) => (
                              <option
                                key={st}
                                value={st}
                                className="bg-white text-slate-900"
                              >
                                {st}
                              </option>
                            ))}
                          </select>
                        </td>
                        <td className="px-4 py-3.5 text-right">
                          <button
                            onClick={() => openDeepDive(job.id)}
                            className="rounded-xl bg-slate-900 px-3 py-1.5 text-xs font-semibold text-white shadow-sm transition hover:bg-slate-800"
                          >
                            Mở Deep Dive
                          </button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </section>
        )}

        {/* TAB 4: SEED & CRON MANAGER */}
        {activeTab === "seeds" && (
          <section className="space-y-5">
            <div className="flex flex-col gap-3 rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm lg:flex-row lg:items-center lg:justify-between">
              <form
                onSubmit={handleCreateSeed}
                className="flex flex-wrap items-center gap-2"
              >
                <select
                  value={seedKind}
                  onChange={(e) =>
                    setSeedKind(e.target.value as "keyword" | "channel")
                  }
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-medium text-slate-700 focus:border-slate-400 focus:bg-white focus:outline-none"
                >
                  <option value="keyword">Từ khóa hạt giống</option>
                  <option value="channel">Channel ID đối thủ</option>
                </select>
                <input
                  type="text"
                  required
                  placeholder={
                    seedKind === "keyword" ? "vd: dark psychology" : "vd: UC_xxx..."
                  }
                  value={seedValue}
                  onChange={(e) => setSeedValue(e.target.value)}
                  className="w-64 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-sm text-slate-900 placeholder-slate-400 focus:border-slate-400 focus:bg-white focus:outline-none"
                />
                <select
                  value={seedLang}
                  onChange={(e) => setSeedLang(e.target.value)}
                  className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-2 text-sm font-medium text-slate-700"
                >
                  <option value="en">EN</option>
                  <option value="vi">VI</option>
                  <option value="fr">FR</option>
                  <option value="es">ES</option>
                  <option value="ja">JA</option>
                </select>
                <button
                  type="submit"
                  className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-slate-800"
                >
                  + Thêm Seed
                </button>
              </form>

              <button
                onClick={handleTriggerHarvester}
                disabled={runningHarvest}
                className="rounded-xl bg-orange-600 px-4 py-2 text-sm font-semibold text-white shadow-sm transition hover:bg-orange-500 disabled:opacity-50"
              >
                {runningHarvest ? "Đang quét..." : "Chạy quét thử (Harvester)"}
              </button>
            </div>

            <div className="grid gap-4 lg:grid-cols-2">
              <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
                <h3 className="mb-3 text-sm font-bold text-slate-900">
                  Danh sách Seeds ({seeds.length})
                </h3>
                <div className="space-y-2.5 text-sm">
                  {seeds.map((s) => (
                    <div
                      key={s.id}
                      className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 px-3.5 py-2.5"
                    >
                      <div>
                        <span className="mr-2 rounded-md bg-white px-2 py-0.5 text-[11px] font-semibold uppercase text-orange-700 ring-1 ring-slate-200">
                          {s.kind}
                        </span>
                        <span className="font-semibold text-slate-900">{s.value}</span>
                        <span className="ml-2 text-xs font-medium uppercase text-slate-400">
                          {s.language}
                        </span>
                        {s.last_status && (
                          <div className="mt-0.5 text-xs text-slate-500">
                            Trạng thái: {s.last_status}
                          </div>
                        )}
                      </div>
                      <button
                        onClick={() => handleDeleteSeed(s.id)}
                        className="rounded-lg px-2 py-1 text-xs font-semibold text-rose-600 transition hover:bg-rose-50"
                      >
                        Xóa
                      </button>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
                <h3 className="mb-3 text-sm font-bold text-slate-900">
                  Lịch sử quét gần nhất
                </h3>
                <div className="space-y-2.5 text-xs">
                  {runs.length === 0 ? (
                    <p className="text-slate-400">Chưa có lịch sử quét.</p>
                  ) : (
                    runs.map((r) => (
                      <div
                        key={r.id}
                        className="rounded-xl border border-slate-100 bg-slate-50 p-3"
                      >
                        <div className="flex items-center justify-between font-semibold text-slate-800">
                          <span>
                            Run #{r.id} · {r.status}
                          </span>
                          <span className="font-normal text-slate-400 tabular-nums">
                            {r.started_at.slice(0, 19).replace("T", " ")}
                          </span>
                        </div>
                        <p className="mt-1 text-slate-600">{r.message}</p>
                      </div>
                    ))
                  )}
                </div>
              </div>
            </div>
          </section>
        )}
      </main>
    </div>
  );
}
