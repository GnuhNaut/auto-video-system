# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-24 (**Hoàn tất bản vá Hotfix `v1.0.1` — Đã xác minh render Remotion thật**)

## 1. Đã xong
- **Giai đoạn 1 (`810fa95`):** Cấu trúc thư mục v1.0, `.antigravityrules`, 4 hồ sơ Agent, khung mẫu kênh, 3 script cốt lõi và kiểm kê nguyên bản `youtube-agent-skill`.
- **Giai đoạn 2 (`a4a2842`, `25c9946`):** 5 Schema Pydantic v2, hệ thống Research Local-first (`02-research-vps/` + Dashboard giao diện sáng), cấu hình Docker/Nginx và `home-ip-worker`.
- **Giai đoạn 3 (`8693771`):** Vá lỗi Phase 2, `pipeline-orchestrator`, `01-script-and-loop` và `02-audio-and-sync`.
- **Giai đoạn 4 (`f855a00`):** Vá lỗi Phase 3, khóa luật 3 skill Art Director, hoàn thiện Trạm 3–5, nối kín 5 trạm trong `orchestrator.py` và xây dựng `05-channel-ops-and-feedback/`.
- **Hotfix `v1.0.1`:**
  - `render_runner.py`: Thay `file:///` bằng `LocalAssetServer` (`ThreadingHTTPServer` trên `127.0.0.1:0`, daemon thread, đóng trong `finally`) phục vụ chỉ đọc `/assets/<filename>` và `/fonts/<filename>`.
  - `packager.py`: Bổ sung trộn `timeline.sfx_events` qua FFmpeg (`adelay` + `volume` + `amix`), sửa `_run_official_chapters` chỉ trả về chapters khi `valid == True`, dùng `shutil.move` đổi tên `<episode_id>.srt` -> `<slug>.srt` để không dư file `.srt` trong `output/`.
  - `remotion-app/`: Thêm `TEMPLATE_REGISTRY` + `ChannelRouter` trong `Root.tsx`, thêm `fontUrls` + `@font-face` + fallback tiếng Việt chuẩn (`"Be Vietnam Pro", "Inter", "Segoe UI", system-ui, sans-serif`) trong `MainVideo.tsx`.
  - Cập nhật `README.md` gốc phản ánh đúng trạng thái `v1.0.1` với 4 nhóm lệnh chạy nhanh.
- **Kiểm thử & Xác minh thực tế `v1.0.1`:**
  - `npx tsc --noEmit` (`remotion-app/`): 0 lỗi.
  - `pytest` toàn dự án: **43/43 passed** (`13.08s`).
  - **Smoke Test Render Remotion thật** (cảnh `motion_card` tiếng Việt có dấu + cảnh ảnh PNG `comfyui:` tải qua `http://127.0.0.1:<port>/assets/s02.png`): pass cả 5 trạm trong `58.2s`, xuất đủ 4 ảnh `qa_frames/` và `bi-mat-3-giay-giu-chan-nguoi-xem.mp4` (`225,284` bytes), sau đó đã dọn sạch `_sandbox/`.
  - `python scripts/janitor.py --check`: **CLEAN GATE PASSED** (exit code `0`).

## 2. Đang dừng ở đâu
- **Hệ thống `auto-video-system` `v1.0.1` hoàn chỉnh 100%**, đã qua kiểm thử tự động + xác minh render Remotion Chromium thực tế, sẵn sàng chạy production đa kênh.

## 3. Bước kế tiếp — 3 lệnh thực chiến
1. **Cắm 1 kênh có sẵn vào hệ thống:**
   ```powershell
   .\.venv\Scripts\python.exe 05-channel-ops-and-feedback/launch-kits/init_channel.py --channel-id ch_vi_main --language vi --aspect-ratio 9:16 --existing
   ```
2. **Khám bệnh Audience Retention từ file CSV YouTube Studio:**
   ```powershell
   .\.venv\Scripts\python.exe 05-channel-ops-and-feedback/retention-feedback/run_retention_audit.py --csv <path_to_retention.csv> --episode-id ch_vi_main_baseline
   ```
3. **Chạy trọn 5 trạm sản xuất 1 tập video bằng Remotion:**
   ```powershell
   .\.venv\Scripts\python.exe 03-local-bridge/pipeline-orchestrator/orchestrator.py run --episode-dir _runtime/episodes/ch_vi_main/ep_001 --render-mode remotion
   ```
