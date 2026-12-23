# auto-video-system (v1.0)

Hệ thống sản xuất video tự động đa kênh (16:9 và 9:16, Tiếng Anh và Tiếng Việt), vận hành với chi phí 0 đồng bằng mã nguồn mở.

## Cấu trúc thư mục chuẩn v1.0

- `.antigravityrules`: Quy tắc quản trị trung tâm (Auto-Router, Workspace Hygiene, Skill Fidelity, State Handoff).
- `scripts/`: Bộ script tiện ích cốt lõi (`bootstrap_check.py`, `janitor.py`, `switch_account.py`) và unit test tại `scripts/tests/`.
- `_sandbox/`: Vùng cách ly duy nhất cho chạy thử/debug tạm thời (bị chặn bởi `.gitignore`).
- `_runtime/`: Dữ liệu thực thi cục bộ (`episodes/`, `media-library/`, `tmp/`, `logs/`, `agent-profiles/`).
- `01-skills-and-governance/`: Vai trò Agent (`agents/`), bộ skill chuẩn (`skills-official/`), tài liệu schema (`schemas/`), cấu hình mẫu kênh (`channels/_template/`) và trạng thái bàn giao (`state-handoff/STATE.md`).
- `02-research-vps/`: Module nghiên cứu thị trường, thu thập dữ liệu đối thủ và phát hiện video đột phá (chưa triển khai code ở Giai đoạn 1).
- `03-local-bridge/`: Cầu nối máy cục bộ và điều phối pipeline sản xuất (chưa triển khai code ở Giai đoạn 1).
- `04-video-factory/`: Nhà máy sản xuất video từ kịch bản, âm thanh, tài nguyên hình ảnh đến dựng hình Remotion và đóng gói (chưa triển khai code ở Giai đoạn 1).
- `05-channel-ops-and-feedback/`: Vận hành kênh, bộ kit phát hành, phản hồi Retention và báo cáo debug (chưa triển khai code ở Giai đoạn 1).

## Khởi chạy nhanh (Giai đoạn 1)

```bash
# Kiểm tra công cụ và cấu trúc thư mục
python scripts/bootstrap_check.py

# Kiểm tra Clean Gate trước khi commit hoặc đổi tài khoản
python scripts/janitor.py --check

# Chạy unit test cho scripts
pytest scripts/tests
```
