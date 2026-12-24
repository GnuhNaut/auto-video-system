# SYSTEM PROMPT — HOTFIX `v1.0.1`: VÁ 4 LỖI THỰC CHIẾN REMOTION/SFX & TEST RENDER THẬT

\[KÍCH HOẠT VAI TRÒ: System Builder\]

Bạn là kỹ sư hệ thống (System Builder) thực hiện bản vá **Hotfix `v1.0.1`** cho dự án `auto-video-system` ngay sau commit `f855a00`. Trước khi sửa code, hãy đọc `.antigravityrules`, `01-skills-and-governance/agents/01-builder.md` và `01-skills-and-governance/state-handoff/STATE.md`.

## 1. PHẠM VI KHÓA CỨNG (BẮT BUỘC TUÂN THỦ)

1. **Chỉ sửa đúng 4 lỗi thực chiến dưới đây, cập nhật `README.md` gốc và chạy xác minh render Remotion thật.** Không thay đổi kiến trúc tổng thể hay thêm tính năng ngoài phạm vi.
2. **Kỷ luật vệ sinh thư mục:** Mọi dữ liệu test render thật chỉ chạy trong `_sandbox/remotion_smoke/` và xóa sạch hoàn toàn trước khi chạy `python scripts/janitor.py --check`.

---

## 2. NHIỆM VỤ CHI TIẾT (THỰC HIỆN TUẦN TỰ TỪ 1 ĐẾN 5)

### Nhiệm vụ 1: Thay `file:///` bằng Local HTTP Asset Server trong `render_runner.py`

File: `04-video-factory/04-remotion-compositor/render_runner.py`

1. Khi chạy `--render-mode remotion`, Chromium chạy trên `http://localhost` sẽ chặn tài nguyên `file:///`. Hãy tạo một HTTP server cục bộ siêu nhẹ bằng thư viện chuẩn Python (`http.server.ThreadingHTTPServer` gắn vào `127.0.0.1:0` để hệ điều hành tự cấp cổng trống, chạy trên daemon thread).
2. Server này phục vụ 2 nhánh đường dẫn chỉ đọc:
   * `/assets/<filename>` -> trỏ tới `episode_dir/assets/`
   * `/fonts/<filename>` -> trỏ tới `_runtime/media-library/fonts/`
3. Trong `_write_remotion_props`: khi truyền `media_src` cho các cảnh `image` / `footage`, dùng URL `http://127.0.0.1:<port>/assets/<filename>` (và truyền kèm danh sách `fontUrls` nếu có file `.ttf`/`.otf`/`.woff2` trong `_runtime/media-library/fonts/`).
4. Bắt buộc đóng server sạch sẽ trong khối `try ... finally` ngay sau khi `remotion still` và `remotion render` hoàn tất.

---

### Nhiệm vụ 2: Trộn `sfx_events`, lọc `chapters.py` chuẩn & chống trùng `.srt` trong `packager.py`

File: `04-video-factory/05-finishing-packaging/packager.py`

1. **Trộn SFX từ `timeline.sfx_events`:**
   * Trong `mux_final_video` / `_run_ffmpeg_mux`, nhận thêm danh sách `sfx_events` và `fps` từ `timeline.json`.
   * Với mỗi sự kiện có `sfx_tag` trỏ tới file âm thanh tồn tại trên đĩa: tính `delay_ms = int(round((start_frame / fps) * 1000))`, đưa vào FFmpeg với bộ lọc `adelay={delay_ms}|{delay_ms},volume={volume_db}dB` rồi trộn (`amix`) cùng Voice (và BGM đã ducking nếu có).
2. **Sửa lỗi lọc Chapters:**
   * Trong `_run_official_chapters`: CHỈ trả về danh sách `chapters` khi `data.get("valid")` là `True`; nếu `valid` là `False` thì trả về `[]` để không nhúng chapter sai luật YouTube vào mô tả.
3. **Chống dư 2 file `.srt` trong `output/`:**
   * Khi đổi tên file `.srt` từ Trạm 2 (`<episode_id>.srt`) sang `<slug>.srt`, dùng `shutil.move` (hoặc xóa bản `<episode_id>.srt` cũ nếu tên khác `<slug>.srt`) để thư mục `output/` chỉ chứa đúng 1 bộ thành phẩm sạch `<slug>.mp4`, `<slug>.png`, `<slug>.srt`, `metadata.json`, `audit_log.json`.

---

### Nhiệm vụ 3: Thêm `TEMPLATE_REGISTRY` & nạp Font tiếng Việt sạch trong Remotion

Files: `04-video-factory/04-remotion-compositor/remotion-app/src/Root.tsx`, `src/types.ts`, `src/templates/_template/MainVideo.tsx`

1. **Đa kênh linh hoạt (`TEMPLATE_REGISTRY`):**
   * Trong `Root.tsx`, tạo `TEMPLATE_REGISTRY: Record<string, React.FC<AutoVideoProps>>` (mặc định có `_template: MainVideo`) và một component wrapper `ChannelRouter` tự chọn đúng template theo `props.brandDna.channel_id`, tự động fallback về `MainVideo` nếu kênh chưa có template riêng.
2. **Nạp Font cục bộ an toàn cho tiếng Việt:**
   * Bổ sung trường tùy chọn `fontUrls?: { family: string; url: string }[]` trong `AutoVideoProps`.
   * Trong `MainVideo.tsx`, nếu có `fontUrls` thì tự động chèn thẻ `<style>` với `@font-face` tương ứng, đồng thời giữ chuỗi fallback font sạch hỗ trợ đầy đủ dấu tiếng Việt (`"Be Vietnam Pro", "Inter", "Segoe UI", system-ui, sans-serif`).

---

### Nhiệm vụ 4: Cập nhật `README.md` gốc

File: `README.md`

* Cập nhật ngắn gọn lại `README.md` gốc phản ánh đúng trạng thái **v1.0.1 (đã hoàn tất trọn vẹn 4 Giai đoạn)** kèm 4 nhóm lệnh chạy nhanh: `bootstrap_check.py`, bật Research Dashboard + `home-ip-worker`, chạy `orchestrator.py` xuyên 5 trạm, và `init_channel.py` + `run_retention_audit.py`.

---

### Nhiệm vụ 5: Kiểm thử, Smoke Test Render Remotion Thật & Chốt Commit `v1.0.1`

1. Chạy `npx tsc --noEmit` trong `04-video-factory/04-remotion-compositor/remotion-app/` đảm bảo 0 lỗi TypeScript.
2. Bổ sung unit test cho:
   * Local HTTP asset server trong `render_runner.py` (không còn `file:///` trong `remotion_props.json` khi render Remotion).
   * Trộn `sfx_events` thật bằng FFmpeg, lọc `chapters` khi `valid=False`, và xác nhận không còn trùng `.srt` trong `output/`.
3. Chạy toàn bộ `pytest` trên cả 6 cụm module đảm bảo 100% pass.
4. **Smoke Test Render Remotion thật (1 tập ngắn \~3 giây trong `_sandbox/remotion_smoke/`):**
   * Tạo 1 tập thử ngắn có cả cảnh `motion_card` tiếng Việt có dấu và 1 cảnh `comfyui:` (dùng `--asset-mode mock` sinh PNG thật) để kiểm chứng Remotion Chromium tải được ảnh qua `http://127.0.0.1:<port>/assets/...` không bị lỗi chặn `file:///`.
   * Chạy `orchestrator.py run --episode-dir _sandbox/remotion_smoke/... --tts-mode mock --whisper-engine mock --asset-mode mock --render-mode remotion`.
   * Xác minh sinh đủ 4 ảnh trong `qa_frames/` và `output/<slug>.mp4` có dung lượng > 0 byte.
   * Sau khi xác minh xong, chạy `python scripts/janitor.py --clean-sandbox` để xóa sạch `_sandbox/remotion_smoke/`.
5. Chạy `python scripts/janitor.py --check` đảm bảo **CLEAN GATE PASSED** (exit code `0`).
6. Cập nhật `01-skills-and-governance/state-handoff/STATE.md` ghi nhận bản vá `v1.0.1` và tạo commit sạch: `fix(v1.0.1): serve remotion assets over local http, mix sfx, add template registry, and verify real remotion render`.
7. Báo cáo ngắn gọn 3 mục:
   * Xác nhận đã vá xong 4 điểm và cập nhật `README.md`.
   * Kết quả `npx tsc --noEmit`, `pytest` và kết quả Smoke Test render Remotion thật (thời gian render, dung lượng file `.mp4`, xác nhận không lỗi load ảnh).
   * Kết quả Clean Gate (`janitor.py --check`).