# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-25 (**Hoàn tất nâng cấp `hoang` v2.0 — 11v11 Real Player Cutouts, 0 khung hộp AI Slop, End Screen 4-Cột Độc Bản & xuất thành phẩm `ep_tottenham_bournemouth_v1` (`h264_nvenc`)**)

## 1. Đã xong
- **Lột xác hoàn toàn kênh `hoang` v2.0 — Xóa sạch dấu vết AI Slop & tách biệt 100% khỏi `football_reels_vi` và `dong_ta`:**
  - Nâng cấp `render_runner.py` (`LocalAssetServer` phục vụ `/players/` -> `playerUrls`) & `types.ts` để hiển thị ảnh cutout cầu thủ thật độ phân giải cao.
  - Xóa hoàn toàn khung hộp bo góc kiểu AI (`HoangScenes.tsx`), thay bằng 2 module broadcast tràn viền:
    1. `src/templates/hoang/HoangDuelStage.tsx`: Mở màn 2 ngôi sao đối mặt tràn viền (`HoangHookScene`), 4 cảnh chấm điểm **đầy đủ 11 vs 11 cầu thủ thật** (`Thủ môn 1v1` to đối mặt; `Hàng thủ 4v4`, `Tuyến giữa 3v3`, `Hàng công 3v3` xếp đội hình 2 tầng sắc nét, tuyến thắng nổi màu + tuyến thua hạ bão hòa).
    2. `src/templates/hoang/HoangVerdictStage.tsx`: **End Screen độc bản 100%** (0% trùng 2 kênh bóng đá kia) — 2 ngôi sao đối mặt kẹp tỷ số trần khổng lồ `1 : 1` + **Bảng tổng sắp 4 cột dọc** (`THỦ MÔN · HÀNG THỦ · TUYẾN GIỮA · HÀNG CÔNG`) có logo CLB thắng & MVP từng tuyến + dải góc thế trận + thanh bình luận 3 phe (`TOTTENHAM THẮNG | HÒA 1-1 | BOURNEMOUTH THẮNG`).
    3. `src/templates/hoang/HoangMain.tsx`: Bỏ hộp góc trên phải, dùng chữ `HOANG` mảnh + 4 thanh vạch điểm tuyến trần + phụ đề không hộp nền.
  - Cập nhật `.agents/skills/hoang-4lines-director/SKILL.md` khóa chuẩn 11v11 cutout & cấm khung hộp bo góc AI cho mọi tập sau.
- **Thành phẩm v2.0 `ep_tottenham_bournemouth_v1` (Tottenham Hotspur vs AFC Bournemouth · Premier League Boxing Day 2026/27):**
  - 22 ảnh cutout chính thức mùa 2026/27 (`Kinský · Porro · Van Hecke · Van de Ven · Robertson · Tonali · Kudus · Maddison · Tel · Solanke · Marmoush` vs `Petrović · Smith · Hill · Silva · Truffert · Adams · Tavernier · Kluivert · Rayan · Evanilson · Scott`).
  - Giọng nữ **Trúc Ly** (`52.42s`, `-14.01 LUFS`, Whisper exact sync mượt tới `52.42s`), **7/7 QA Gate PASS**, `h264_nvenc`, `npx tsc --noEmit` exit `0`, `pytest` PASS, `janitor.py --check` **CLEAN GATE PASSED**.

## 2. Đang dừng ở đâu
- Gói thành phẩm v2.0 sẵn sàng đăng Facebook Reels tại `_runtime/episodes/hoang/ep_tottenham_bournemouth_v1/output/`.

## 3. Bước kế tiếp
- Duyệt video `tottenham-vs-bournemouth-4-tuyen-ai-nhinh-hon.mp4` (v2.0 với 22 ảnh cầu thủ thật & End Screen 4 cột độc bản), ảnh bìa `tottenham-vs-bournemouth-4-tuyen-ai-nhinh-hon.png` và `facebook_post.txt` trước khi đăng lên Facebook Reels kênh **Hoang**.
