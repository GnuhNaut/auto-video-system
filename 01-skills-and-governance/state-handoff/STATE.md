# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-25 (**Hoàn tất `dong_ta` v3.0 — Human-Editor Redesign: Cắt cảnh nhanh có nhịp thở, Freeze-Frame khoanh phấn trên sân cỏ, Báo giấy sáng `#F4EFE6`, Phụ đề tối giản TV & Thoại 1 luận điểm tự nhiên**)

## 1. Đã xong
- **Lột xác hoàn toàn khỏi mùi AI & tách biệt 180° với `football_reels_vi` (`HumanEditorScenes.tsx`, `DongTaMain.tsx`, `DongTaCover.tsx`):**
  - Bỏ hoàn toàn khung hộp mờ nổi giữa màn hình, bỏ thanh header pill/progress bar nặng nề, bỏ karaoke phóng to nhảy màu từng chữ.
  - Xây 4 chế độ dựng kiểu Editor người thật trong `src/templates/dong_ta/HumanEditorScenes.tsx`:
    1. `raw_action` (50% thời lượng video): footage 1080p St James' Park sạch thoáng 100%, cắt nhanh có nhịp thở (chỉ chèn 1 dòng chữ biên tập trần không hộp ở đầu mở màn).
    2. `freeze_annotate` (2 khoảnh khắc): giữ nguyên khung sân cỏ sống động rồi **đứng hình (`<Freeze>`)** vẽ vòng phấn vàng + mũi tên đỏ (`evolvePath`) chỉ thẳng vào khoảng trống hàng thủ trên sân.
    3. `paper_stat` (2 cú cắt đột biến thị giác): toàn màn hình **báo giấy sáng `#F4EFE6`** + chữ mực đen `#141414` + số đỏ `#C81E1E` gạch tay + vệt dạ quang vàng (ngược 180° nền tối của `football_reels_vi`).
    4. `editorial_outro`: **Phiếu Dự Đoán Báo In** (`#F4EFE6`, đổ bóng in đậm `10px 10px 0px #141414`, dải đỏ `GÓC DỰ ĐOÁN · ĐÔNG TÀ`, 2 logo CLB chính thức + tỷ số chốt `2 - 2` + vệt dạ quang vàng `CỬA SÁNG: HAI ĐỘI NỔ SÚNG · 3 BÀN+` + câu kéo bình luận tỷ số & theo dõi Đông Tà).
  - Phụ đề tối giản kiểu TV (`bottom: 345px`, không nhảy màu karaoke từng chữ, **tự đảo màu chữ trắng trên footage ↔ mực đen trên báo giấy sáng**); góc trên chỉ giữ watermark tinh gọn `ĐÔNG TÀ`.
  - Ảnh bìa mới `editorial_print`: nửa trên Haaland 1920×1080 nguyên nét cắt vát chéo xuống nửa dưới báo giấy sáng `#F4EFE6` + 2 logo CLB chính thức + `BẪY SẠCH LƯỚI / HỞ SƯỜN`.
- **Lột xác nội dung & giọng đọc tự nhiên (`voice.md`, `channel.json`, `audio-profile.json`, `validate_choreography.py`):**
  - Khóa cấm từ nối AI (`Chưa hết`, `Nhìn sang`, `Thứ nhất/hai/ba`), bỏ công thức 3 ý & bỏ ép loop gượng; chuyển sang **1 luận điểm phản biện đời thường + chốt cửa sáng & tỷ số phong cách soi kèo kín đáo (100% sạch chính sách) + CTA kéo comment & follow**, đọc liền 1 mạch bằng giọng **Nhật Phong** (`segment_mode: "single_track"`, `speech_rate: 1.07`, BGM nhẹ `-23 dB`, 0 SFX chói).
  - Sửa chuẩn đo `check_audio_tail_integrity` trong `aligner.py` đo đúng cửa sổ `0.40s` cuối của từ nói cuối cùng.
- **Thành phẩm `ep_newcastle_mancity_v1` (Newcastle United vs Manchester City — Boxing Day, St James' Park):**
  - 10 cú cắt nhanh sạch 0 biển LED nhà cái (`39.867s`, `-14.03 LUFS`), **7/7 cổng `qa_report.json` PASSED**, `h264_nvenc`, `npx tsc --noEmit` exit `0`, `pytest -q` **61 passed**, `python scripts/janitor.py --check` **CLEAN GATE PASSED**.

## 2. Đang dừng ở đâu
- **Hoàn tất 100% `dong_ta` Human-Editor v3.0** cùng gói thành phẩm xuất bản tại `_runtime/episodes/dong_ta/ep_newcastle_mancity_v1/output/`.

## 3. Bước kế tiếp
- Xem và duyệt trực tiếp `newcastle-vs-man-city-bay-sach-luoi-boxing-day.mp4`, ảnh bìa báo sáng `newcastle-vs-man-city-bay-sach-luoi-boxing-day.png` và `facebook_post.txt` trước khi sản xuất hàng loạt các trận tiếp theo.
