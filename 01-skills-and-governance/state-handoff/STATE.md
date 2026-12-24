# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-24 (**Hoàn tất `v2.2` — Polish Pass: Zero-Lag Reveals, Vietnamese Compound-Word Subtitle Lock, Cover Diacritic Padding, 58Hz Verdict Sub-Thud, Clean `metadata.json` & Mood-Matched Footage**)

## 1. Đã xong
- **Bỏ trễ khung đen rỗng & tăng cỡ chữ tối thiểu (`BroadcastMotion.tsx`, `EditorialFootball.tsx`):**
  - `EditorialReveal` bắt đầu hiện ngay từ `frame 0` (`opacity` 5 frames, stagger tối đa `2 frames`, đồng bộ với độ mờ khung thẻ `CenterDataCard` nên không bao giờ xuất hiện khung đen trống trơn ở `+0f`).
  - Khóa cỡ chữ tối thiểu `>= 26px` cho mọi nhãn/dòng phụ trong thẻ `center_data` và `30px` cho dòng kết luận trong `ScoreSlamCard`; cảnh `s02` đổi dòng phụ thành `"CÁI BẪY CỬA TRÊN HÀNG ĐẪY"` khớp 100% lời thoại.
- **Khóa chống tách đôi từ ghép tiếng Việt trong phụ đề (`aligner.py`, `timeline_builder.py`):**
  - Thêm `is_locked_vi_pair` & tối ưu hóa phân đoạn theo quy hoạch động trong `chunk_words_punctuation_first`: không cắt giữa 2 từ viết hoa liền nhau (`Hàng Đẫy`, `Bắc Ninh`, `Nam Định`, `Quang Hải`, `Leo Artur`, `Hải Huy`, `Văn Công`) và không tách đôi 14 cụm 2 âm tiết tiếng Việt cố định (`tân binh`, `cựu binh`, `thế trận`, `cách biệt`, `sân khách`, `ngôi đầu`, `nổ súng`, `hai đội`, `cửa trên`, `vượt rào`, `hàng thủ`, `phản công`, `lượt đi`, `tỷ số`), giữ 4–6 từ/nhịp ưu tiên dấu câu.
- **Sửa ảnh bìa chạm dấu & cân lại trọng tâm (`FootballCover.tsx`):**
  - Tăng padding trên thanh đỏ `headline_accent` (`padding: "16px 40px 10px"`, `lineHeight: 1.05`) giúp dấu tiếng Việt (`5 BÀN`) nằm gọn hoàn toàn trong khung đỏ; hạ trọng tâm cụm chữ + subhead xuống `top: 49% -> bottom: 10%` loại bỏ khoảng đen thừa phía dưới.
- **Phát âm mượt & 1 nhịp bass trầm duy nhất lúc chốt tỷ số (`pronunciation-map.json`, `audio-profile.json`, `audio_processor.py`):**
  - Bỏ dấu gạch nối trong tên riêng (`Polking -> Pôn king`, `Leo Artur -> Lê ô Ác tua`, `Brenner -> Bren nơ`, `Raphael Santos -> Ra pha en San tốt`).
  - Sinh `_runtime/media-library/sfx/verdict_sub_thud.wav` (0.35s, sóng sine 58Hz giảm nhanh) và trộn đúng 1 lần duy nhất ở `-18 dB` ngay đầu cảnh `is_verdict: true` kèm khoảng nghỉ `0.12s`.
- **Vá `metadata.json` sạch 100% (`packager.py`):**
  - Khi `script.caption_body` khác rỗng, dùng trực tiếp `caption_body` + hashtag cho cả `output/facebook_post.txt` lẫn `metadata.json["description"]`, loại bỏ hoàn toàn 4 gạch đầu dòng cũ.
- **Khớp cảm xúc footage & chiều sâu lập luận (`models.py`, `dossier-template.json`, `topic_dossier.json`, `script.json`):**
  - Bổ sung trường bắt buộc `form_evidence` vào `dossier-template.json` & `topic_dossier.json`, thêm `shot_mood` vào `ScriptScene` (đã đồng bộ `.schema.json`).
  - Render lại `ep_cahn_bacninh_v2` với `s01` pha tranh chấp/đi bóng căng thẳng (CAHN #30), `s07` bổ sung dẫn chứng xác thực Bắc Ninh mới âm 3 bàn sau 12 vòng, `s08` pha dứt điểm thẳng khung thành.
  - Đạt **7/7 cổng `qa_report.json` PASSED** (`35.247s`, `-14.02 LUFS`, `max_sync_drift=0.0133s`, 0 lỗi tách từ ghép trong 33 nhịp `.srt`), `npx tsc --noEmit` exit `0`, `pytest -q` **58 passed**, `python scripts/janitor.py --check` **CLEAN GATE PASSED**.

## 2. Đang dừng ở đâu
- **Hoàn tất 100% bản nâng cấp `v2.2`** cùng gói thành phẩm xuất bản sạch tại `_runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2/output/`.

## 3. Bước kế tiếp
- Sẵn sàng đăng tải trực tiếp `cahn-vs-bac-ninh-bay-cach-biet-o-hang-day.mp4`, `cahn-vs-bac-ninh-bay-cach-biet-o-hang-day.png` và `facebook_post.txt`, hoặc sản xuất tập/kênh mới với engine v2.2.
