# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-24 (Hoàn thành Giai đoạn 3)

## 1. Đã xong
- **Giai đoạn 1 (`810fa95`):** Khung thư mục v1.0, `.antigravityrules`, 4 hồ sơ Agent, mẫu kênh, 3 script tiện ích và kiểm kê nguyên bản `youtube-agent-skill`.
- **Giai đoạn 2 (`a4a2842`, `25c9946`):** Bộ 5 Schema Pydantic v2, hệ thống Research Local-first (`02-research-vps/` kèm Web Dashboard giao diện sáng), cấu hình Docker/Nginx và `home-ip-worker`.
- **Giai đoạn 3 — Phần A (Hardening Phase 2):**
  - `02-research-vps/api-harvester/harvester.py`: Đổi `search.list` cho seed `keyword` sang `type="video"`, lọc `publishedAfter` 60 ngày gần nhất (`maxResults=10`), rút `channelId` duy nhất rồi gọi `sync_channel_videos`.
  - `02-research-vps/backend-api/main.py`: Lọc `max_channel_age_days` trước `LIMIT`; chặn tạo trùng job active tại `POST /api/jobs/from-video` (trả về job hiện có + `duplicate: true`); tự reset job treo `SCRAPING` > 10 phút về `NEED_SCRAPE` tại `GET /api/worker/next-scrape`.
  - `03-local-bridge/home-ip-worker/worker.py`: Thêm `html.unescape()` trong `parse_subtitle_to_clean_text`, khử trùng `sub_langs`, thêm `--sleep-subtitles 1`, đổi `--extractor-args` sang `youtube:max_comments=150,150,0,0`.
  - `02-research-vps/outlier-engine/engine.py`: Sửa `compute_views_per_24h` so snapshot mới nhất với snapshot cũ hơn gần mốc 24h trước nhất (tối thiểu cách nhau 15 phút).
  - Cập nhật `01-skills-and-governance/agents/02-strategist.md` (bắt buộc đọc `channels/<channel_id>/voice.md`) và dọn `"system-prompt-giai-đoạn-1.md"` khỏi `ALLOWED_ROOT_FILES` trong `scripts/janitor.py`.
- **Giai đoạn 3 — Phần B (Cai thầu Code, Cổng Kịch bản & Lõi Âm thanh):**
  - Nâng cấp `ScriptDocument` (`title`, `thumbnail_text`, `spoken_keyword_in_first_10s`) và `ScriptScene` (`on_screen_text`) + xuất lại 5 `.schema.json` tĩnh.
  - `03-local-bridge/pipeline-orchestrator/orchestrator.py`: State Machine 0 token quản lý `_runtime/episodes/<channel_id>/<episode_id>/`, checkpoint `state.json` qua 5 trạm (`01_script_gate` -> `02_audio_sync` thực thi thật; `03_assets`..`05_finishing` đặt stub `NOT_IMPLEMENTED_YET`), CLI `init-episode`, `run`, `status`.
  - `04-video-factory/01-script-and-loop/script_gate.py`: Gọi trực tiếp `hookscore.py --json` và `title.py --json` từ `youtube-agent-skill`, kiểm tra Seamless Loop 2 chiều cho 9:16 và xuất `script_gate_report.json`.
  - `04-video-factory/02-audio-and-sync/`: `engine_discovery.py`, `check_audio_engines.py [--update]`, `tts_adapter.py` (`VieNeu-TTS` cho `vi` / `Kokoro` cho `en`, hỗ trợ `api`/`cli`/`python`/`mock`), `aligner.py` (`whisperx`/`faster-whisper`/`mock` + gọi `deadair.py --json` + xuất `.srt`), `audio_processor.py` (FFmpeg `silenceremove` cho 9:16 + `loudnorm -14 LUFS` / `-1.0 dBTP` / `48000 Hz` + đo `AudioMetrics`).
- **Kiểm thử & Clean Gate:**
  - `pytest` toàn dự án: **34/34 passed** (`3.24s`), bao gồm chạy thật FFmpeg `loudnorm` + `silenceremove` và các tool gốc `hookscore.py`, `title.py`, `deadair.py`.
  - `check_audio_engines.py`: `VieNeu-TTS`, `Kokoro`, `Whisper` hiện chưa cài trong `.venv` / chưa trỏ biến trong `.env` (chế độ `mock` hoạt động đầy đủ cho test).
  - `python scripts/janitor.py --check`: **CLEAN GATE PASSED** (exit code `0`).

## 2. Đang dừng ở đâu
- **Giai đoạn 3 đã hoàn thành 100%**. Chưa triển khai nghiệp vụ cho Giai đoạn 4 (`04-video-factory/03-asset-factory/`, `04-remotion-compositor/`, `05-finishing-packaging/` và `05-channel-ops-and-feedback/`).

## 3. Bước kế tiếp
### Chạy thử 1 tập mẫu qua Trạm 1 (`01_script_gate`) và Trạm 2 (`02_audio_sync`)
1. **Khởi tạo thư mục tập từ `topic_brief.json` (hoặc `job_id` từ Backend API):**
   ```powershell
   .\.venv\Scripts\python.exe 03-local-bridge/pipeline-orchestrator/orchestrator.py init-episode --channel ch_template_001 --episode ep_test_001 --brief 1
   ```
2. **Đặt file `script.json` hợp lệ vào `_runtime/episodes/ch_template_001/ep_test_001/script.json` rồi chạy Trạm 1 -> Trạm 2:**
   ```powershell
   .\.venv\Scripts\python.exe 03-local-bridge/pipeline-orchestrator/orchestrator.py run --episode-dir _runtime/episodes/ch_template_001/ep_test_001 --tts-mode mock --whisper-engine mock
   ```
- Khi có sẵn `VieNeu-TTS` / `Kokoro` / `Whisper` trên máy, khai báo URL/CMD trong `.env` (dựa theo `.env.example`) hoặc chạy `check_audio_engines.py --update`.
- Chuyển sang **Giai đoạn 4** (Asset Factory, Remotion Compositor, Finishing Packaging & Channel Ops).
