# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-24 (**Hoàn tất `v1.2` — Đóng kín 3 Visual Skills, `FootballCover` riêng biệt, Karaoke căn giữa không hộp nền, `apad` 0.25s, và `facebook_post.txt`**)

## 1. Đã xong
- **Đóng kín 3 Visual Skills (`0 PENDING_EXACT_URL`):**
  - Mở theo dõi Git trong `.gitignore` cho `01-skills-and-governance/skills-official/visual-standards/`.
  - Ban hành đủ 3 quy chuẩn chính thức: `01-taste-layout.md` (chủ thể/footage `>= 75%` khung hình, overlay `<= 22%`, bắt buộc Composition ảnh bìa riêng), `02-hallmark-brand.md` (màu bán trong suốt/phẳng có chủ đích, font `.ttf` tiếng Việt cục bộ, nhịp cắt `3–4s/cảnh`, vùng an toàn Reels), `03-unslop-qa.md` (cấm hộp đen lớn che màn hình, cấm thanh đếm cảnh `01/06`, phụ đề Karaoke căn giữa không hộp nền `58px` viền đen dày + bóng đổ 5–7 từ/nhịp, cấm lộ `channel_id`/`visual_cue`/mã hex).
  - Cập nhật `SKILL_INVENTORY.md` và `01-skills-and-governance/agents/03-art-director.md` trỏ trực tiếp tới 3 file trên (`0 PENDING_EXACT_URL`).
- **Composition ảnh bìa chuyên biệt (`FootballCover.tsx`):**
  - Đăng ký `<Composition id="FootballCover" width={1080} height={1920} fps={30} durationInFrames={1} />` trong `Root.tsx` (không phụ đề, không thanh tiến độ, không `01/06`, nền cận cảnh sắc nét nhất + vignette, chữ trung tâm `124–138px` `#FFD43B` viền đen dày + thanh đỏ `#E63946` + dòng phụ `44px`).
  - `render_runner.py` tự trích `assets/cover_bg.png`, render `FootballCover` ra `assets/cover_final.png`, và `packager.py` xuất ra `output/<slug>.png` (SHA-256 khác hoàn toàn `qa_01_hook_3s.png`).
- **Chống cụt âm tiết cuối & phụ đề cuối (`audio_processor.py` & `timeline_builder.py`):**
  - Nối `apad=pad_dur=0.25` ngay sau `silenceremove` cho `9:16`; khóa `end_frame` của câu phụ đề cuối kéo dài tới đúng `total_frames` (và cue cuối `.srt` tới `duration_sec`).
- **Gói đăng Facebook Reels sạch (`models.py`, `seo-template.json`, `packager.py`):**
  - Thêm `caption_body` và `cover_data` vào `ScriptDocument` (đã chạy `export_schemas.py`), thêm `channel_display_name` vào `seo-template.json`, xuất `output/facebook_post.txt` gồm đúng 3 phần (`=== CAPTION REELS ===`, `=== BÌNH LUẬN GHIM ===`, `=== TỆP ĐĂNG TẢI ===`) không lộ `football_reels_vi`.
- **Nâng cấp `EditorialFootball.tsx`, `asset_factory.py` & `voice.md`, sản xuất lại `ep_cahn_bacninh_v2`:**
  - `asset_factory.py`: zoom cắt `1.24x` dịch tâm bỏ `~6%` mép trên (`scale=1340:2382:force_original_aspect_ratio=increase,crop=1080:1920:(in_w-1080)/2:(in_h-1920)*0.62`).
  - `EditorialFootball.tsx`: xóa thanh header `01/06` và hộp đen lớn; overlay bán trong suốt `top: 195px` (`<= 20%` chiều cao, `blur(6px)`) với 4 dạng `matchup_pill`, `stat_strip`, `key_factor`, `score_stamp`; phụ đề Karaoke căn giữa không hộp nền (`left: 64px, right: 64px, bottom: 350px`, `58px` `Be Vietnam Pro ExtraBold`, viền đen `3px` + bóng đổ, 5–7 từ/nhịp, từ đang đọc sáng `#FFD43B`).
  - `voice.md` & `ep_cahn_bacninh_v2/script.json`: giọng đọc vị thế trận bóc bẫy đám đông bằng ngôn ngữ chuyên môn kín đáo an toàn chính sách, **11 cảnh cận cảnh V-League thật (`40.927s`, trung bình `3.72s/cảnh`)**, chốt **CAHN thắng 3-1**.
- **Kiểm thử & Clean Gate:** `npx tsc --noEmit` exit `0`, `pytest -q` **50/50 passed**, `python scripts/janitor.py --check` **CLEAN GATE PASSED**.

## 2. Đang dừng ở đâu
- **Hoàn tất 100% phiên bản `v1.2`** cùng toàn bộ gói thành phẩm xuất bản tại `_runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2/output/`.

## 3. Bước kế tiếp
- Sử dụng trực tiếp `output/facebook_post.txt`, `cahn-vs-bac-ninh-4-0-van-kem-nam-dinh.mp4` và `cahn-vs-bac-ninh-4-0-van-kem-nam-dinh.png` để đăng tải, hoặc sản xuất tập tiếp theo qua `[Mode: Auto-Produce]`.
