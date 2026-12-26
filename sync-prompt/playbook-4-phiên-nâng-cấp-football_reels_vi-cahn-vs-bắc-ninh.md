# PLAYBOOK 4 PHIÊN — NÂNG CẤP `football_reels_vi` v2.0 (TRẬN CAHN vs BẮC NINH)

> **Cách chạy:** Mỗi Phiên bên dưới chạy trong **1 phiên chat mới sạch** trên Agent Antigravity tại thư mục `auto-video-system` để tuân thủ tuyệt đối luật Auto-Router (1 phiên = 1 vai trò).

---

## PHIÊN 1 — KẾT NỐI ĐỘNG CƠ ÂM THANH THẬT & KHỞI TẠO KÊNH (`[Role: System Builder]`)

\[KÍCH HOẠT VAI TRÒ: System Builder\]

Tôi muốn dùng `auto-video-system` (v1.0.1) để xây mới hoàn toàn kênh phân tích bóng đá `football_reels_vi` (9:16, Tiếng Việt). Ở Phiên 1 này CHỈ làm hạ tầng kỹ thuật, chưa thiết kế giao diện và chưa viết kịch bản:

1. Chạy `init_channel.py --channel-id football_reels_vi --language vi --aspect-ratio 9:16 --existing` để khởi tạo thư mục hồ sơ kênh.
2. Đọc (chỉ đọc, không sửa) `E:\Workspace\fairuse\src\tts_vi_engine.py`, `E:\Workspace\fairuse\src\vieneu_worker.py` và `E:\Workspace\fairuse\config_reels_vi.yaml` để cấu hình file `.env` tại gốc `auto-video-system`:
   * Kết nối thật **VieNeu-TTS (giọng Hải Đăng)** qua `VIENEU_TTS_MODE` / `VIENEU_TTS_CMD` (hoặc `URL`).
   * Kết nối thật **Whisper** đang có trên máy qua `WHISPER_ENGINE` / `WHISPER_CMD`.
   * Cập nhật `01-skills-and-governance/channels/football_reels_vi/voice-config.json` đúng `voice_id` giọng Hải Đăng, chuẩn `-14 LUFS`, `auto_ducking` nhẹ (`bgm_base_db: -21.0`), không dùng SFX.
3. Chép nhạc nền `E:\Workspace\fairuse\data\bgm\ambient_pad.wav` sang `_runtime/media-library/bgm/ambient_pad.wav` và chép font tiếng Việt (nếu có trong `E:\Workspace\fairuse\remotion-studio\public\`) sang `_runtime/media-library/fonts/`.
4. Bổ sung cổng chặn **từ cấm chính sách bóng đá** vào `04-video-factory/01-script-and-loop/script_gate.py`: đọc mảng `banned_words` từ `channels/<channel_id>/seo-template.json`, nếu phát hiện từ cấm (`kèo`, `nhà cái`, `cá độ`, `tài xỉu`, `handicap`, `kèo chấp`, `xuống tiền`, `tất tay`, `bóng rung`) trong tiêu đề, thumbnail text hoặc lời thoại thì lập tức `FAILED`. Viết unit test tương ứng trong `test_script_gate.py`.
5. Chạy `check_audio_engines.py`, `pytest` toàn dự án và `python scripts/janitor.py --check`. Cập nhật `STATE.md` và báo cáo kết quả.

---

## PHIÊN 2 — ĐẬP BỎ TEMPLATE NEON CŨ, THIẾT KẾ MỚI EDITORIAL SPORTS (`[Role: Art Director]`)

\[KÍCH HOẠT VAI TRÒ: Art Director\]

Đọc `01-skills-and-governance/agents/03-art-director.md` và `01-skills-and-governance/channels/football_reels_vi/brand-dna.json`.

Tôi muốn **đập bỏ hoàn toàn** phong cách cũ (màu xanh neon phát sáng `#00E676`, hiệu ứng glow, bố cục rập khuôn AI) của kênh bóng đá và dựng mới chuẩn **Editorial Sports Broadcast** (phẳng, sắc nét, tương phản cao kiểu đồ họa phân tích thể thao truyền hình *The Athletic / Opta*):

1. Thiết kế lại `01-skills-and-governance/channels/football_reels_vi/brand-dna.json`:
   * Bảng màu phẳng có chủ đích (cấm neon glow, cấm gradient tím-xanh AI): nền than đá sâu `#0F131A`, bề mặt thẻ `#1A202C`, chữ chính `#F8FAFC`, chữ phụ `#94A3B8`, màu nhấn đỏ-cam báo chí `#E63946` (CAHN/điểm nhấn) và vàng cát `#E9C46A` (chỉ số/tỷ số).
   * Typography: `Oswald` (tiêu đề & tỷ số), `Be Vietnam Pro` (phụ đề tiếng Việt), `JetBrains Mono` (thông số điểm/hiệu số).
   * Vùng an toàn 9:16 Reels/Shorts: giữ toàn bộ chữ và đồ họa trong `top: 180px`, `bottom: 340px`, lề phải chừa `140px`.
2. Thiết kế và tạo mới component `04-video-factory/04-remotion-compositor/remotion-app/src/templates/football_reels_vi/EditorialFootball.tsx` nhận chuẩn `AutoVideoProps` và đăng ký `football_reels_vi: EditorialFootball` vào `TEMPLATE_REGISTRY` trong `Root.tsx`:
   * Bố cục phẳng: thanh giải đấu nhỏ ở góc trên (`LPBANK V-LEAGUE 2026/27 · ĐÁ BÙ VÒNG 8`), thẻ số liệu/callout góc cạnh rõ ràng không glow, hỗ trợ mượt cả `footage`, `image` và `motion_card` qua `LocalAssetServer`, phụ đề tiếng Việt tối giản 3–5 từ/nhịp sắc nét trong vùng an toàn.
3. Chạy `npx tsc --noEmit` trong `remotion-app/` đảm bảo 0 lỗi và `python scripts/janitor.py --check`.

---

## PHIÊN 3 — VIẾT KỊCH BẢN MỚI TRẬN CAHN vs BẮC NINH & CHẤM CỔNG TRẠM 1 (`[Role: Content Strategist]`)

\[KÍCH HOẠT VAI TRÒ: Content Strategist\]

Đọc `01-skills-and-governance/agents/02-strategist.md` và các skill gốc trong `01-skills-and-governance/skills-official/youtube-agent-skill/` (`yt-script`, `yt-package`, `yt-shorts`, `yt-seo`).

1. Viết mới hoàn toàn `01-skills-and-governance/channels/football_reels_vi/voice.md` và `seo-template.json`:
   * Văn phong bình luận viên chiến thuật sắc gọn, nói bằng dữ liệu, **cấm từ sáo rỗng AI** (*"cực gắt"*, *"đại chiến nảy lửa"*, *"không thể bỏ lỡ"*) và khóa mảng `banned_words` chính sách (`kèo`, `nhà cái`, `cá độ`, `tài xỉu`, `handicap`, `kèo chấp`, `xuống tiền`, `tất tay`, `bóng rung`).
   * Cấu trúc SEO mới: Tiêu đề dưới 55 ký tự (không spam emoji), 3–5 hashtag đúng ngách (`#vleague`, `#cahn`, `#bacninh`, `#nhandinhbongda`).
2. Khởi tạo tập `_runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2/` với `topic_brief.json` và viết `script.json` **1 trận duy nhất (35–45 giây)** dựa trên dữ liệu thực tế đã xác minh sau (TUYỆT ĐỐI không bịa thêm số liệu ngoài danh sách này):
   * **Giải đấu:** Đá bù vòng 8 LPBank V-League 2026/2027 — 19h15 ngày 25/12/2026 tại SVĐ Hàng Đẫy.
   * **Tình thế bảng xếp hạng:** Nam Định dẫn đầu 30 điểm (hiệu số +16, 13 trận); Công an Hà Nội (HLV Polking) xếp nhì 27 điểm (hiệu số +12, 12 trận); tân binh Bắc Ninh FC xếp hạng 11 với 12 điểm (hiệu số -3, 12 trận). Đây là lần đầu tiên CAHN và Bắc Ninh chạm trán tại V-League.
   * **Mâu thuẫn chiến thuật:** Muốn cướp ngôi vô địch lượt đi của Nam Định, CAHN buộc phải thắng cách biệt ít nhất 5 bàn (hoặc cách biệt 4 bàn từ 5-1 trở lên, vì thắng 4-0 vẫn kém Nam Định bàn thắng sân khách 9 vs 12).
   * **Nhân sự nổi bật:** CAHN có Quang Hải, Leo Artur, Đình Bắc, Văn Hậu; Bắc Ninh có các cầu thủ giàu kinh nghiệm như Hải Huy, Hồng Quân, Văn Công, Brenner, Rafael Santos.
   * **Yêu cầu kịch bản:** Có `hook_en_gloss` để `hookscore.py` chấm đạt **>= 72 (`STRONG`)**, cặp `title` + `thumbnail_text` không lặp chữ qua `title.py`, chốt dự đoán tỷ số rõ ràng, đạt Seamless Loop 2 chiều tự nhiên (không dùng câu kết sáo rỗng), `sfx_tag: null`.
3. Chạy trực tiếp `script_gate.py --script _runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2/script.json --min-hook-score 72` cho đến khi `script_gate_report.json` đạt `PASSED` 100%.

---

## PHIÊN 4 — RENDER THẬT XUYÊN 5 TRẠM & DUYỆT VISUAL QA (`[Role: System Builder]`)

\[KÍCH HOẠT VAI TRÒ: System Builder\]

1. Chạy `orchestrator.py run --episode-dir _runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2 --render-mode remotion` xuyên suốt cả 5 trạm (`01_script_gate` -> `05_finishing`) bằng **VieNeu-TTS giọng Hải Đăng thật** và **Whisper thật** đã cấu hình ở Phiên 1.
2. Kiểm tra đủ 5 thành phẩm sạch trong `_runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2/output/` (`<slug>.mp4`, `<slug>.png`, `<slug>.srt`, `metadata.json`, `audit_log.json`) và 4 ảnh kiểm duyệt trong `qa_frames/`.
3. Chạy `python scripts/janitor.py --check`, cập nhật `STATE.md` và báo cáo:
   * Đường dẫn file `.mp4` thành phẩm và 4 ảnh `qa_frames/`.
   * Tóm tắt thông số trong `audit_log.json` (`hook_score`, `title_thumb_lint_passed`, `loop_check_passed`, `integrated_lufs`, `metadata_stripped`).