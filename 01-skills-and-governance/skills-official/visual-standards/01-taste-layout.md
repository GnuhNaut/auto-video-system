# 01 — Taste Layout Standard (`01-taste-layout.md`)

Quy chuẩn kiến trúc bố cục thị giác bắt buộc cho mọi template Remotion và khung hình video trong `auto-video-system` (Bước 1 của Art Director khi dựng layout).

## 1. Tỷ lệ thống trị của chủ thể thật (`>= 75%` khung hình)
- **Footage / chủ thể chính bắt buộc chiếm tối thiểu `75%` diện tích hiển thị tự do của khung hình.** Khán giả xem Reels/Shorts để xem chuyển động, cảm xúc cầu thủ, pha bóng thật — không phải để đọc slide PowerPoint tối đen.
- Với định dạng dọc `9:16` (`1080×1920`), khi cắt từ nguồn `16:9`, bắt buộc áp dụng zoom tối thiểu **`1.24x`** kèm dịch tâm cắt bỏ `~6%` mép trên (`crop=1080:1920:(in_w-1080)/2:(in_h-1920)*0.62`) để đẩy toàn bộ logo nhà đài, bảng tỷ số góc trên và viền đen ra khỏi khung hình, đồng thời đưa cầu thủ/chủ thể lại gần mắt người xem.
- Ưu tiên tuyệt đối các cú máy **cận cảnh / trung cảnh** (cận mặt cầu thủ, cú sút, pha ăn mừng, HLV chỉ đạo, thủ môn cản phá); hạn chế tối đa góc máy toàn sân xa khiến cầu thủ bé li ti.

## 2. Giới hạn diện tích Overlay số liệu (`<= 22%` chiều cao)
- Mọi thẻ thông tin / số liệu đồ họa trên màn hình (`matchup_pill`, `stat_strip`, `key_factor`, `score_stamp`) **chỉ được chiếm tối đa `20–22%` chiều cao khung hình** (tương đương `<= 380–420px` trên khung `1920px`).
- Đặt gọn ở dải trên an toàn (`top: 195px` trên `9:16`), chừa toàn bộ vùng trung tâm từ `y = 580px` đến `y = 1480px` thông thoáng hoàn toàn cho chuyển động của chủ thể và trái bóng.
- Mỗi cảnh chỉ truyền tải **1 điểm dữ liệu cốt lõi** (tối đa 3 ý ngắn cho thẻ nhân tố). Không nhồi bảng biểu nhiều cột hoặc văn bản giải thích dài dòng lên thẻ đồ họa.

## 3. Bắt buộc tách biệt Composition Ảnh Bìa riêng (`Dedicated Cover`)
- **Cấm tuyệt đối** lấy trực tiếp một frame bất kỳ của video (`qa_00_start.png` hay `qa_01_hook_3s.png`) làm ảnh bìa xuất bản (`output/<slug>.png`), vì frame trong video luôn dính phụ đề đang đọc dở, thanh overlay nhỏ hoặc góc máy chuyển động mờ.
- Mọi kênh sản xuất bắt buộc có **Composition ảnh bìa chuyên biệt** (`durationInFrames={1}`, ví dụ `FootballCover` cho `football_reels_vi`):
  - **Nền ảnh bìa:** Phải là khung hình **cận cảnh sắc nét nhất** của nhân vật/cầu thủ tâm điểm (`cover_bg.png`), tăng nhẹ độ tương phản và phủ vignette tối trên/dưới có kiểm soát.
  - **Cụm chữ trung tâm kích thước lớn:** Tối ưu để đọc rõ ngay ở kích thước thu nhỏ trên feed điện thoại — nhãn giải nhỏ, cặp đấu, headline chính **2–4 chữ cỡ `124–138px`** (vàng `#FFD43B` hoặc trắng viền đen dày + thanh nhấn đỏ `#E63946`), và dòng phụ tối đa **5 chữ cỡ `44px`** bổ trợ ý cho tiêu đề (không lặp từ tiêu đề).
  - **Không rác giao diện:** Cấm tuyệt đối phụ đề, thanh tiến độ (`progress bar`) và số thứ tự cảnh (`01/06`) xuất hiện trên ảnh bìa.
