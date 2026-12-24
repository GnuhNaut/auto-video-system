# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-24 (**Hoàn tất 100% khung hệ thống v1.0 — Giai đoạn 1 đến 4**)

## 1. Đã xong
- **Giai đoạn 1 (`810fa95`):** Cấu trúc thư mục v1.0, `.antigravityrules`, 4 hồ sơ Agent, khung mẫu kênh, 3 script cốt lõi (`bootstrap_check.py`, `janitor.py`, `switch_account.py`) và kiểm kê nguyên bản `youtube-agent-skill`.
- **Giai đoạn 2 (`a4a2842`, `25c9946`):** 5 Schema Pydantic v2, hệ thống Research Local-first (`02-research-vps/` + Dashboard giao diện sáng), cấu hình Docker/Nginx và `home-ip-worker`.
- **Giai đoạn 3 (`8693771`):** Vá lỗi Phase 2, `pipeline-orchestrator`, `01-script-and-loop` và `02-audio-and-sync`.
- **Giai đoạn 4 — Phần A (Hardening Phase 3 & Khóa luật Art Director):**
  - `aligner.py`: Bỏ fallback âm thầm sang `_mock_align` (chỉ chạy mock khi truyền tường minh `engine="mock"`), bổ sung nhánh `engine="cli"` đọc `WHISPER_CMD` an toàn trên Windows.
  - `tts_adapter.py`: Ghi lời thoại ra file tạm UTF-8 (`{text_file}`) và bóc ngoặc an toàn khi tách lệnh trên Windows.
  - `models.py` & `script_gate.py`: Thêm `hook_en_gloss` (xuất lại `script.schema.json`), chấm ưu tiên `hook_en_gloss` cho tiếng Việt (hoặc cảnh báo ngôn ngữ thay vì chặn nhầm) và kiểm tra cờ `spoken_keyword_in_first_10s`.
  - `audio_processor.py` & `engine_discovery.py`: Đọc cấu hình từ `voice-config.json`, nâng cấp FFmpeg `loudnorm` sang **2-pass tuyến tính (`linear=true`)**, và thêm TCP/HTTP probe (timeout 1.5s) phân biệt `READY` vs `UNREACHABLE`.
  - `03-art-director.md`: Khóa quy tắc phối hợp tuần tự 3 skill (`Taste Skill` -> `Hallmark` -> `unslop`, cấm nạp cùng lúc).
- **Giai đoạn 4 — Phần B (Trạm 3–5, Orchestrator 5 trạm & Channel Ops):**
  - **Trạm 3 (`04-video-factory/03-asset-factory/asset_factory.py`):** Định tuyến `motion_card` / `comfyui:<prompt>` (hỗ trợ `mock` PNG phẳng theo `brand-dna.json`) / `footage:<path>` (FFmpeg cắt 3–5s + `-an`), xuất `assets_manifest.json`.
  - **Trạm 4 (`04-video-factory/04-remotion-compositor/`):** `timeline_builder.py`, dự án Remotion TypeScript/React `remotion-app/` (`src/templates/_template/MainVideo.tsx` hỗ trợ 16:9 & 9:16, nền phẳng theo `brand-dna.json`, phụ đề vùng an toàn UI, `tsc --noEmit` 0 lỗi) và `render_runner.py` (chụp 4 khung hình QA vào `qa_frames/` + render `remotion` hoặc `ffmpeg-fallback`).
  - **Trạm 5 (`04-video-factory/05-finishing-packaging/packager.py`):** Hậu kỳ FFmpeg (ưu tiên GPU `h264_nvenc` có fallback `libx264`, auto-ducking BGM qua `sidechaincompress`, bắt buộc `-map_metadata -1`), đóng gói SEO thô `<slug>.mp4`, `<slug>.png`, `<slug>.srt`, gọi trực tiếp `chapters.py --json` cho 16:9, xuất `metadata.json` và `audit_log.json`.
  - **Nối kín `03-local-bridge/pipeline-orchestrator/orchestrator.py`:** Thực thi xuyên suốt 5 trạm (`01_script_gate` -> `02_audio_sync` -> `03_assets` -> `04_remotion` -> `05_finishing`) với validate Pydantic tại mọi ranh giới.
  - **Vòng lặp Retention & Khởi tạo kênh (`05-channel-ops-and-feedback/`):** `run_retention_audit.py` (gọi trực tiếp `retention.py --json`, đối chiếu `audit_log.json` xuất báo cáo vào `debug-reports/`) và `init_channel.py` (hỗ trợ kênh mới và kênh có sẵn `--existing`).
- **Kiểm thử & Clean Gate:**
  - `npx tsc --noEmit` (`remotion-app/`): 0 lỗi.
  - `pytest` toàn dự án: **41/41 passed** (`11.23s`), chạy thật FFmpeg 2-pass `loudnorm`, `silenceremove`, footage slice, mux NVENC/x264, `hookscore.py`, `title.py`, `deadair.py`, `chapters.py`, `retention.py`.
  - `python scripts/janitor.py --check`: **CLEAN GATE PASSED** (exit code `0`).

## 2. Đang dừng ở đâu
- **Toàn bộ khung hệ thống `auto-video-system` v1.0 (Giai đoạn 1–4) đã hoàn tất 100%** và sẵn sàng vận hành thực chiến đa kênh.

## 3. Bước kế tiếp — 3 lệnh thực chiến cắm kênh có sẵn & chạy thử
1. **Cắm 1 kênh có sẵn vào hệ thống (ví dụ Tiếng Việt 9:16):**
   ```powershell
   .\.venv\Scripts\python.exe 05-channel-ops-and-feedback/launch-kits/init_channel.py --channel-id ch_vi_main --language vi --aspect-ratio 9:16 --existing
   ```
2. **Khám bệnh Audience Retention từ file CSV YouTube Studio của kênh có sẵn:**
   ```powershell
   .\.venv\Scripts\python.exe 05-channel-ops-and-feedback/retention-feedback/run_retention_audit.py --csv <path_to_retention.csv> --episode-id ch_vi_main_baseline
   ```
3. **Chạy thử trọn 5 trạm sản xuất 1 tập video ra `<slug>.mp4` + `audit_log.json`:**
   ```powershell
   .\.venv\Scripts\python.exe 03-local-bridge/pipeline-orchestrator/orchestrator.py run --episode-dir _runtime/episodes/ch_vi_main/ep_001 --tts-mode mock --whisper-engine mock --asset-mode mock --render-mode ffmpeg-fallback
   ```
   *(Khi đã trỏ `VIENEU_TTS_URL` / `KOKORO_TTS_URL` / `WHISPER_ENGINE` / `COMFYUI_URL` trong `.env`, bỏ các cờ `mock`/`ffmpeg-fallback` để chạy production full bằng Remotion + GPU.)*
