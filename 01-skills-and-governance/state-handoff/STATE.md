# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-24 (Hoàn thành Giai đoạn 2)

## 1. Đã xong
- **Giai đoạn 1 (commit `810fa95`):** Khởi tạo Git, cấu trúc thư mục v1.0, `.antigravityrules`, 4 hồ sơ vai trò Agent, mẫu kênh, 3 script cốt lõi (`bootstrap_check.py`, `janitor.py`, `switch_account.py`) và kiểm kê nguyên bản `youtube-agent-skill`.
- **Giai đoạn 2 — Bộ 5 Schema chuẩn & `voice.md`:**
  - Chép nguyên bản `templates/voice.md` từ `youtube-agent-skill` sang `01-skills-and-governance/channels/_template/voice.md`.
  - Xây dựng gói Pydantic v2 tại `01-skills-and-governance/schemas/models.py` (`TopicBrief`, `ScriptDocument`, `AlignmentDocument`, `TimelineDocument`, `AuditLogDocument`) kèm script `export_schemas.py` đã xuất 5 file `.schema.json` tĩnh và unit test (`6/6` pass).
- **Giai đoạn 2 — Hệ thống Research Local-first (`02-research-vps/`):**
  - `database/db.py`: SQLite chế độ `WAL`, mặc định lưu tại `_runtime/research.db` (qua `RESEARCH_DB_PATH`), gồm các bảng `seeds`, `channels`, `videos`, `view_snapshots`, `jobs`, `harvester_runs`.
  - `outlier-engine/engine.py`: Kế thừa chính xác công thức bội số trung vị của chính kênh đó từ `swipe.py` (tối thiểu 4 video/kênh), bổ sung `view_to_sub_ratio`, `views_per_24h` từ `view_snapshots` và phân loại công thức tiêu đề từ `hooks.json`.
  - `api-harvester/harvester.py` & `seed_demo_data.py`: Quét YouTube Data API v3 ưu tiên `playlistItems.list` + `videos.list`, xoay vòng nhiều key từ `YOUTUBE_API_KEYS` khi gặp `403 quotaExceeded`, và script nạp dữ liệu demo sạch.
  - `backend-api/main.py`: FastAPI bảo vệ bằng `X-API-Key` (`VPS_API_SECRET`), CORS cho `localhost:3000`, đầy đủ endpoint cho Dashboard và Local Worker.
  - `web-dashboard/`: Next.js (App Router) + Tailwind CSS gồm 4 màn hình (`Outlier Feed`, `Deep Dive Panel`, `Topic Backlog`, `Seed & Cron Manager`), build thành công (`npm run build`).
  - `deploy/`: Sẵn sàng `docker-compose.yml`, `Dockerfile.backend`, `Dockerfile.frontend`, `nginx.conf.example`.
- **Giai đoạn 2 — Home-IP Worker (`03-local-bridge/home-ip-worker/`):**
  - `worker.py`: Hỗ trợ `--once` và `--loop --interval 30`, nghỉ jitter 2–5s, chạy `yt-dlp` chỉ lấy phụ đề/transcript + tối đa 150 bình luận (không tải video, tự xóa file tạm trong `_runtime/tmp/`), gửi kết quả về Backend API.
- **Kiểm thử & Clean Gate:**
  - `requirements.txt` đã cài trong `.venv`.
  - `pytest` pass **27/27 tests** trên toàn bộ 4 module (`scripts/tests`, `schemas/tests`, `02-research-vps/tests`, `03-local-bridge/tests`).
  - `npm run build` tại `02-research-vps/web-dashboard/` thành công (0 lỗi).
  - `python scripts/janitor.py --check` đạt **CLEAN GATE PASSED** (exit code `0`).

## 2. Đang dừng ở đâu
- **Giai đoạn 2 đã hoàn thành 100%**. Chưa viết code nghiệp vụ cho `03-local-bridge/pipeline-orchestrator/`, `04-video-factory/` và `05-channel-ops-and-feedback/`.

## 3. Bước kế tiếp
### Chạy thử Giai đoạn 2 trên `localhost` (3 lệnh chính)
1. **(Tùy chọn) Nạp dữ liệu demo & Bật Backend API (`http://127.0.0.1:8000`):**
   ```powershell
   .\.venv\Scripts\python.exe 02-research-vps/api-harvester/seed_demo_data.py
   .\.venv\Scripts\python.exe -m uvicorn main:app --app-dir 02-research-vps/backend-api --host 127.0.0.1 --port 8000 --reload
   ```
2. **Bật Web Dashboard (`http://localhost:3000`):**
   ```powershell
   cd 02-research-vps/web-dashboard; npm run dev
   ```
3. **Chạy thử `home-ip-worker` kéo 1 job `NEED_SCRAPE`:**
   ```powershell
   .\.venv\Scripts\python.exe 03-local-bridge/home-ip-worker/worker.py --once
   ```
- Sau khi xác nhận luồng Research hoạt động tốt trên máy local, tiến hành **Giai đoạn 3** (`pipeline-orchestrator` & `04-video-factory/`).
