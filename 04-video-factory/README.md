# 04-video-factory

Nhà máy sản xuất video tự động 0 đồng cho cả định dạng 16:9 và 9:16 (Tiếng Việt & Tiếng Anh), triển khai ở giai đoạn sau.

## Phân chia thư mục

- `01-script-and-loop/`: Sinh kịch bản, chấm điểm Hook, kiểm tra Seamless Loop và xuất `script.json`.
- `02-audio-and-sync/`: Tạo giọng đọc (`vieneu-tts` / `kokoro`), chuẩn hóa `-14 LUFS`, căn chỉnh thời gian xuất `alignment.json` và `.srt`.
- `03-asset-factory/`: Tạo/tuyển chọn hình ảnh, đồ họa bám sát `brand-dna.json` và kiểm duyệt Visual QA.
- `04-remotion-compositor/`: Dựng khung hình và xuất `timeline.json` bằng Remotion.
- `05-finishing-packaging/`: Render cuối (FFmpeg, xóa metadata `-map_metadata -1`), tạo bộ đóng gói và `audit_log.json`.
- `tests/`: Bộ kiểm thử tự động cho module.
