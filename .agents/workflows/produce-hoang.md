---
description: End-to-end single-shot production workflow for a `hoang` (Hoang) 4-lines 1v1 football Facebook Reel (34-42s, Trúc Ly voice, Tactical Cobalt & Amber HUD, 7/7 QA Gate, FB Reels Raw SEO).
---

# Workflow `/produce-hoang`

1. **Trạm 0 — Research & Dossier Dữ Liệu Sống (`topic_dossier.json`):**
   - Kiểm tra dữ liệu sống mùa giải hiện tại (đội hình thực tế, chấn thương/treo giò, phong độ 5 trận, bàn thắng/thủng lưới, giữ sạch lưới). **Tuyệt đối không dùng trí nhớ cũ.**
   - Lập `_runtime/episodes/hoang/<episode_id>/topic_dossier.json` theo `01-skills-and-governance/channels/hoang/dossier-template.json` với đủ `four_lines_audit` (`gk`, `def`, `mid`, `fwd`), `verified_facts`, và 3 `seo_queries`.
2. **Trạm 1 — Kịch Bản 4 Tuyến, SEO Thô & Cổng Kiểm Định (`script_gate.py` + `validate_hoang_script.py`):**
   - Đọc `01-skills-and-governance/channels/hoang/voice.md` và `.agents/skills/hoang-4lines-director/SKILL.md`.
   - Viết `script.json` (8–10 cảnh: `hoang_hook`, `raw_action`, 4 cảnh `hoang_duel` đủ `gk/def/mid/fwd`, `raw_action`, `hoang_verdict`; từ khóa 2 CLB + giải đấu trong 5–10s đầu; `thumbnail_text <= 3` chữ không trùng tiêu đề; `hook_en_gloss` đạt `hookscore.py >= 75`; 0 từ cá cược; 0 phiên âm TTS; có `caption_body` & `pinned_comment` chia phe).
   - Chạy bắt buộc cả 2 cổng:
     ```powershell
     .\.venv\Scripts\python.exe .agents\skills\hoang-4lines-director\scripts\validate_hoang_script.py --script _runtime/episodes/hoang/<episode_id>/script.json --json
     .\.venv\Scripts\python.exe 04-video-factory\01-script-and-loop\script_gate.py --script _runtime/episodes/hoang/<episode_id>/script.json --min-hook-score 75
     ```
3. **Trạm 2–3 — Giọng Trúc Ly (VieNeu v3 Turbo), Whisper Exact Sync & Footage Sạch LED:**
   - Chạy Stage 2 (`audio_processor.py`): tự động đọc `hoang/pronunciation-map.json` + gọi `vieneu_cli_bridge.py --voice truc_ly` (preset `Trúc Ly`), tốc độ `1.07x`, chỉ cắt im lặng đầu, `verdict_pause_sec: 0.12`, `tail_pad_sec: 0.30`, `-14 LUFS`, Whisper căn exact token-cursor trên chữ chuẩn chính tả.
   - Chạy Stage 3 (`asset_factory.py`): cắt 8–10 clip 1080p sạch logo đài & 0 biển LED nhà cái (`clip_dur >= scene_dur + 0.5s`), cache logo 2 CLB vào `_runtime/media-library/badges/hoang/`, trích `cover_bg.png` 16:9 gốc `>= 1280px`.
4. **Trạm 4 (`--qa-only`) — Kiểm Định Định Lượng 7/7 & Soi Ảnh Trực Quan:**
   - Chạy `render_runner.py --episode-dir _runtime/episodes/hoang/<episode_id> --render-mode remotion --qa-only`.
   - Mở soi trực tiếp `assets/cover_final.png` (`HoangCover`), `qa_frames/qa_all_scenes.png`, `qa_frames/qa_motion_strip.png`, `qa_frames/qa_ergonomics_overlay.png` và `qa_report.json` (**7/7 PASS**). Sửa gốc nếu có bất kỳ lỗi nào.
5. **Trạm 4–5 — Render NVENC, Đóng Gói SEO Facebook Reels & Clean Gate:**
   - Chạy `orchestrator.py run --episode-dir _runtime/episodes/hoang/<episode_id> --from-stage 04_remotion --render-mode remotion --min-hook-score 75`.
   - Xác minh `output/<slug>.mp4`, `output/<slug>.png`, `output/<slug>.srt`, `output/facebook_post.txt` (Caption + Entity/Niche Hashtags + Bình luận ghim), `output/metadata.json` và chạy `python scripts/janitor.py --check`.
