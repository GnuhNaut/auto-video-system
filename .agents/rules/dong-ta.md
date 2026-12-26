---
trigger: glob
description: Hard production rules for the `dong_ta` (Đông Tà) European football Reels channel.
globs: "01-skills-and-governance/channels/dong_ta/**, _runtime/episodes/dong_ta/**, 04-video-factory/04-remotion-compositor/remotion-app/src/templates/dong_ta/**"
---

# Rules — Kênh `dong_ta` (Đông Tà)

1. **Bản sắc tách biệt tuyệt đối khỏi `football_reels_vi`:**
   - Chỉ làm bóng đá châu Âu (EPL, Serie A, La Liga, Bundesliga, Champions League, Siêu Cúp).
   - Chỉ bóc lệch pha đám đông bằng 3 dữ kiện cứng (**KHÔNG chốt tỷ số cụ thể**), thời lượng **20–26 giây** (5 beats), giọng **Nhật Phong**, **Seamless Infinite Loop**.
   - Cấm tuyệt đối lối liệt kê `"Thứ nhất / Thứ hai / Thứ ba"`.
2. **Chống lặp đồ họa & bắt buộc kiểm định Choreography:**
   - Luôn tuân thủ skill `.agents/skills/dong-ta-motion-director/SKILL.md`.
   - 3 beats bằng chứng (Beats 2–4) bắt buộc dùng **3 `motion_primitive` SVG khác nhau**; không lặp nguyên bộ `(theme_id + 3 proof primitives + cover_variant)` của tập trước.
   - Mọi tập phải vượt qua `.agents/skills/dong-ta-motion-director/scripts/validate_choreography.py --json` (`exit 0`).
3. **Sạch chính sách & sạch hiển thị:**
   - Cấm tuyệt đối từ khóa cá cược và cấm lộ chuỗi phiên âm TTS (`In-tơ`, `La-di-ô`, `Ác-xê-nan`, `Pa-lét`, `Xê-ri A`) vào `script.json`, phụ đề hay đồ họa.
   - Cấm tuyệt đối mọi khung hình dính biển LED nhà cái (`1XBET`, `betsson`, `DAZNBET`, `Betano`, `Stake`, `BK8`, `Fun88`, `W88`, `M88`, `BWIN`) và không che mặt cầu thủ.
   - Luôn soi trực tiếp `assets/cover_final.png`, `qa_frames/qa_all_scenes.png`, `qa_frames/qa_motion_strip.png`, `qa_frames/qa_ergonomics_overlay.png` và `qa_report.json` (7/7 PASS) trước khi render MP4 NVENC.
