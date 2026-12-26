---
trigger: glob
description: Hard production rules for the `hoang` (Hoang) 4-lines 1v1 football Facebook Reels channel (Trúc Ly voice).
globs: "01-skills-and-governance/channels/hoang/**, _runtime/episodes/hoang/**, 04-video-factory/04-remotion-compositor/remotion-app/src/templates/hoang/**"
---

# Rules — Kênh `hoang` (Hoang — So Kè 4 Tuyến 1v1 · Giọng Trúc Ly)

1. **Bản sắc tách biệt tuyệt đối khỏi `football_reels_vi` và `dong_ta`:**
   - Tên hiển thị luôn là **`Hoang`** (KHÔNG dấu, không viết "Hoàng").
   - Giọng đọc bắt buộc là preset VieNeu-TTS v3 Turbo **`Trúc Ly`** (`voice_id: "truc_ly"` — Nữ · Bắc · Phong cách tự nhiên).
   - Format cốt lõi: **So Kè 4 Tuyến 1v1** (`Thủ môn` → `Hàng thủ` → `Tuyến giữa` → `Hàng công`) trên Facebook Reels `9:16` (`34–42s`, 8–10 cảnh cắt nhanh `3–4s/cảnh`), chốt **cửa sáng thế trận kín đáo** + **tỷ số logic khớp điểm tuyến** + **1 câu hỏi tranh luận kích comment & kéo follow**.
   - Bắt buộc đối chiếu **dữ liệu sống mùa giải hiện tại** trong `topic_dossier.json` (tuyệt đối không dùng trí nhớ cũ về CLB cầu thủ hay chấn thương).
2. **Bắt buộc tuân thủ Skill & Cổng kiểm định 0-Token:**
   - Luôn đọc và áp dụng `.agents/skills/hoang-4lines-director/SKILL.md`.
   - Mọi tập phải vượt qua cả 2 cổng trước Stage 2:
     - `.\.venv\Scripts\python.exe .agents\skills\hoang-4lines-director\scripts\validate_hoang_script.py --script <path> --json` (`exit 0`)
     - `.\.venv\Scripts\python.exe 04-video-factory\01-script-and-loop\script_gate.py --script <path> --min-hook-score 75` (`exit 0`)
   - Tiêu đề `<= 55` ký tự (`<= 40` mobile-safe), ảnh bìa `HoangCover` **tối đa 3 chữ** không lặp từ với tiêu đề, từ khóa CLB + giải đấu được nói tự nhiên trong **5–10s đầu lời thoại**.
3. **Chống AI Slop, Sạch Chính Sách & Sạch Hiển Thị:**
   - Cấm tuyệt đối hộp trắng che `50–60%` màn hình, cấm thanh đếm `01/04`, cấm hộp phụ đề, cấm `<Loop>` lặp 1 clip highlight. Giữ `>= 75%` footage thật 1080p sạch logo đài & 0 biển LED nhà cái (`1XBET`, `betsson`, `DAZNBET`, `Betano`, `Stake`, `BK8`, `Fun88`, `W88`, `M88`, `BWIN`).
   - Cấm tuyệt đối mọi từ khóa cá cược và cấm lộ chuỗi phiên âm TTS (`In-tơ`, `La-di-ô`, `Chen-xi`, `Ác-xê-nan`, `Xê-ri A`) lên `script.json`, phụ đề hay đồ họa.
   - Luôn soi trực tiếp `assets/cover_final.png`, `qa_frames/qa_all_scenes.png`, `qa_frames/qa_motion_strip.png`, `qa_frames/qa_ergonomics_overlay.png` và `qa_report.json` (**7/7 PASS**) trước khi render MP4 NVENC.
   - Tuyệt đối không chỉnh sửa thư mục tham chiếu cũ `E:\Workspace\fairuse\channels\hoang`.
