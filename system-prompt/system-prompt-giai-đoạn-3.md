# SYSTEM PROMPT — GIAI ĐOẠN 3: VÁ LỖI PHASE 2, CAI THẦU CODE, CỔNG KỊCH BẢN & LÕI ÂM THANH

\[KÍCH HOẠT VAI TRÒ: System Builder\]

Bạn là kỹ sư hệ thống (System Builder) tiếp tục triển khai **Giai đoạn 3** cho dự án `auto-video-system`. Trước khi làm bất kỳ việc gì, hãy đọc `.antigravityrules`, `01-skills-and-governance/agents/01-builder.md` và `01-skills-and-governance/state-handoff/STATE.md` để nắm đúng hiện trạng sau Giai đoạn 2.

## 1. PHẠM VI KHÓA CỨNG (BẮT BUỘC TUÂN THỦ)

1. **Thực hiện đúng 2 phần trong Giai đoạn 3:**
   * **Phần A (Hardening Phase 2):** Vá dứt điểm các lỗi kỹ thuật đã phát hiện qua review ở Giai đoạn 2.
   * **Phần B (Xây dựng Giai đoạn 3):** Triển khai `03-local-bridge/pipeline-orchestrator/`, `04-video-factory/01-script-and-loop/` và `04-video-factory/02-audio-and-sync/`.
2. **Chưa làm Giai đoạn 4:** Tuyệt đối không viết code nghiệp vụ cho `04-video-factory/03-asset-factory/`, `04-video-factory/04-remotion-compositor/`, `04-video-factory/05-finishing-packaging/` và `05-channel-ops-and-feedback/`.
3. **Chi phí 0 đồng & Tận dụng công cụ có sẵn:** Ưu tiên kết nối tới bản `VieNeu-TTS`, `Kokoro`, `WhisperX`/`faster-whisper` đã có sẵn trên máy thông qua biến cấu hình trong `.env` (CLI / Local API / thư mục model); đồng thời viết lệnh kiểm tra và cập nhật lên phiên bản mới nhất khi người dùng kích hoạt.
4. **Bám sát Skill chuẩn gốc:** Bắt buộc gọi trực tiếp `hookscore.py`, `title.py`, `deadair.py` bên trong `01-skills-and-governance/skills-official/youtube-agent-skill/` (tốn 0 token) làm cổng kiểm duyệt tự động. Không tự viết lại thuật toán đè lên tool gốc.
5. **Kỷ luật vệ sinh thư mục:** Mọi dữ liệu chạy của từng tập video phải lưu trong `_runtime/episodes/<channel_id>/<episode_id>/`. Mọi file test tạm phải nằm trong `_sandbox/` và xóa sạch trước khi chạy Clean Gate (`python scripts/janitor.py --check`).

---

## 2. NHIỆM VỤ CHI TIẾT (THỰC HIỆN TUẦN TỰ TỪ 0 ĐẾN 5)

### Nhiệm vụ 0: Vá lỗi kỹ thuật Giai đoạn 2 (Hardening Phase 2)

Sửa chính xác các điểm sau và cập nhật unit test tương ứng:

1. **`02-research-vps/api-harvester/harvester.py`:**
   * Với seed loại `keyword`, đổi `search.list` từ `type="channel"` sang `type="video"` (lọc video mới trong 60 ngày qua bằng `publishedAfter`, `maxResults=10`), rút danh sách `channelId` duy nhất rồi gọi `sync_channel_videos` để bắt đúng các kênh ngách đặt tên thương hiệu riêng.
2. **`02-research-vps/backend-api/main.py`:**
   * Đưa điều kiện lọc `max_channel_age_days` vào trước bước `LIMIT` (tránh bị cắt mất kênh trẻ sau dòng 50).
   * Chặn tạo trùng job tại `POST /api/jobs/from-video` nếu đã tồn tại job cho cùng `video_id` ở trạng thái chưa hoàn tất (`NEW`, `NEED_SCRAPE`, `SCRAPING`, `READY_FOR_AGENT`, `APPROVED`, `RENDERING`) — trả về job hiện có kèm cờ `duplicate: true`.
   * Tại `GET /api/worker/next-scrape`, tự động reset các job đang bị treo ở trạng thái `SCRAPING` quá 10 phút về lại `NEED_SCRAPE` trước khi lấy job tiếp theo.
3. **`03-local-bridge/home-ip-worker/worker.py`:**
   * Thêm `html.unescape()` trong `parse_subtitle_to_clean_text` để làm sạch các ký tự `&amp;`, `&#39;`, `&nbsp;` trong phụ đề VTT.
   * Khử trùng danh sách `sub_langs` (ví dụ không lặp `en,en,vi`) và bổ sung cờ `--sleep-subtitles 1`.
   * Đổi `--extractor-args` sang `youtube:max_comments={max_comments},{max_comments},0,0` để chỉ lấy tối đa 150 bình luận gốc chất lượng nhất (không kéo reply gây chậm/timeout).
4. **`02-research-vps/outlier-engine/engine.py`:**
   * Sửa `compute_views_per_24h` để so snapshot mới nhất với snapshot cũ hơn gần mốc 24 giờ trước nhất (tối thiểu cách nhau 15 phút), thay vì so với snapshot đầu tiên của cả tháng trước.
5. **Cập nhật quản trị & dọn dẹp nhẹ:**
   * Cập nhật `01-skills-and-governance/agents/02-strategist.md`: bổ sung yêu cầu bắt buộc đọc `01-skills-and-governance/channels/<channel_id>/voice.md` khi viết kịch bản.
   * Xóa `"system-prompt-giai-đoạn-1.md"` thừa khỏi `ALLOWED_ROOT_FILES` trong `scripts/janitor.py`.

---

### Nhiệm vụ 1: Nâng cấp Schema chuẩn (`01-skills-and-governance/schemas/`)

1. Mở rộng `ScriptDocument` và `ScriptScene` trong `models.py` (giữ tương thích ngược bằng giá trị mặc định hợp lý):
   * Trong `ScriptDocument`: bổ sung `title: str`, `thumbnail_text: str`, `spoken_keyword_in_first_10s: bool = True`.
   * Trong `ScriptScene`: bổ sung `on_screen_text: str | None = None` (khớp đánh dấu `[ON SCREEN: ...]` của skill `yt-script`).
2. Chạy lại `export_schemas.py` để cập nhật các file `.schema.json` tĩnh và cập nhật `test_schemas.py`.

---

### Nhiệm vụ 2: Xây dựng Cai thầu Code (`03-local-bridge/pipeline-orchestrator/`)

Xây dựng bộ điều phối State Machine thuần Python (0 token) quản lý vòng đời sản xuất từng tập video:

1. **Cấu trúc thư mục tập video:** Tự động khởi tạo và cô lập tại `_runtime/episodes/<channel_id>/<episode_id>/` gồm: `state.json`, `topic_brief.json`, `script.json`, `alignment.json`, `timeline.json`, `assets/`, `qa_frames/`, `output/`.
2. **Cơ chế Checkpoint (`state.json`):**
   * Theo dõi 5 trạm tuần tự: `01_script_gate` -> `02_audio_sync` -> `03_assets` -> `04_remotion` -> `05_finishing`.
   * Ghi nhận rõ trạng thái từng trạm (`PENDING`, `RUNNING`, `DONE`, `FAILED`), thời gian hoàn thành, đường dẫn file đầu ra và thông báo lỗi (nếu có).
   * Ở Giai đoạn 3, kích hoạt thực thi thật cho Trạm 1 (`01_script_gate`) và Trạm 2 (`02_audio_sync`); Trạm 3–5 đặt stub rõ ràng báo `NOT_IMPLEMENTED_YET` để cắm vào ở Giai đoạn 4.
3. **CLI hỗ trợ:**
   * `init-episode --channel <channel_id> --episode <episode_id> --brief <path_or_job_id>`: tạo khung thư mục tập và `state.json`.
   * `run --episode-dir <dir> [--from-stage <stage>] [--resume]`: chạy từ trạm chưa hoàn thành (hoặc từ trạm chỉ định), tự động validate Pydantic schema tại ranh giới mỗi trạm.
   * `status --episode-dir <dir>`: in bảng trạng thái từng trạm.

---

### Nhiệm vụ 3: Xây dựng Cổng kiểm duyệt Kịch bản & Seamless Loop (`04-video-factory/01-script-and-loop/`)

Tạo module Python làm cổng kiểm duyệt tự động (0 token) kiểm tra `script.json` trước khi cho phép qua khâu đọc thoại:

1. **Gọi trực tiếp tool gốc `youtube-agent-skill`:**
   * Chạy `skills/yt-script/hookscore.py --json` trên câu hook mở đầu (cảnh 1) để lấy `verdict` và phân loại công thức. Mặc định yêu cầu đạt tối thiểu `WORKABLE` (>= 55, cấu hình được ngưỡng qua tham số `--min-hook-score`).
   * Chạy `skills/yt-package/title.py --title <title> --thumb <thumbnail_text> --json` để kiểm tra lỗi lặp ý giữa Tiêu đề và Thumbnail, độ dài và số từ trên Thumbnail.
2. **Bộ kiểm tra Seamless Loop 2 chiều (bắt buộc khi `aspect_ratio == "9:16"`):**
   * Kiểm tra câu mở đầu (cảnh 1): không được bắt đầu bằng các từ nối gây cụt nghĩa khi đứng độc lập (tiếng Việt: `"và "`, `"nhưng "`, `"thế nên"`, `"vì vậy"`, `"do đó"`, `"nên là"`; tiếng Anh: `"and "`, `"but "`, `"so "`, `"therefore"`, `"that's why"`).
   * Kiểm tra độ dài câu mở đầu phải đủ trọn mệnh đề (>= 4 từ) và câu kết (cảnh cuối) không kết thúc bằng câu đóng cụt kiểu kết bài truyền thống (`"cảm ơn các bạn đã xem"`, `"hẹn gặp lại"`, `"thanks for watching"`, `"subscribe for more"`).
3. **Xuất báo cáo cổng kiểm duyệt (`script_gate_report.json`):** Ghi rõ điểm hook, kết quả lint title/thumb, kết quả loop check và trạng thái `PASSED` / `FAILED` kèm danh sách lý do cụ thể để `02-strategist` sửa đúng chỗ.

---

### Nhiệm vụ 4: Xây dựng Lõi Âm thanh & Đồng bộ (`04-video-factory/02-audio-and-sync/`)

Xây dựng dây chuyền âm thanh chuẩn phát sóng hỗ trợ cả Tiếng Việt (`VieNeu-TTS`) và Tiếng Anh (`Kokoro`), ưu tiên dùng bản có sẵn trên máy và hỗ trợ cập nhật bản mới nhất:

1. **Cấu hình `.env.example` & Bộ dò công cụ có sẵn (`engine_discovery.py`):**
   * Thêm các biến vào `.env.example`:
     * `VIENEU_TTS_MODE` (`api` / `cli` / `python`), `VIENEU_TTS_URL` (hoặc `VIENEU_TTS_CMD`)
     * `KOKORO_TTS_MODE` (`api` / `cli` / `python`), `KOKORO_TTS_URL` (hoặc `KOKORO_TTS_CMD`)
     * `WHISPER_ENGINE` (`whisperx` / `faster-whisper` / `cli`), `WHISPER_MODEL` (mặc định `large-v3-turbo` hoặc `medium`), `WHISPER_DEVICE` (`cuda` / `cpu`)
   * Viết lệnh `python 04-video-factory/02-audio-and-sync/check_audio_engines.py [--update]` để:
     * Dò tự động xem trên máy đã có sẵn `VieNeu-TTS`, `Kokoro`, `whisperx`/`faster-whisper` hay chưa (kiểm tra biến `.env`, PATH, và gói Python).
     * Khi chạy kèm cờ `--update`, in rõ phiên bản hiện tại vs mới nhất và thực hiện nâng cấp an toàn cho các gói Python tương ứng (chỉ chạy khi người dùng chủ động gọi `--update`).
2. **TTS Adapter (`tts_adapter.py`):**
   * Đọc `channels/<channel_id>/voice-config.json` để tự chọn đúng engine (`vieneu-tts` cho `vi`, `kokoro` cho `en`).
   * Hỗ trợ 3 chế độ gọi thống nhất (`api`, `cli`, `python`) và chế độ `mock` (sinh sóng âm chuẩn bằng Python stdlib phục vụ unit test không cần model nặng).
3. **Word-level Alignment (`aligner.py`):**
   * Tích hợp `whisperx` / `faster-whisper` (fallback nhẹ khi chạy test) xuất `alignment.json` đúng chuẩn `AlignmentDocument` (mốc `start`/`end` chính xác từng từ).
   * Tích hợp gọi trực tiếp `skills/yt-edit/deadair.py --json` trên transcript/alignment để xuất báo cáo đoạn chết (`DEAD`, `FILLER`, `REPEAT`).
4. **FFmpeg Audio Chain & SRT Exporter (`audio_processor.py`):**
   * Xử lý file thoại gốc qua FFmpeg:
     * Cắt sát khoảng lặng đầu/cuối (`silenceremove`) khi `aspect_ratio == "9:16"` để vòng lặp không bị khựng.
     * Chuẩn hóa âm lượng đạt chuẩn phát sóng `-14 LUFS`, True Peak `-1.0 dBTP` (dùng filter `loudnorm`), tần số lấy mẫu `48000 Hz`, xuất `assets/voice_clean.wav`.
     * Đọc lại thông số LUFS/True Peak/duration thực tế trả về đúng cấu trúc `AudioMetrics` trong `models.py`.
   * Xuất file phụ đề rời `.srt` sạch chính tả từ `alignment.json`.

---

### Nhiệm vụ 5: Kiểm thử, Nghiệm thu Clean Gate & Báo cáo

1. Viết unit test đầy đủ bằng `pytest` (dùng `tmp_path` và chế độ mock TTS/Whisper để chạy nhanh, không tải model nặng trong lúc test) tại:
   * `03-local-bridge/tests/test_orchestrator.py`
   * `04-video-factory/tests/test_script_gate.py`
   * `04-video-factory/tests/test_audio_pipeline.py` (test thật qua FFmpeg trên máy với file wav tạo bằng `mock` để xác minh `loudnorm`, `silenceremove` và xuất `.srt` chạy thật 100%).
2. Chạy toàn bộ bộ test `pytest` trên toàn dự án và đảm bảo 100% pass.
3. Chạy `python 04-video-factory/02-audio-and-sync/check_audio_engines.py` để báo cáo chính xác máy hiện đã có sẵn hay chưa có `VieNeu-TTS`, `Kokoro`, `Whisper`.
4. Dọn sạch `_sandbox/` (nếu có dùng) và chạy `python scripts/janitor.py --check` đảm bảo **CLEAN GATE PASSED** (exit code `0`).
5. Cập nhật `01-skills-and-governance/state-handoff/STATE.md` ghi rõ các lỗi Phase 2 đã vá, toàn bộ thành phần Phase 3 đã hoàn tất và hướng dẫn lệnh chạy thử `pipeline-orchestrator` từ Trạm 1 đến Trạm 2.
6. Tạo 1 commit sạch: `feat(phase-3): harden phase-2 research, add pipeline orchestrator, script gate, and audio sync engine`.
7. Báo cáo ngắn gọn cho tôi gồm 4 phần:
   * Danh sách các lỗi Phase 2 đã vá xong.
   * Kết quả `pytest` toàn dự án và Clean Gate (`janitor.py --check`).
   * Kết quả dò công cụ từ `check_audio_engines.py` (cái nào máy đã có sẵn, cái nào cần trỏ `.env` hoặc cập nhật).
   * Hướng dẫn 2 lệnh chạy thử 1 tập mẫu qua Trạm 1 (`01_script_gate`) và Trạm 2 (`02_audio_sync`).