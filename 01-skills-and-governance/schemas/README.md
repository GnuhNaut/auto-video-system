# Data Contract Schemas (`01-skills-and-governance/schemas/`)

Thư mục này lưu trữ các JSON Schema chuẩn dùng để kiểm định dữ liệu trao đổi giữa các module trong `auto-video-system`. Các file schema chi tiết sẽ được triển khai ở các giai đoạn tiếp theo.

## 5 Schema bắt buộc

1. **`topic_brief.json`**
   - **Nguồn tạo:** `02-research-vps/` (Outlier Engine & Backend API)
   - **Mục đích:** Đóng gói chủ đề tiềm năng, dữ liệu đối thủ tham chiếu, từ khóa mục tiêu, góc tiếp cận và ràng buộc kênh trước khi viết kịch bản.

2. **`script.json`**
   - **Nguồn tạo:** `04-video-factory/01-script-and-loop/` (vai trò Content Strategist)
   - **Mục đích:** Lưu kịch bản phân đoạn, điểm chấm Hook, kiểm định Seamless Loop 2 chiều (9:16), cặp Tiêu đề + Thumbnail và EDL (Edit Decision List).

3. **`alignment.json`**
   - **Nguồn tạo:** `04-video-factory/02-audio-and-sync/`
   - **Mục đích:** Lưu mốc thời gian cấp từ/câu đồng bộ với file giọng đọc đã chuẩn hóa `-14 LUFS`, phục vụ xuất `.srt` và căn khung hình Remotion.

4. **`timeline.json`**
   - **Nguồn tạo:** `04-video-factory/04-remotion-compositor/`
   - **Mục đích:** Đặc tả cấu trúc cảnh, asset hình ảnh/đồ họa, lớp phụ đề, BGM/SFX và thông số chuyển cảnh gửi vào bộ dựng Remotion/FFmpeg.

5. **`audit_log.json`**
   - **Nguồn tạo:** `04-video-factory/05-finishing-packaging/` và cập nhật bởi `05-channel-ops-and-feedback/`
   - **Mục đích:** Ghi nhật ký đầy đủ mọi quyết định kỹ thuật & QA (điểm Hook, kết quả Visual QA, thông số LUFS, cờ `-map_metadata -1`, phiên bản skill) để QA Auditor đối chiếu với Audience Retention khi truy vết lỗi.
