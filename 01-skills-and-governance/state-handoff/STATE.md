# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-25 (**Hoàn tất `dong_ta` Dynamic SVG Motion Graphic Engine, 4 Visual Themes, 8 Motion Primitives, Micro-SFX Choreography, Native Skill `dong-ta-motion-director` & Tập trình diễn `ep_newcastle_mancity_v1`**)

## 1. Đã xong
- **Thư viện Motion Remotion, Tài sản cục bộ & Native Agent Skills:**
  - Cài khớp version `4.0.551`: `@remotion/paths`, `@remotion/shapes`, `@remotion/noise` trong `remotion-app/`.
  - Tách 100% tài sản khỏi `fairuse` sang `_runtime/media-library/{branding/dong_ta, bgm, badges/dong_ta, sfx}/` (gồm `dong_ta_avatar.jpg`, `dong_ta_sports_bgm.wav`, logo CLB `inter_milan`, `lazio`, `chelsea`, `aston_villa`, `newcastle_united`, `man_city`, và 4 micro-SFX sạch `dong_ta_{whoosh,slash,tick,thud}.wav`).
  - Ban hành Native Skill `.agents/skills/dong-ta-motion-director/` (`SKILL.md` + `scripts/validate_choreography.py`), `.agents/rules/dong-ta.md` (Glob-scoped), và `.agents/workflows/produce-dong-ta.md` (`/produce-dong-ta`).
  - Tách ranh giới 4 dòng đầu trong `football_reels_vi/voice.md` (chấm dứt trùng lặp mô-típ `"Số đông nghĩ..."`).
- **Hồ sơ kênh `dong_ta` & Nâng cấp lõi đa kênh (0 Regression cho `football_reels_vi`):**
  - Tạo đủ bộ cấu hình tại `01-skills-and-governance/channels/dong_ta/` (`channel.json`, `brand-dna.json`, `voice-config.json` trỏ giọng `Nhật Phong - Nam - Miền Bắc.wav`, `audio-profile.json`, `pronunciation-map.json`, `voice.md`, `seo-template.json`, `dossier-template.json`, `DESIGN_DOSSIER.md`).
  - Nâng cấp `models.py` (`channel_payload`), `script_gate.py` (`allow_loop_bridge_ending`, `hard_text_limits` FAIL cứng, cấm `"Thứ nhất/hai/ba"`, cấm lộ phiên âm TTS, gọi `validate_choreography.py`), `audio_processor.py` (`segment_mode: "per_scene"` bỏ `areverse`, tính `pivot_sec`, trộn frame-synced micro-SFX), `aligner.py` (+6 cụm từ ghép khóa phụ đề), `timeline_builder.py`, `render_runner.py` (`/branding/`, `DongTaCover`, `pivotFrame`, `qa_motion_strip` tại `pivotFrame`), `qa_validator.py` (cấu hình safe zone theo kênh & `forbid_betting_led_ads`), `packager.py`.
- **Thư viện Motion Graphic SVG `< 200 dòng/file` (`src/templates/dong_ta/`):**
  - `themes.ts` (113 dòng — 4 themes `emerald_editorial`, `telemetry_alert`, `tactical_cyber`, `tempo_heat`), `MotionPrimitivesA.tsx` (193 dòng — `poll_shatter`, `pitch_fracture`, `stamina_drain`, `counter_arrows` kèm đầu mũi tên SVG), `MotionPrimitivesB.tsx` (185 dòng — `momentum_sparkline`, `odometer_stat` hỗ trợ số thập phân, `form_radar`, `verdict_stamp`), `DongTaMain.tsx` (159 dòng — full-bleed 1080p nét không mờ, 0 `<Loop>`, micro-header `178px`, kinetic karaoke `345px` 3–5 từ/nhịp, 6-frame seamless loop), `DongTaCover.tsx` (199 dòng — 3 biến thể `split_slash`, `pitch_spotlight`, `stat_poster`).
- **Tập trình diễn `ep_newcastle_mancity_v1` (Newcastle United vs Manchester City — Boxing Day, St James' Park):**
  - `theme_id: "tactical_cyber"`, `cover_variant: "split_slash"`, `pivot_sec: 3.56s` (`pivotFrame: 107`), 5 primitives: `poll_shatter`, `counter_arrows`, `odometer_stat`, `momentum_sparkline`, `verdict_stamp`.
  - Giọng **Nhật Phong** thật (`26.391s`, `-14.04 LUFS`, `tail_margin=0.531s`), 5 clip 1080p St James' Park sạch 0 biển LED nhà cái, `cover_bg.png` 1920×1080 Haaland sắc nét.
  - `qa_report.json` **7/7 PASSED**, đã ghi `choreography_history.json`, xuất thành phẩm `h264_nvenc` + `output/facebook_post.txt`.
- **Kiểm thử & Clean Gate:** `npx tsc --noEmit` exit `0`, `pytest -q` **61 passed** (cả `football_reels_vi` lẫn `test_dong_ta_channel.py`), `python scripts/janitor.py --check` **CLEAN GATE PASSED**.

## 2. Đang dừng ở đâu
- **Hoàn tất 100%** kiến trúc Dynamic SVG Motion Graphic Engine cho `dong_ta` cùng gói thành phẩm xuất bản `ep_newcastle_mancity_v1` tại `_runtime/episodes/dong_ta/ep_newcastle_mancity_v1/output/`.

## 3. Bước kế tiếp
- Đăng tải trực tiếp `newcastle-vs-man-city-bay-sach-luoi-boxing-day.mp4`, `newcastle-vs-man-city-bay-sach-luoi-boxing-day.png` và `facebook_post.txt`, hoặc sản xuất tập tiếp theo bằng `/produce-dong-ta` (tự động đổi Theme, Cover variant và bộ 3 proof primitives mới qua `choreography_history.json`).
