# 03 — Unslop Visual QA Checklist (`03-unslop-qa.md`)

Danh mục kiểm duyệt bắt buộc để quét sạch dấu vết "AI Slop" và lỗi giao diện nghiệp dư trước khi xuất bản (Bước 3 của Art Director & cổng kiểm tra tự động `validate_production_qa`).

## 1. Cấm hộp đặc màu đen che lấp khung hình
- **CẤM** đặt khối thẻ nền đen đặc kích thước lớn chiếm `30–40%` màn hình trên.
- Thẻ số liệu phải gọn nhẹ (`<= 20–22%` chiều cao), dùng nền bán trong suốt `rgba(10, 14, 20, 0.72)` + `backdropFilter: blur(6px)`, không có các dòng chữ trang trí vô nghĩa kiểu *"MATCH ANALYSIS · FLAT BROADCAST"* hay *"KEY METRIC · OPTA DESK"*.

## 2. Cấm thanh đếm cảnh cố định (`01/06`, `02/12`) & thanh tiêu đề thừa
- **CẤM** gắn thanh header cố định suốt video có số đếm slide kiểu `LPBANK V-LEAGUE ... | 01/06` — đây là dấu hiệu đặc trưng của video slide tự động làm người xem lướt qua ngay.
- Tên giải đấu chỉ xuất hiện ngắn gọn dạng nhãn nhỏ trong `matchup_pill` mở đầu hoặc trên ảnh bìa `FootballCover`.

## 3. Quy chuẩn phụ đề Karaoke: Căn giữa — Không hộp nền — Viền đen dày
- **CẤM TUYỆT ĐỐI** hộp nền đen chữ nhật bao quanh phụ đề, **CẤM** vạch dọc màu đỏ bên trái hộp phụ đề, và **CẤM** đặt phụ đề lệch trái.
- **CẤM** cắt phụ đề vụn vặt `2–3 từ` rời rạc hoặc để từ cuối câu (`"Ninh,"`, `"12."`) rớt lẻ sang nhịp sau.
- **Chuẩn bắt buộc trên `9:16`:**
  - Vị trí căn giữa tuyệt đối: `left: 64px`, `right: 64px`, `bottom: 350px`, `textAlign: "center"`.
  - Kiểu chữ: `58px` `Be Vietnam Pro ExtraBold` (`fontWeight: 800`), màu trắng `#FFFFFF`, từ đang phát âm tô sáng vàng `#FFD43B`.
  - Độ tương phản tự thân không cần hộp nền: `WebkitTextStroke: "3px #0A0D12"`, `paintOrder: "stroke fill"`, `textShadow: "0 4px 14px rgba(0, 0, 0, 0.92)"`.
  - Nhịp chữ: gom **5–7 từ/nhịp** (hiển thị 1–2 dòng cân đối, ngắt đúng dấu câu), nhịp cuối kéo dài trọn tới `total_frames` kết hợp `apad=pad_dur=0.25` trên âm thanh để không bao giờ cụt chữ hay cụt âm tiết cuối.

## 4. Cấm tuyệt đối rò rỉ mã kỹ thuật ra hình ảnh & bài đăng
- Không một chuỗi kỹ thuật nào được phép lọt lên khung hình, phụ đề, mô tả hay `facebook_post.txt`:
  - Cấm lộ mã định danh nội bộ: `football_reels_vi`, `ep_cahn_bacninh_v2`, `s01`, `channel_id`.
  - Cấm lộ ghi chú kỹ thuật tiếng Anh / mã màu: `visual_cue`, `body_hint`, `chyron`, `callout`, `flat editorial`, `split metric`, `hairline`, `badge`, `opta desk`, `motion card`, `#0F131A`, `#E63946`.
- Trước khi chốt tập, bắt buộc kiểm tra trực tiếp bằng mắt **5 tài nguyên thực tế**: ảnh bìa riêng `output/<slug>.png` (khác hoàn toàn `qa_01_hook_3s.png`), đủ 4 ảnh `qa_frames/`, 5 block cuối `.srt`, và toàn văn `output/facebook_post.txt`.
