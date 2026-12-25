---
description: End-to-end single-shot production workflow for a `dong_ta` European football Reel (20-26s, 5 beats, dynamic SVG motion graphics, Nhật Phong voice, Seamless Loop).
---

# Workflow `/produce-dong-ta`

1. **Research & Dossier (Trạm 0):**
   - Chọn 1 trong 4 trụ cột nội dung (`Cửa trên rỗng ruột`, `Thể lực nén & mất trục dọc`, `Kỵ giơ lối đá`, `Ngược pha tổng bàn thắng`).
   - Lập `_runtime/episodes/dong_ta/<episode_id>/topic_dossier.json` với tối thiểu 3 dữ kiện cứng đã xác minh + `form_evidence`.
2. **Choreography & Script Gate (Trạm 1):**
   - Đọc `.agents/skills/dong-ta-motion-director/SKILL.md` và `_runtime/episodes/dong_ta/choreography_history.json`.
   - Chọn 1 `theme_id` + 1 `cover_variant` + 5 `motion_primitive` (`poll_shatter` + 3 proof primitives khác nhau + `verdict_stamp`), viết `script.json` (KHÔNG chốt tỷ số, KHÔNG `"Thứ nhất/hai/ba"`, KHÔNG chữ phiên âm TTS, `hook_en_gloss` chấm `hookscore.py >= 75`, `title.py` PASS).
   - Chạy:
     ```powershell
     .\.venv\Scripts\python.exe .agents\skills\dong-ta-motion-director\scripts\validate_choreography.py --script _runtime/episodes/dong_ta/<episode_id>/script.json --json
     .\.venv\Scripts\python.exe 04-video-factory\01-script-and-loop\script_gate.py --script _runtime/episodes/dong_ta/<episode_id>/script.json --min-hook-score 75
     ```
3. **5-Segment Audio (Nhật Phong) & Clean Footage (Trạm 2–3):**
   - Chạy `audio_processor.py` (`segment_mode: "per_scene"`, giọng Nhật Phong, leading-only trim, `0.08s` đuôi sạch, micro-SFX sync tại `pivotFrame` & beats) và `asset_factory.py` (5 clip 1080p sạch biển LED nhà cái, `clip_dur >= beat_dur + 1.5s`, nền `cover_bg.png` 16:9 gốc `>= 1280px`).
4. **Deterministic QA & Visual Inspection (Trạm 4 `--qa-only`):**
   - Chạy `render_runner.py --episode-dir _runtime/episodes/dong_ta/<episode_id> --render-mode remotion --qa-only`.
   - Mở soi trực tiếp `assets/cover_final.png`, `qa_frames/qa_all_scenes.png`, `qa_frames/qa_motion_strip.png`, `qa_frames/qa_ergonomics_overlay.png` và `qa_report.json` (7/7 PASS). Sửa ngay mọi lỗi trước khi render MP4.
5. **NVENC Render, History Record & Packaging (Trạm 4–5):**
   - Chạy `orchestrator.py run --episode-dir _runtime/episodes/dong_ta/<episode_id> --from-stage 04_remotion --render-mode remotion --min-hook-score 75`.
   - Ghi nhận bộ choreography vào `choreography_history.json` qua `validate_choreography.py --script ... --record`.
   - Kiểm tra `output/<slug>.mp4`, `output/<slug>.png`, `output/<slug>.srt`, `output/facebook_post.txt`, `output/metadata.json` và chạy `python scripts/janitor.py --check`.
