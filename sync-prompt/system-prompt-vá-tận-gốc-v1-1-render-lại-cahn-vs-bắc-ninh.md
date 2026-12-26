# SYSTEM PROMPT — HOTFIX `v1.1`: VÁ TẬN GỐC 5 LỖI CHẤT LƯỢNG SẢN PHẨM & RENDER LẠI `ep_cahn_bacninh_v2`

\[KÍCH HOẠT VAI TRÒ: System Builder\]

Lần chạy thực chiến `ep_cahn_bacninh_v2` đã làm lộ 5 lỗi nghiêm trọng ở lõi sản xuất (in `visual_cue` tiếng Anh lên màn hình, nền đen không có footage bóng đá thật, phụ đề Whisper sai chính tả hàng loạt, TTS đọc sai "CAHN" / "5-1", và `pinned_comment` hardcode máy móc).

Nhiệm vụ của bạn là **vá dứt điểm cả 5 lỗi này ngay trong mã nguồn lõi của `auto-video-system`**, chạy lại toàn bộ unit test + TypeScript check, rồi **render lại trọn vẹn tập `ep_cahn_bacninh_v2`** để kiểm chứng sản phẩm thực tế đạt chuẩn phát hành.

---

## 1. PHẠM VI KHÓA CỨNG

1. Chỉ đọc (Read-only) kho footage bóng đá sạch từ `E:\Workspace\fairuse\remotion-studio\public\` để chép sang `_runtime/media-library/footage/football/` của `auto-video-system`. Tuyệt đối không sửa/xóa gì bên `E:\Workspace\fairuse`.
2. Mọi bản vá phải viết gọn, tổng quát cho mọi kênh trong hệ thống (không hardcode riêng cho 1 tập phim).
3. Kết thúc bắt buộc pass `npx tsc --noEmit`, 100% `pytest`, và `python scripts/janitor.py --check`.

---

## 2. NHIỆM VỤ CHI TIẾT (THỰC HIỆN TUẦN TỰ TỪ 1 ĐẾN 6)

### Nhiệm vụ 1: Sửa tận gốc lỗi chính tả phụ đề — Khớp chữ gốc `script.json` vào mốc thời gian Whisper

File: `04-video-factory/02-audio-and-sync/aligner.py`

1. **Tuyệt đối không dùng văn bản Whisper đoán lại làm chữ hiển thị** (vì Whisper hay nghe nhầm tiếng Việt thành *"CA Hardner"*, *"tháng 4 không"*, *"ấn luyện viên Peking"*).
2. Viết hàm `anchor_words_to_script(whisper_words: list[WordTiming], script_text: str, duration_sec: float) -> AlignmentDocument`:
   * Tách `script_text` thành danh sách từ gốc chuẩn chính tả (giữ nguyên dấu câu, viết hoa, tỷ số `4-0`, `5-1`, `CAHN`, `V-League`, `Polking`).
   * Chuẩn hóa chuỗi (lowercase, bỏ dấu câu) để so khớp `whisper_words` với `script_tokens` bằng `difflib.SequenceMatcher`.
   * Với các đoạn khớp (`equal`), lấy trực tiếp mốc `start`/`end` từ `whisper_words`.
   * Với các đoạn Whisper nghe sai/gộp/tách (`replace`, `insert`), nội suy tuyến tính chính xác mốc `start`/`end` trong khoảng thời gian giữa 2 mốc khớp liền kề (hoặc `[0, duration_sec]` ở đầu/cuối) rồi gán cho từng từ gốc trong `script_tokens`.
3. Gọi `anchor_words_to_script` ở cuối `align_audio()` cho mọi engine thật (`faster-whisper`, `whisperx`, `cli`) trước khi ghi `alignment.json` và xuất `.srt`.
4. Kết quả bắt buộc: `alignment.json` và `.srt` khớp nhịp nói thật từ Whisper nhưng **0% lỗi chính tả**.

---

### Nhiệm vụ 2: Tách lớp Phiên âm đọc TTS riêng (`pronunciation-map.json`)

Files: `04-video-factory/02-audio-and-sync/tts_adapter.py`, `01-skills-and-governance/channels/football_reels_vi/pronunciation-map.json`

1. Tạo file `01-skills-and-governance/channels/football_reels_vi/pronunciation-map.json` chứa bảng ánh xạ cụm từ trước khi gửi sang VieNeu-TTS (chỉ dùng cho âm thanh, KHÔNG ảnh hưởng chữ trên màn hình/phụ đề):
   * `"CAHN"` -> `"Công An Hà Nội"`
   * `"V-League"` -> `"Vê Lích"`
   * `"LPBank"` -> `"Lờ Pê Băng"`
   * `"Polking"` -> `"Pôn-king"`
   * `"Leo Artur"` -> `"Lê-ô Ác-tua"`
   * `"Brenner"` -> `"Bờ-ren-nơ"`
   * `"Rafael Santos"` -> `"Ra-pha-en San-tốt"`
   * Quy tắc regex tự động cho tỷ số bóng đá (ví dụ `\b(\d+)-(\d+)\b` -> đọc `"$1 $2"` như `4-0` -> `"bốn không"`, `5-1` -> `"năm một"`, `3-1` -> `"ba một"`, tránh đọc thành *"năm đến một"*), hiệu số `(+16)` -> `"dương 16"`, `(-3)` -> `"âm 3"`, giờ `19h15` / `19:15` -> `"19 giờ 15"`, ngày `25/12` -> `"25 tháng 12"`.
2. Trong `tts_adapter.py`, thêm hàm `apply_pronunciation_map(text: str, channel_id: str) -> str` tự động đọc `channels/<channel_id>/pronunciation-map.json` (nếu có) và áp dụng **ngay trước khi gửi text vào VieNeu-TTS / Kokoro**.

---

### Nhiệm vụ 3: Cấm in `visual_cue` lên màn hình & Bổ sung dữ liệu hiển thị có cấu trúc

Files: `01-skills-and-governance/schemas/models.py`, `04-video-factory/03-asset-factory/asset_factory.py`, `04-video-factory/04-remotion-compositor/render_runner.py`

1. Trong `models.py`:
   * Thêm trường tùy chọn `display_data: dict[str, Any] | None = None` vào `ScriptScene` (chứa dữ liệu tiếng Việt sạch để Remotion vẽ thẻ đồ họa như `badge`, `metric`, `subline`, `rows`).
   * Thêm trường tùy chọn `pinned_comment: str | None = None` vào `ScriptDocument`.
   * Chạy `export_schemas.py` cập nhật lại `script.schema.json`.
2. Trong `asset_factory.py`:
   * **Cấm tuyệt đối** gán `visual_cue` vào `body_hint` hay bất kỳ chuỗi hiển thị nào trên màn hình (`visual_cue` chỉ là chỉ dẫn kỹ thuật để Asset Factory chọn footage/ảnh).
   * Lưu `on_screen_text` và `display_data` sạch vào `assets_manifest.json` cho từng cảnh (kể cả khi cảnh dùng `footage:` hay `image:`).
   * Hỗ trợ cắt footage `footage:<path>` có tự động crop giữa chuẩn `9:16` (`1080x1920`, xóa logo góc đài truyền hình, `-an` xóa âm thanh gốc) và loop/kéo dài đủ thời lượng cảnh.
3. Trong `render_runner.py`:
   * Truyền đủ `headline` (từ `on_screen_text`) và `display_data` vào `sceneCards` trong `remotion_props.json` (không truyền `visual_cue`).
   * Thêm hàm kiểm tra tự động **Text Leak Guard**: nếu kênh là `vi` mà trong `remotion_props.json` có chuỗi hiển thị (`headline`, `subline`, `body_hint`) chứa từ khóa kỹ thuật tiếng Anh (`chyron`, `callout`, `flat editorial`, `hairline`, `#0F131A`, `tabular`, `minimalist`) thì ghi thẳng lỗi vào `visual_qa_flags` và cảnh báo ngay.

---

### Nhiệm vụ 4: Dựng lại `EditorialFootball.tsx` với Footage bóng đá thật toàn màn hình + Đồ họa phẳng sạch

File: `04-video-factory/04-remotion-compositor/remotion-app/src/templates/football_reels_vi/EditorialFootball.tsx`

1. **Lớp nền bắt buộc là Footage bóng đá thật toàn màn hình** (`OffthreadVideo` muted, `objectFit: "cover"`, phủ lớp tối mờ `rgba(10, 14, 22, 0.52)` để chữ và thẻ số liệu nổi sắc nét — không bao giờ là màn hình đen trống).
2. **Đồ họa Editorial Sports phẳng phía trên (trong vùng an toàn `top: 180px`, `bottom: 340px`, `right: 140px`):**
   * Thanh giải đấu gọn ở góc trên trái: `LPBANK V-LEAGUE 2026/27 · ĐÁ BÙ VÒNG 8`.
   * Thẻ thông tin chính giữa/trên chỉ hiển thị **100% tiếng Việt sạch** từ `card.headline` (`on_screen_text`) và `card.display_data` (con số nổi bật `metric`, dòng phụ ngắn `subline`, hoặc danh sách so sánh ngắn `rows`) — **tuyệt đối không render `body_hint` / `visual_cue`**.
3. **Phụ đề tiếng Việt sắc nét:** Căn giữa trong vùng an toàn dưới (`bottom: 350px`, `left: 56px`, `right: 140px`), chữ đậm `Be Vietnam Pro`, tương phản cao, 3–5 từ/nhịp lấy từ `alignment.json` đã khớp chữ gốc (0% sai chính tả).
4. Chạy `npx tsc --noEmit` đảm bảo **0 lỗi TypeScript**.

---

### Nhiệm vụ 5: Bỏ `pinned_comment` hardcode trong `packager.py`

File: `04-video-factory/05-finishing-packaging/packager.py`

1. Ưu tiên lấy `script.pinned_comment` (nếu có) thay vì câu hardcode *"Bạn thấy điểm nào đáng áp dụng nhất..."*.
2. Nếu `visual_qa_flags` phát hiện Text Leak từ Trạm 4, ghi đầy đủ vào `audit_log.json`.

---

### Nhiệm vụ 6: Chép Footage bóng đá thật, Cập nhật & Render lại trọn vẹn `ep_cahn_bacninh_v2`

1. Tìm các clip bóng đá sạch sẵn có bên `E:\Workspace\fairuse\remotion-studio\public\` (ưu tiên trong `football_hagl_nb`, `football_ars_rm` hoặc thư mục footage bóng đá) và chép sang `_runtime/media-library/footage/football/` để tái sử dụng lâu dài.
2. Cập nhật `_runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2/script.json`:
   * Gắn `visual_cue: "footage:<đường_dẫn_clip_thật>"` luân phiên cho cả 8 cảnh (mỗi cảnh 1 góc quay/clip khác nhau để nhịp hình sinh động).
   * Điền `display_data` tiếng Việt gọn, sắc nét cho từng cảnh (tỷ số `4-0`, `19:15 · 25/12`, `#1 Nam Định 30Đ (+16) vs #2 CAHN 27Đ (+12)`, `Bàn sân khách: 9 vs 12`, `Cần +5 bàn hoặc từ 5-1`, đội hình CAHN, đội hình Bắc Ninh, dự đoán `CAHN 3-1 Bắc Ninh`).
   * Điền `pinned_comment` tự nhiên đúng chất bóng đá: `"Theo anh em, CAHN có thắng đậm trên 4 bàn để cướp ngôi đầu lượt đi của Nam Định không? Ghé ngôi nhà chung bên dưới bàn luận trước giờ bóng lăn nhé!"`.
3. Chạy lại toàn bộ 5 trạm với công cụ thật:

   ```powershell
   .\.venv\Scripts\python.exe 03-local-bridge/pipeline-orchestrator/orchestrator.py run --episode-dir _runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2 --render-mode remotion
   ```
4. Xác minh bắt buộc trước khi báo cáo:
   * Mở đọc file `.srt` xuất ra: xác nhận **KHÔNG còn** *"CA Hardner"*, *"tháng 4 không"*, *"Peking"*, *"rừng 16"* — phải là đúng `CAHN`, `V-League`, `Polking`, `4-0`, `5-1`, `3-1`.
   * Mở kiểm tra 4 ảnh `qa_frames/`: xác nhận có **footage bóng đá thật ở nền**, **KHÔNG có 1 chữ tiếng Anh mô tả kỹ thuật nào**, chữ tiếng Việt sắc nét nằm gọn trong vùng an toàn.
   * Bổ sung unit test cho `anchor_words_to_script`, `apply_pronunciation_map` và Text Leak Guard; chạy toàn bộ `pytest` (100% pass) và `python scripts/janitor.py --check` (`CLEAN GATE PASSED`).
5. Cập nhật `STATE.md`, tạo commit sạch `fix(v1.1): anchor subtitles to script, add TTS pronunciation map, real footage backgrounds, and text-leak guard`, rồi báo cáo ngắn gọn đường dẫn file `.mp4`, `.srt` và 4 ảnh `qa_frames/` mới để tôi kiểm tra trực tiếp.