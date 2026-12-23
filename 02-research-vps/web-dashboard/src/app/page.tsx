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
      setError(e instanceof Error ? e.message : "Failed to load outliers");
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
      setError(e instanceof Error ? e.message : "Failed to load jobs");
    }
  }, []);

  const loadSeedsAndRuns = useCallback(async () => {
    try {
      const [sRes, rRes] = await Promise.all([fetchSeeds(), fetchHarvesterRuns()]);
      setSeeds(sRes.items);
      setRuns(rRes.items);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Failed to load seeds");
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
      flash(`Đã đưa video ${videoId} vào hàng đợi (Job #${job.id} - NEED_SCRAPE).`);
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

  const handleUpdateJob = async (jobId: number, updates: { status?: string; target_channel_id?: string }) => {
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

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      {/* Header */}
      <header className="mb-6 flex flex-col gap-3 border-b border-zinc-800 pb-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-zinc-100">
            auto-video-system · Research Dashboard
          </h1>
          <p className="text-xs text-zinc-400">
            Local-first Outlier Engine · Deep Dive · Topic Backlog · Seed Manager
          </p>
        </div>
        <nav className="flex flex-wrap gap-2">
          {(
            [
              ["outliers", `1. Outlier Feed (${outliers.length})`],
              ["deep-dive", "2. Deep Dive Panel"],
              ["backlog", `3. Topic Backlog (${jobs.length})`],
              ["seeds", `4. Seed & Cron (${seeds.length})`],
            ] as [TabId, string][]
          ).map(([id, label]) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`rounded-md px-3 py-1.5 text-sm font-medium transition ${
                activeTab === id
                  ? "bg-orange-600 text-white"
                  : "bg-zinc-900 text-zinc-300 hover:bg-zinc-800"
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>

      {notice && (
        <div className="mb-4 rounded-md border border-emerald-700 bg-emerald-950/60 px-4 py-2 text-sm text-emerald-200">
          {notice}
        </div>
      )}
      {error && (
        <div className="mb-4 rounded-md border border-red-700 bg-red-950/60 px-4 py-2 text-sm text-red-200">
          {error}
        </div>
      )}

      {/* TAB 1: OUTLIER FEED */}
      {activeTab === "outliers" && (
        <section className="space-y-4">
          {/* Manual YouTube URL Quick Test */}
          <form
            onSubmit={handleManualUrlSubmit}
            className="flex flex-col gap-2 rounded-lg border border-zinc-800 bg-zinc-900/70 p-4 sm:flex-row sm:items-center"
          >
            <input
              type="url"
              required
              placeholder="Dán URL YouTube thật bất kỳ để tạo job NEED_SCRAPE test home-ip-worker..."
              value={manualUrl}
              onChange={(e) => setManualUrl(e.target.value)}
              className="flex-1 rounded-md border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100 placeholder-zinc-500 focus:border-orange-500 focus:outline-none"
            />
            <select
              value={manualLang}
              onChange={(e) => setManualLang(e.target.value)}
              className="rounded-md border border-zinc-700 bg-zinc-950 px-3 py-2 text-sm text-zinc-100"
            >
              <option value="en">EN</option>
              <option value="vi">VI</option>
              <option value="fr">FR</option>
              <option value="es">ES</option>
              <option value="ja">JA</option>
            </select>
            <button
              type="submit"
              className="rounded-md bg-orange-600 px-4 py-2 text-sm font-semibold text-white hover:bg-orange-500"
            >
              Đưa URL vào hàng đợi
            </button>
          </form>

          {/* Filters */}
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-zinc-800 bg-zinc-900/40 p-3 text-sm">
            <label className="flex items-center gap-2 text-zinc-300">
              Ngôn ngữ:
              <select
                value={langFilter}
                onChange={(e) => setLangFilter(e.target.value)}
                className="rounded border border-zinc-700 bg-zinc-950 px-2 py-1 text-zinc-100"
              >
                <option value="">Tất cả</option>
                <option value="en">English (en)</option>
                <option value="vi">Tiếng Việt (vi)</option>
              </select>
            </label>
            <label className="flex items-center gap-2 text-zinc-300">
              Định dạng:
              <select
                value={formatFilter}
                onChange={(e) => setFormatFilter(e.target.value)}
                className="rounded border border-zinc-700 bg-zinc-950 px-2 py-1 text-zinc-100"
              >
                <option value="">Tất cả (16:9 & 9:16)</option>
                <option value="true">Shorts (9:16)</option>
                <option value="false">Long-form (16:9)</option>
              </select>
            </label>
            <label className="flex items-center gap-2 text-zinc-300">
              Outlier tối thiểu:
              <input
                type="number"
                step="0.5"
                min="0"
                value={minScore}
                onChange={(e) => setMinScore(Number(e.target.value) || 0)}
                className="w-20 rounded border border-zinc-700 bg-zinc-950 px-2 py-1 text-zinc-100"
              />
            </label>
            <button
              onClick={loadOutliers}
              className="ml-auto rounded border border-zinc-700 px-3 py-1 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
            >
              Làm mới
            </button>
          </div>

          {/* Outliers Table */}
          <div className="overflow-x-auto rounded-lg border border-zinc-800">
            <table className="w-full text-left text-sm">
              <thead className="bg-zinc-900 text-xs uppercase text-zinc-400">
                <tr>
                  <th className="px-4 py-3">Video</th>
                  <th className="px-3 py-3">Outlier</th>
                  <th className="px-3 py-3">View / Sub</th>
                  <th className="px-3 py-3">View / 24h</th>
                  <th className="px-3 py-3">Loại</th>
                  <th className="px-4 py-3 text-right">Hành động</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800 bg-zinc-950/60">
                {outliers.length === 0 ? (
                  <tr>
                    <td colSpan={6} className="px-4 py-8 text-center text-zinc-500">
                      Chưa có video đột biến khớp bộ lọc. Hãy chạy seed_demo_data.py hoặc dán URL YouTube ở trên.
                    </td>
                  </tr>
                ) : (
                  outliers.map((item) => (
                    <tr key={item.video_id} className="hover:bg-zinc-900/50">
                      <td className="px-4 py-3">
                        <div className="flex items-start gap-3">
                          {item.thumbnail_url && (
                            <img
                              src={item.thumbnail_url}
                              alt={item.title}
                              className="h-14 w-24 shrink-0 rounded object-cover"
                            />
                          )}
                          <div className="min-w-0">
                            <a
                              href={item.url}
                              target="_blank"
                              rel="noreferrer"
                              className="line-clamp-2 font-medium text-zinc-100 hover:text-orange-400"
                            >
                              {item.title}
                            </a>
                            <div className="mt-1 flex flex-wrap gap-2 text-xs text-zinc-400">
                              <span>{item.channel_name}</span>
                              <span>·</span>
                              <span>{fmtNum(item.view_count)} views</span>
                              <span>·</span>
                              <span className="uppercase">{item.language}</span>
                              <span>·</span>
                              <span className="text-zinc-500">{item.title_formula}</span>
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="px-3 py-3 font-bold text-orange-400">
                        {item.outlier_score.toFixed(2)}x
                      </td>
                      <td className="px-3 py-3 text-zinc-200">
                        {item.view_to_sub_ratio.toFixed(2)}x
                      </td>
                      <td className="px-3 py-3 text-emerald-400">
                        +{fmtNum(item.views_per_24h)}/24h
                      </td>
                      <td className="px-3 py-3">
                        <span className="rounded bg-zinc-800 px-2 py-0.5 text-xs text-zinc-300">
                          {item.is_short ? "9:16 Short" : "16:9 Long"}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right">
                        <button
                          onClick={() => handleQueueOutlier(item.video_id)}
                          className="rounded-md bg-zinc-800 px-3 py-1.5 text-xs font-medium text-zinc-100 hover:bg-orange-600"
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
        </section>
      )}

      {/* TAB 2: DEEP DIVE PANEL */}
      {activeTab === "deep-dive" && (
        <section className="space-y-4">
          {!selectedJob ? (
            <div className="rounded-lg border border-zinc-800 bg-zinc-900/40 p-8 text-center text-sm text-zinc-400">
              Chọn một job trong tab <strong>Topic Backlog</strong> để xem Deep Dive (transcript, bình luận và xuất{" "}
              <code>topic_brief.json</code>).
            </div>
          ) : (
            <div className="space-y-4">
              <div className="flex flex-col justify-between gap-3 rounded-lg border border-zinc-800 bg-zinc-900/60 p-4 sm:flex-row sm:items-center">
                <div>
                  <div className="text-xs text-zinc-400">
                    Job #{selectedJob.id} · {selectedJob.status} · {selectedJob.channel_name}
                  </div>
                  <h2 className="text-lg font-semibold text-zinc-100">{selectedJob.title}</h2>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={handleCopyBrief}
                    className="rounded-md bg-orange-600 px-3 py-2 text-xs font-semibold text-white hover:bg-orange-500"
                  >
                    Copy topic_brief.json
                  </button>
                  <button
                    onClick={handleDownloadBrief}
                    className="rounded-md border border-zinc-700 bg-zinc-900 px-3 py-2 text-xs font-semibold text-zinc-200 hover:bg-zinc-800"
                  >
                    Tải topic_brief.json
                  </button>
                </div>
              </div>

              <div className="grid gap-4 lg:grid-cols-2">
                <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-4">
                  <h3 className="mb-2 text-sm font-semibold text-zinc-200">Transcript sạch</h3>
                  <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap text-xs leading-relaxed text-zinc-300">
                    {selectedJob.transcript_text || "(Chưa có transcript — chạy home-ip-worker để kéo)"}
                  </pre>
                </div>
                <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-4">
                  <h3 className="mb-2 text-sm font-semibold text-zinc-200">
                    Bình luận nổi bật ({selectedJob.comments?.length || 0})
                  </h3>
                  <div className="max-h-96 space-y-2 overflow-y-auto text-xs">
                    {(selectedJob.comments || []).length === 0 ? (
                      <p className="text-zinc-500">(Chưa có bình luận)</p>
                    ) : (
                      (selectedJob.comments || []).map((c, idx) =>
                        typeof c === "string" ? (
                          <div key={idx} className="rounded bg-zinc-900 p-2 text-zinc-300">
                            {c}
                          </div>
                        ) : (
                          <div key={idx} className="rounded bg-zinc-900 p-2.5">
                            <div className="mb-1 flex justify-between text-zinc-400">
                              <span className="font-medium text-zinc-200">{c.author}</span>
                              <span>{c.likes} likes</span>
                            </div>
                            <p className="text-zinc-300">{c.text}</p>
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
          <div className="flex justify-end">
            <button
              onClick={loadJobs}
              className="rounded border border-zinc-700 px-3 py-1 text-xs font-medium text-zinc-200 hover:bg-zinc-800"
            >
              Làm mới hàng đợi
            </button>
          </div>
          <div className="overflow-x-auto rounded-lg border border-zinc-800">
            <table className="w-full text-left text-sm">
              <thead className="bg-zinc-900 text-xs uppercase text-zinc-400">
                <tr>
                  <th className="px-3 py-3">ID</th>
                  <th className="px-4 py-3">Chủ đề / Video</th>
                  <th className="px-3 py-3">Kênh đích (target_channel_id)</th>
                  <th className="px-3 py-3">Trạng thái</th>
                  <th className="px-4 py-3 text-right">Deep Dive</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-zinc-800 bg-zinc-950/60">
                {jobs.map((job) => (
                  <tr key={job.id} className="hover:bg-zinc-900/50">
                    <td className="px-3 py-3 font-mono text-xs text-zinc-400">#{job.id}</td>
                    <td className="px-4 py-3">
                      <div className="font-medium text-zinc-100">{job.title || job.video_id}</div>
                      <div className="text-xs text-zinc-400">
                        {job.channel_name} · {job.language.toUpperCase()}
                        {job.error_message ? (
                          <span className="ml-2 text-red-400">Lỗi: {job.error_message}</span>
                        ) : null}
                      </div>
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex items-center gap-1">
                        <input
                          type="text"
                          placeholder="vd: ch_vi_01"
                          value={channelEdits[job.id] ?? ""}
                          onChange={(e) =>
                            setChannelEdits((prev) => ({ ...prev, [job.id]: e.target.value }))
                          }
                          className="w-32 rounded border border-zinc-700 bg-zinc-950 px-2 py-1 text-xs text-zinc-100"
                        />
                        <button
                          onClick={() =>
                            handleUpdateJob(job.id, { target_channel_id: channelEdits[job.id] || "" })
                          }
                          className="rounded bg-zinc-800 px-2 py-1 text-xs text-zinc-200 hover:bg-zinc-700"
                        >
                          Lưu
                        </button>
                      </div>
                    </td>
                    <td className="px-3 py-3">
                      <select
                        value={job.status}
                        onChange={(e) => handleUpdateJob(job.id, { status: e.target.value })}
                        className="rounded border border-zinc-700 bg-zinc-950 px-2 py-1 text-xs text-zinc-100"
                      >
                        {JOB_STATUSES.map((st) => (
                          <option key={st} value={st}>
                            {st}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        onClick={() => openDeepDive(job.id)}
                        className="rounded-md bg-zinc-800 px-3 py-1.5 text-xs font-medium text-zinc-100 hover:bg-orange-600"
                      >
                        Mở Deep Dive
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      {/* TAB 4: SEED & CRON MANAGER */}
      {activeTab === "seeds" && (
        <section className="space-y-6">
          <div className="flex flex-col gap-3 rounded-lg border border-zinc-800 bg-zinc-900/60 p-4 sm:flex-row sm:items-center sm:justify-between">
            <form onSubmit={handleCreateSeed} className="flex flex-wrap items-center gap-2">
              <select
                value={seedKind}
                onChange={(e) => setSeedKind(e.target.value as "keyword" | "channel")}
                className="rounded border border-zinc-700 bg-zinc-950 px-2 py-1.5 text-sm text-zinc-100"
              >
                <option value="keyword">Từ khóa hạt giống</option>
                <option value="channel">Channel ID đối thủ</option>
              </select>
              <input
                type="text"
                required
                placeholder={seedKind === "keyword" ? "vd: dark psychology" : "vd: UC_xxx..."}
                value={seedValue}
                onChange={(e) => setSeedValue(e.target.value)}
                className="w-60 rounded border border-zinc-700 bg-zinc-950 px-3 py-1.5 text-sm text-zinc-100"
              />
              <select
                value={seedLang}
                onChange={(e) => setSeedLang(e.target.value)}
                className="rounded border border-zinc-700 bg-zinc-950 px-2 py-1.5 text-sm text-zinc-100"
              >
                <option value="en">EN</option>
                <option value="vi">VI</option>
                <option value="fr">FR</option>
                <option value="es">ES</option>
                <option value="ja">JA</option>
              </select>
              <button
                type="submit"
                className="rounded-md bg-orange-600 px-3 py-1.5 text-sm font-semibold text-white hover:bg-orange-500"
              >
                Thêm Seed
              </button>
            </form>

            <button
              onClick={handleTriggerHarvester}
              disabled={runningHarvest}
              className="rounded-md border border-orange-500 bg-orange-950/50 px-4 py-2 text-sm font-semibold text-orange-200 hover:bg-orange-900/60 disabled:opacity-50"
            >
              {runningHarvest ? "Đang quét..." : "Chạy quét thử (Harvester)"}
            </button>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-4">
              <h3 className="mb-3 text-sm font-semibold text-zinc-200">Danh sách Seeds ({seeds.length})</h3>
              <div className="space-y-2 text-sm">
                {seeds.map((s) => (
                  <div
                    key={s.id}
                    className="flex items-center justify-between rounded border border-zinc-800 bg-zinc-900/60 px-3 py-2"
                  >
                    <div>
                      <span className="mr-2 rounded bg-zinc-800 px-1.5 py-0.5 text-xs uppercase text-orange-300">
                        {s.kind}
                      </span>
                      <span className="font-medium text-zinc-100">{s.value}</span>
                      <span className="ml-2 text-xs uppercase text-zinc-400">({s.language})</span>
                      {s.last_status && (
                        <div className="text-xs text-zinc-500">Trạng thái: {s.last_status}</div>
                      )}
                    </div>
                    <button
                      onClick={() => handleDeleteSeed(s.id)}
                      className="text-xs text-red-400 hover:text-red-300"
                    >
                      Xóa
                    </button>
                  </div>
                ))}
              </div>
            </div>

            <div className="rounded-lg border border-zinc-800 bg-zinc-950 p-4">
              <h3 className="mb-3 text-sm font-semibold text-zinc-200">Lịch sử quét gần nhất</h3>
              <div className="space-y-2 text-xs">
                {runs.length === 0 ? (
                  <p className="text-zinc-500">Chưa có lịch sử quét.</p>
                ) : (
                  runs.map((r) => (
                    <div key={r.id} className="rounded border border-zinc-800 bg-zinc-900/60 p-2.5">
                      <div className="flex justify-between font-medium text-zinc-200">
                        <span>
                          Run #{r.id} · {r.status}
                        </span>
                        <span className="text-zinc-400">{r.started_at.slice(0, 19).replace("T", " ")}</span>
                      </div>
                      <p className="mt-1 text-zinc-400">{r.message}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </section>
      )}
    </div>
  );
}
