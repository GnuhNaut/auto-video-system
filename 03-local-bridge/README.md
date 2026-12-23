# 03-local-bridge

Module cầu nối chạy trên máy cục bộ có IP dân cư để kéo dữ liệu và điều phối pipeline sản xuất video (triển khai ở giai đoạn sau).

## Phân chia thư mục

- `home-ip-worker/`: Tác vụ cần IP cục bộ (ví dụ: lấy transcript/tài nguyên bằng `yt-dlp`).
- `pipeline-orchestrator/`: Điều phối luồng chạy từ `topic_brief.json` qua các bước của `04-video-factory/`.
- `tests/`: Bộ kiểm thử tự động cho module.
