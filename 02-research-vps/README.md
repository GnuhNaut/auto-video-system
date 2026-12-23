# 02-research-vps

Module nghiên cứu thị trường và phát hiện chủ đề tiềm năng chạy trên VPS (triển khai ở giai đoạn sau).

## Phân chia thư mục

- `api-harvester/`: Thu thập dữ liệu kênh/video từ YouTube API (xoay vòng key miễn phí).
- `outlier-engine/`: Phát hiện video outlier (vượt trội so với trung bình kênh/ngách).
- `database/`: Lược đồ và lưu trữ dữ liệu nghiên cứu.
- `backend-api/`: API cung cấp `topic_brief.json` cho Local Bridge.
- `web-dashboard/`: Giao diện theo dõi chủ đề và hiệu suất ngách.
- `deploy/`: Cấu hình triển khai miễn phí/mã nguồn mở.
- `tests/`: Bộ kiểm thử tự động cho module.
