# 02 — Hallmark Brand Identity Standard (`02-hallmark-brand.md`)

Quy chuẩn khóa nhận diện thương hiệu kênh (`brand-dna.json`), hệ màu, typography tiếng Việt, nhịp cắt và vùng an toàn phát sóng (Bước 2 của Art Director khi khóa bản sắc kênh).

## 1. Hệ màu bán trong suốt & phẳng có chủ đích
- Sử dụng bảng màu tối trung tính có chiều sâu kết hợp bề mặt **bán trong suốt nhẹ** (`rgba(10, 14, 20, 0.72)` kèm `backdropFilter: blur(6px)`) và đường viền mảnh `1px solid rgba(255, 255, 255, 0.16)` để thẻ dữ liệu nổi bật sắc nét nhưng vẫn thấy ánh sáng sân cỏ chuyển động phía sau.
- Chỉ dùng đúng **2 màu nhấn có kỷ luật** trên mỗi kênh (ví dụ với `football_reels_vi`: đỏ thể thao `#E63946` cho điểm nhấn khẩn cấp/cặp đấu và vàng sáng `#FFD43B` cho con số quyết định & từ khóa Karaoke đang đọc).
- Cấm hoàn toàn hiệu ứng phát sáng neon (`box-shadow` bloom, xanh lá neon `#00E676`) và dải màu tím-xanh AI mặc định.

## 2. Font chữ tiếng Việt cục bộ chuẩn dấu 100%
- Bắt buộc nạp trực tiếp các file font `.ttf` tiếng Việt từ `_runtime/media-library/fonts/` qua `LocalAssetServer` với `font-display: block` (gồm `BeVietnamPro-Regular/Medium/SemiBold/Bold/ExtraBold/Black.ttf` và `Oswald-Medium/SemiBold/Bold.ttf`).
- Cấm phụ thuộc mạng ngoài khi render hoặc để trình duyệt tự rơi về font hệ thống làm vỡ dấu tiếng Việt (`Ấ`, `Đ`, `Ự`, `Ở`).
- Mọi con số tỷ số, điểm số, hiệu số bắt buộc bật `fontVariantNumeric: "tabular-nums"`.

## 3. Nhịp cắt nhanh giữ chân người xem (`3–4 giây/cảnh` cho `9:16`)
- Với video dọc `9:16` thời lượng `38–45 giây`, bắt buộc chia thành **10–12 cảnh footage ngắn**, trung bình **`3.0–4.0 giây/cảnh`** (không để 1 clip tĩnh kéo dài quá 5 giây gây tụt retention).
- Chuyển cảnh cắt thẳng (`hard cut`) đúng phách câu thoại từ `alignment.json`, kết hợp chuyển động zoom đẩy nhẹ (`1.0 -> 1.05`) trên từng clip để duy trì năng lượng thị giác liên tục.

## 4. Vùng an toàn giao diện Reels / Shorts / TikTok (`Safe Zone`)
- Trên khung dọc `1080×1920`, mọi thành phần đồ họa và chữ bắt buộc tuân thủ vùng an toàn:
  - **Mép trên (`top >= 175px`):** Tránh thanh trạng thái điện thoại, tai thỏ và thanh tìm kiếm Reels/Shorts (đặt overlay dữ liệu từ `top: 195px`).
  - **Mép dưới (`bottom >= 340px`):** Tránh tên tài khoản, mô tả caption và thanh nhạc cuộn phía dưới (đặt khối phụ đề từ `bottom: 350px`).
  - **Cột nút tương tác bên phải (`right >= 140px` ở nửa dưới khung hình):** Tránh cụm nút Thích / Bình luận / Chia sẻ / Lưu nằm dọc cạnh phải; với phụ đề căn giữa ở `bottom: 350px`, giữ lề đối xứng `left: 64px`, `right: 64px` (hoặc giới hạn chiều rộng dòng chữ `maxWidth: 880px` căn giữa) để chữ không bao giờ đè vào cột icon bên phải.
