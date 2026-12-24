# auto-video-system (`v1.0.1`)

Hệ thống sản xuất video tự động đa kênh (**16:9** và **9:16**, **Tiếng Anh** và **Tiếng Việt**), vận hành hoàn toàn với chi phí **0 đồng** bằng mã nguồn mở. Đã hoàn tất trọn vẹn cả **4 Giai đoạn** + bản vá thực chiến **`v1.0.1`**.

## Kiến trúc hệ thống v1.0.1

- `.antigravityrules`: Quy tắc quản trị trung tâm (Auto-Router 4 vai trò, 5 luật chống xả rác, Official Skill Fidelity, State Handoff).
- `scripts/`: Bộ tiện ích cốt lõi (`bootstrap_check.py`, `janitor.py`, `switch_account.py`).
- `01-skills-and-governance/`: 4 hồ sơ Agent, 5 Schema Pydantic v2 + `.schema.json`, khung mẫu kênh (`brand-dna.json`, `voice-config.json`, `seo-template.json`, `voice.md`), kiểm kê `youtube-agent-skill` và `STATE.md`.
- `02-research-vps/`: SQLite WAL (`_runtime/research.db`), Outlier Engine kế thừa `swipe.py`, YouTube Data API v3 Harvester xoay vòng nhiều key, FastAPI Backend, Next.js Light-mode Dashboard và bộ Docker/Nginx sẵn đẩy VPS.
- `03-local-bridge/`: `home-ip-worker` (chỉ kéo transcript + tối đa 150 bình luận gốc bằng `yt-dlp`) và `pipeline-orchestrator` (State Machine 0 token điều phối xuyên suốt 5 trạm).
- `04-video-factory/`: Trạm 1 (`01-script-and-loop` gọi `hookscore.py` & `title.py`), Trạm 2 (`02-audio-and-sync` `VieNeu-TTS`/`Kokoro` + Whisper + FFmpeg 2-pass linear `-14 LUFS` + `deadair.py`), Trạm 3 (`03-asset-factory`), Trạm 4 (`04-remotion-compositor` phục vụ asset qua Local HTTP + `TEMPLATE_REGISTRY` + 4 khung hình Visual QA), Trạm 5 (`05-finishing-packaging` trộn BGM ducking + SFX, NVENC/x264, `-map_metadata -1`, `chapters.py`, `audit_log.json`).
- `05-channel-ops-and-feedback/`: `init_channel.py` (kênh mới & `--existing`) và `run_retention_audit.py` (gọi `retention.py` đối chiếu `audit_log.json`).

---

## 4 Nhóm lệnh chạy nhanh

### 1. Kiểm tra môi trường & Clean Gate
```powershell
.\.venv\Scripts\python.exe scripts/bootstrap_check.py
.\.venv\Scripts\python.exe scripts/janitor.py --check
.\.venv\Scripts\python.exe 04-video-factory/02-audio-and-sync/check_audio_engines.py
```

### 2. Bật Research Dashboard Local-first & Home-IP Worker
```powershell
# Terminal 1: Nạp demo (tùy chọn) & bật Backend API (http://127.0.0.1:8000)
.\.venv\Scripts\python.exe 02-research-vps/api-harvester/seed_demo_data.py
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir 02-research-vps/backend-api --host 127.0.0.1 --port 8000 --reload

# Terminal 2: Bật Web Dashboard (http://localhost:3000)
cd 02-research-vps/web-dashboard; npm run dev

# Terminal 3: Chạy Home-IP Worker kéo transcript + bình luận
.\.venv\Scripts\python.exe 03-local-bridge/home-ip-worker/worker.py --once
```

### 3. Chạy Pipeline Orchestrator xuyên suốt 5 trạm (`01_script_gate` -> `05_finishing`)
```powershell
# Khởi tạo thư mục tập từ topic_brief.json hoặc job_id
.\.venv\Scripts\python.exe 03-local-bridge/pipeline-orchestrator/orchestrator.py init-episode --channel ch_template_001 --episode ep_001 --brief 1

# Chạy production bằng Remotion (hoặc thêm --tts-mode mock --whisper-engine mock --asset-mode mock --render-mode ffmpeg-fallback để test nhanh)
.\.venv\Scripts\python.exe 03-local-bridge/pipeline-orchestrator/orchestrator.py run --episode-dir _runtime/episodes/ch_template_001/ep_001 --render-mode remotion
```

### 4. Khởi tạo/Cắm kênh & Khám bệnh Audience Retention
```powershell
# Cắm kênh có sẵn (bỏ --existing nếu là kênh mới)
.\.venv\Scripts\python.exe 05-channel-ops-and-feedback/launch-kits/init_channel.py --channel-id ch_vi_main --language vi --aspect-ratio 9:16 --existing

# Đọc CSV Retention từ YouTube Studio & xuất báo cáo truy vết
.\.venv\Scripts\python.exe 05-channel-ops-and-feedback/retention-feedback/run_retention_audit.py --csv <retention.csv> --audit-log <audit_log.json> --episode-id ch_vi_main_ep01
```
