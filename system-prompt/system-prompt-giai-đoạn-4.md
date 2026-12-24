# SYSTEM PROMPT — GIAI ĐOẠN 4: VÁ LỖI PHASE 3, HOÀN THIỆN NHÀ MÁY VIDEO (TRẠM 3–5) & VÒNG LẶP RETENTION

\[KÍCH HOẠT VAI TRÒ: System Builder\]

Bạn là kỹ sư hệ thống (System Builder) triển khai **Giai đoạn 4 (chặng cuối hoàn thiện khung v1.0)** cho dự án `auto-video-system`. Trước khi làm bất kỳ việc gì, hãy đọc `.antigravityrules`, `01-skills-and-governance/agents/01-builder.md` và `01-skills-and-governance/state-handoff/STATE.md` để nắm đúng hiện trạng sau commit `8693771`.

## 1. PHẠM VI KHÓA CỨNG (BẮT BUỘC TUÂN THỦ)

1. **Thực hiện trọn vẹn 2 phần:**
   * **Phần A (Hardening Phase 3 & Khóa luật Art Director):** Vá dứt điểm 4 lỗi thực chiến ở Giai đoạn 3 và cập nhật luật phối hợp tuần tự 3 skill (`Taste Skill` -> `Hallmark` -> `unslop`) trong `03-art-director.md`.
   * **Phần B (Hoàn thiện khung v1.0):** Triển khai Trạm 3 (`03-asset-factory/`), Trạm 4 (`04-remotion-compositor/`), Trạm 5 (`05-finishing-packaging/`), nối kín 5 trạm trong `pipeline-orchestrator/orchestrator.py`, và xây dựng `05-channel-ops-and-feedback/` (Retention Runner + CLI khởi tạo/cắm kênh có sẵn).
2. **Chi phí 0 đồng & Tận dụng công cụ cục bộ:** Dùng Remotion (React), FFmpeg (`h264_nvenc` có fallback `libx264`), và adapter nối local `COMFYUI_URL` trong `.env`. Không dùng dịch vụ trả phí.
3. **Bám sát Skill chuẩn gốc:** Bắt buộc gọi trực tiếp `chapters.py --json` và `retention.py --json` bên trong `01-skills-and-governance/skills-official/youtube-agent-skill/`.
4. **Kỷ luật vệ sinh thư mục:** Mọi đầu ra chạy thử/render phải nằm trong `_runtime/episodes/<channel_id>/<episode_id>/`. Mọi test tạm chỉ đặt trong `_sandbox/` và xóa sạch trước khi chạy `python scripts/janitor.py --check`.

---

## 2. NHIỆM VỤ CHI TIẾT (THỰC HIỆN TUẦN TỰ TỪ 0 ĐẾN 5)

### Nhiệm vụ 0: Vá 4 lỗi Phase 3 & Khóa luật phối hợp 3 skill thiết kế

1. **`04-video-factory/02-audio-and-sync/aligner.py`:**
   * **Bỏ fallback âm thầm sang `_mock_align`:** Khi `engine` là `faster-whisper`, `whisperx` hoặc `cli` mà thiếu gói/lỗi chạy, BẮT BUỘC raise lỗi rõ ràng (chỉ chạy `_mock_align` khi người dùng truyền tường minh `engine="mock"`).
   * **Bổ sung nhánh `engine == "cli"`:** Đọc `WHISPER_CMD` từ `.env` (bổ sung vào `.env.example`), hỗ trợ placeholder `{wav}`, `{out_json}`, `{lang}`, `{model}` và phân tích lệnh an toàn trên Windows (`shlex.split(..., posix=(os.name != "nt"))`).
2. **`04-video-factory/02-audio-and-sync/tts_adapter.py`:**
   * Sửa nhánh `mode == "cli"`: Ghi lời thoại ra file tạm UTF-8 (`{text_file}`) thay vì nhét trực tiếp vào chuỗi lệnh, và dùng `shlex.split(formatted, posix=(os.name != "nt"))` để không bị hỏng đường dẫn `\` trên Windows.
3. **`04-video-factory/01-script-and-loop/script_gate.py` & `01-skills-and-governance/schemas/models.py`:**
   * Thêm trường tùy chọn `hook_en_gloss: str | None = None` vào `ScriptDocument` (bản dịch nghĩa ngắn tiếng Anh do `02-strategist` điền kèm cho kịch bản tiếng Việt để `hookscore.py` chấm chuẩn). Xuất lại `script.schema.json`.
   * Trong `evaluate_script`: Nếu `script.language == "vi"`, ưu tiên chấm `hookscore.py` trên `hook_en_gloss` (nếu có); nếu chưa có `hook_en_gloss` thì ghi cảnh báo ngôn ngữ vào `warnings` thay vì chặn nhầm do regex tiếng Anh. Đồng thời kiểm tra cờ `spoken_keyword_in_first_10s` (nếu `False` thì gắn cảnh báo/lỗi).
4. **`04-video-factory/02-audio-and-sync/audio_processor.py` & `engine_discovery.py`:**
   * Trong `run_audio_sync_stage`: Đọc đúng `loudness_normalization` (`target_lufs`, `true_peak_dbtp`, `lra`) và `output_format` (`sample_rate_hz`, `channels`) từ `channels/<channel_id>/voice-config.json`.
   * Nâng cấp `process_voice_audio` sang **FFmpeg `loudnorm` 2-pass tuyến tính** (pass 1 đo `input_i`, `input_tp`, `input_lra`, `input_thresh`, pass 2 áp `linear=true`) để giọng đọc sạch, không bị bơm tạp âm.
   * Trong `engine_discovery.py`: Khi cấu hình `api`, thử kiểm tra kết nối TCP/HTTP nhanh (timeout 1.5s) để báo đúng `READY` vs `UNREACHABLE` thay vì chỉ thấy có chữ trong `.env` là báo `READY`.
5. **Khóa luật phối hợp hài hòa 3 skill trong `01-skills-and-governance/agents/03-art-director.md`:**
   * Bổ sung mục **Quy tắc phối hợp tuần tự (Cấm nạp cả 3 skill cùng lúc để tránh xung đột):**
     * Bước 1 — Dựng layout mới từ đầu: chỉ nạp `Taste Skill`.
     * Bước 2 — Chốt phong cách & khóa `brand-dna.json`: chỉ nạp `Hallmark`.
     * Bước 3 — Dọn sạch dấu vết AI đại trà trên template đã có: chỉ nạp `unslop`.

---

### Nhiệm vụ 1: Xây dựng Trạm 3 — Asset Factory (`04-video-factory/03-asset-factory/`)

Xây dựng `asset_factory.py` đọc `script.json` + `channels/<channel_id>/brand-dna.json` và chuẩn bị tài nguyên hình ảnh cho từng cảnh vào `assets/`:

1. **Định tuyến theo tiền tố hoặc loại `visual_cue`:**
   * `motion_card` (mặc định): Xuất file đặc tả JSON dữ liệu phẳng (tiêu đề cảnh, `on_screen_text`, bảng màu từ `brand-dna.json`) để Remotion tự dựng đồ họa động bằng React.
   * `comfyui:<prompt>`: Gọi local ComfyUI API (đọc `COMFYUI_URL` từ `.env`, thêm vào `.env.example`) lưu ảnh vào `assets/<scene_id>.png` (hỗ trợ chế độ `mock` tạo ảnh PNG phẳng theo bảng màu `brand-dna.json` cho test).
   * `footage:<local_path_or_url>`: Dùng FFmpeg cắt lát ngắn 3–5 giây, xóa hoàn toàn âm thanh gốc (`-an`), đưa vào `assets/<scene_id>.mp4` để Remotion đóng khung biến đổi chống Reused Content.
2. **Xuất `assets_manifest.json`** ánh xạ từng `scene_id` -> `asset_type`, `asset_path`, `metadata`.

---

### Nhiệm vụ 2: Xây dựng Trạm 4 — Remotion Compositor & Visual QA (`04-video-factory/04-remotion-compositor/`)

1. **`timeline_builder.py`:**
   * Gộp `script.json` + `alignment.json` + `assets_manifest.json` + `brand-dna.json` thành `timeline.json` (validate chặt bằng `TimelineDocument` trong `models.py`).
   * Tự động tính `width`/`height` theo `aspect_ratio` (`1920x1080` cho `16:9`, `1080x1920` cho `9:16`), `fps=30`, chia `start_frame`/`duration_frames` khớp với word-level `alignment.json`, sinh track `subtitles` và `sfx_events` (trỏ tới `_runtime/media-library/sfx/` nếu có).
2. **Lõi Remotion (`remotion-app/`):**
   * Khởi tạo dự án Remotion (TypeScript/React) gọn nhẹ, đọc trực tiếp `timeline.json` và `brand-dna.json` qua `--props`.
   * Tạo template mẫu `src/templates/_template/` hỗ trợ cả `16:9` và `9:16`: nền phẳng có chủ đích (tuyệt đối không gradient tím-xanh AI), typography rõ nét, phụ đề vùng an toàn UI, thẻ callout cho `on_screen_text`, hỗ trợ hiển thị `motion_card` / ảnh / clip footage.
3. **Visual QA & Render Runner (`render_runner.py`):**
   * Hỗ trợ chụp 4 khung hình mẫu (0s, 3s, giữa video, cuối video) vào `qa_frames/` bằng `npx remotion still` để Art Director duyệt trước khi render full (`npx remotion render` xuất `assets/raw_video.mp4`).
   * Hỗ trợ chế độ `--render-mode ffmpeg-fallback` (dùng FFmpeg dựng video phẳng theo `brand-dna.json` + ảnh `qa_frames/` mẫu) để chạy kiểm thử CI/pytest nhanh mà không phải kéo Chromium nặng trong unit test.

---

### Nhiệm vụ 3: Xây dựng Trạm 5 — Finishing, SEO Thô & Nối kín `orchestrator.py`

1. **`04-video-factory/05-finishing-packaging/packager.py`:**
   * **Hậu kỳ FFmpeg:** Ghép `raw_video.mp4` + `voice_clean.wav` + nhạc nền BGM (nếu có trong `_runtime/media-library/bgm/`, tự động hạ âm lượng bằng `sidechaincompress` theo thông số `auto_ducking` trong `voice-config.json`), ưu tiên GPU `h264_nvenc` (tự động fallback sang `libx264` nếu không có GPU), bắt buộc gắn cờ **`-map_metadata -1`** để xóa sạch dấu vết encoder.
   * **SEO thô & Đóng gói:**
     * Tạo slug không dấu từ `script.title` (ví dụ `bi-mat-hook-3-giay`) và xuất bộ sản phẩm sạch vào `output/`: `<slug>.mp4`, `<slug>.png` (thumbnail trích xuất/dựng từ khung hình đại diện), `<slug>.srt` (chép từ Trạm 2 đổi tên theo slug).
     * Nếu `aspect_ratio == "16:9"`, gọi trực tiếp `01-skills-and-governance/skills-official/youtube-agent-skill/skills/yt-chapters/chapters.py --json` trên file `.srt` để nhúng Chapters hợp lệ vào mô tả.
     * Sinh `output/metadata.json` bám đúng cấu trúc `channels/<channel_id>/seo-template.json` (Tiêu đề, Mô tả, Hashtags 3–5 thẻ, Bình luận ghim, Chapters).
     * Xuất `output/audit_log.json` (validate bằng `AuditLogDocument` trong `models.py`) tổng hợp đủ: `source_outlier_id`, `hook_formula_id`, `hook_score`, `title_thumb_lint_passed`, `loop_check_passed`, `visual_qa_flags`, `audio_metrics`.
2. **Nối kín `03-local-bridge/pipeline-orchestrator/orchestrator.py`:**
   * Thay thế 3 stub `NOT_IMPLEMENTED_YET` (`03_assets`, `04_remotion`, `05_finishing`) bằng lời gọi thực thi thật, validate Pydantic schema tại mọi ranh giới, hỗ trợ thêm cờ `--render-mode remotion|ffmpeg-fallback` và `--asset-mode auto|mock`.

---

### Nhiệm vụ 4: Xây dựng Vòng lặp Retention & CLI Khởi tạo kênh (`05-channel-ops-and-feedback/`)

1. **`05-channel-ops-and-feedback/retention-feedback/run_retention_audit.py`:**
   * CLI nhận `--csv <retention.csv>` + tùy chọn `--srt <file.srt>`, `--audit-log <audit_log.json>`, `--duration <sec>`.
   * Gọi trực tiếp `01-skills-and-governance/skills-official/youtube-agent-skill/skills/yt-retention/retention.py --json`.
   * Đối chiếu kết quả `HOOK LEAK`, `CLIFFS`, `SLIDE` với `audit_log.json` (nếu cung cấp) theo đúng Ma trận truy vết lỗi trong `04-auditor.md` và xuất báo cáo Markdown ngắn gọn vào `05-channel-ops-and-feedback/debug-reports/<episode_id>_debug.md`.
2. **`05-channel-ops-and-feedback/launch-kits/init_channel.py`:**
   * CLI 1 lệnh: `init_channel.py --channel-id <id> --language <vi|en> --aspect-ratio <16:9|9:16> [--existing]`.
   * Tự động nhân bản `01-skills-and-governance/channels/_template/` sang `01-skills-and-governance/channels/<channel_id>/` (cập nhật đúng `channel_id`, `language`, `aspect_ratio`, `active_engine`), tạo thư mục `05-channel-ops-and-feedback/launch-kits/<channel_id>/` kèm file `LAUNCH_CHECKLIST.md` (tách rõ trường hợp kênh mới cần ngâm nuôi vs kênh có sẵn `--existing` cần khám bệnh Retention trước).

---

### Nhiệm vụ 5: Kiểm thử, Nghiệm thu Clean Gate & Báo cáo

1. Cài đặt gói cần thiết cho `04-video-factory/04-remotion-compositor/remotion-app/` và kiểm tra TypeScript (`npx tsc --noEmit`) không có lỗi.
2. Viết đầy đủ unit/integration test bằng `pytest` (dùng `tmp_path`, chạy thật FFmpeg với `--render-mode ffmpeg-fallback` và test end-to-end 5 trạm của `orchestrator.py` + `run_retention_audit.py` + `init_channel.py`) tại `04-video-factory/tests/` và `05-channel-ops-and-feedback/tests/`.
3. Chạy toàn bộ `pytest` trên cả dự án đảm bảo 100% pass.
4. Xóa sạch `_sandbox/` và chạy `python scripts/janitor.py --check` đảm bảo **CLEAN GATE PASSED** (exit code `0`).
5. Cập nhật `01-skills-and-governance/state-handoff/STATE.md` ghi rõ: **Toàn bộ khung hệ thống `v1.0` (Giai đoạn 1–4) đã hoàn tất 100%**, kèm hướng dẫn 3 lệnh thực chiến để cắm 1 kênh có sẵn vào chạy thử trọn 5 trạm và chạy khám bệnh Retention.
6. Tạo commit sạch: `feat(phase-4): harden phase-3 audio, complete video factory stages 3-5, and add retention ops`.
7. Báo cáo ngắn gọn cho tôi gồm 4 phần:
   * Xác nhận đã vá xong 4 lỗi Phase 3 và cập nhật luật phối hợp 3 skill trong `03-art-director.md`.
   * Kết quả `pytest` toàn dự án, kiểm tra TypeScript Remotion và Clean Gate (`janitor.py --check`).
   * Hướng dẫn chạy thử trọn vẹn 1 tập xuyên suốt 5 trạm (`01_script_gate` -> `05_finishing`) ra file `<slug>.mp4` + `audit_log.json`.
   * Hướng dẫn 2 lệnh cắm 1 kênh có sẵn vào hệ thống (`init_channel.py --existing` và `run_retention_audit.py`).