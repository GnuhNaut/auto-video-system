# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-24 (**Hoàn tất `v2.1` — Cross-Channel Production-Grade Engine, Deterministic 7-Gate QA Validator, Native-Sharp Poster Cover, Club Crests, Exact Token-Cursor Sync & Sports Pulse BGM**)

## 1. Đã xong
- **Cấu trúc đa kênh bền vững & Cổng kiểm định định lượng (`v2.1`):**
  - Cài `lucide-react` (`remotion-app/`) và `pillow` + `numpy` (`.venv`); tạo `audio-profile.json` theo từng kênh (`football_reels_vi`: `speech_rate: 1.07`, `trim_leading_silence_only: true`, `tail_pad_sec: 0.35`, `verdict_pause_sec: 0.14`, `bgm_mode: "sports_pulse"`, `bgm_base_db: -20.0`, `enable_sfx: false`).
  - Chuẩn hóa `_template/` (`audio-profile.json`, `pronunciation-map.json`, `dossier-template.json`), `scripts/init_channel.py` (hợp đồng 2 Composition `Main` + `Cover`), `_runtime/media-library/badges/<channel_id>/`, và thay chấm điểm cảm tính trong `04-critic-rubric.md` / `SKILL_INVENTORY.md` / `.antigravityrules` bằng cổng cứng `qa_validator.py` FAIL-FAST trước NVENC.
- **Trạm 0 Dossier 5 lớp & Hard Linter chống văn đọc báo (`models.py`, `script_gate.py`, `voice.md`):**
  - Nâng cấp `models.py` (`visual_mode`, `is_verdict`, `cover_data`, `dossier_path`) và đồng bộ 5 file `.schema.json`.
  - `script_gate.py` khóa cứng từ cấm chính sách (gồm `chấp`), chặn mở bài đọc giờ đầy đủ (`lúc \d{1,2}h\d{2} ngày ...`), chặn liệt kê điểm BXH > 2 đội liên tiếp, và chặn câu kết lửng tiếng Việt (`khi/vì/nên/nhưng/mà/để/nếu/bởi`).
- **Âm thanh có nhịp thể thao & Sync toán học 0.00s drift (`audio_processor.py`, `aligner.py`, `timeline_builder.py`):**
  - `pronunciation-map.json`: `Brenner -> Bơ-ren-nơ`; `audio_processor.py`: `atempo=1.07`, chỉ cắt im lặng đầu (`start_periods=1`, bỏ `stop_periods`), nối `apad=pad_dur=0.35`, tạo nhịp nghỉ `0.14s` trước cảnh `is_verdict: true`, tổng hợp BGM sạch `_runtime/media-library/bgm/sports_pulse_dark.wav` (112 BPM dark bass pulse + low-pass 2.5kHz hi-hat, `-20 dB`, 0 SFX).
  - `aligner.py` & `timeline_builder.py`: kiểm định cứng tail margin + pre-pad RMS, Exact Token-Cursor Scene Sync (`max_sync_drift_sec=0.0133s`, `end_drift_sec=0.0183s`), Punctuation-First Subtitle Chunker (bảo vệ `2.75` và `4-0`, 0 nhịp gộp 2 câu).
- **Lọc Footage sắc nét 1.0x, chống cắt quảng cáo & Logo CLB (`asset_factory.py`):**
  - Crop 9:16 chuẩn `scale=-2:1920:flags=lanczos,crop=1080:1920:(in_w-1080)/2:0,unsharp=5:5:0.55:3:3:0.0` (`-crf 18 -g 15`), cắt lát `>= max(scene_dur + 1.5, 6.0)s`, chạy `detect_internal_cuts` (`gt(scene,0.42)`), tạo bộ logo CLB SVG (`cahn.svg`, `bac_ninh.svg`, `nam_dinh.svg`, `vleague.svg`), và trích nền poster 16:9 gốc `assets/cover_bg.png` (`1920x1080`).
- **Motion Library Vùng Vàng (`BroadcastMotion.tsx`), `EditorialFootball.tsx` & Poster `FootballCover.tsx`:**
  - `EditorialFootball.tsx`: xóa `<Loop>` và mọi thẻ `top < 28%`; `<Sequence>` không overlap kèm micro-entrance 4 frame; luân phiên `action` toàn màn hình và `center_data` khóa cứng vùng vàng `[34%, 60%]` có Logo CLB thật (`versus_banner`, `stat_duel`, `trap_callout`, `score_verdict`); Karaoke căn giữa không hộp nền `56px` tại `bottom: 340px`.
  - `FootballCover.tsx`: ảnh 16:9 nguyên nét `1920x1080` nửa trên hòa mượt `#090D16` + 2 Logo CLB `96px` + Headline 2 dòng `144px` + thanh nghiêng đỏ `#E11D48` + dòng phụ `38px`.
- **Sản xuất trọn gói `ep_cahn_bacninh_v2` & Bộ kiểm thử v2.1:**
  - Đạt **7/7 cổng `qa_report.json` PASSED**, soi sạch 100% 9 hàng `qa_all_scenes.png` (0 quảng cáo, 0 sai đội, 0 lặp clip), `qa_motion_strip.png`, `qa_ergonomics_overlay.png` và `output/cahn-vs-bac-ninh-bay-cach-biet-o-hang-day.png`.
  - Thời lượng thực `35.715s` (`speech_rate=1.07`, `-14.03 LUFS`, `hook_score=83`).
  - `npx tsc --noEmit` exit `0`, `pytest -q` **56 passed**, `python scripts/janitor.py --check` **CLEAN GATE PASSED**.

## 2. Đang dừng ở đâu
- **Hoàn tất 100% phiên bản `v2.1`** với đầy đủ thành phẩm xuất bản tại `_runtime/episodes/football_reels_vi/ep_cahn_bacninh_v2/output/`.

## 3. Bước kế tiếp
- Đăng tải trực tiếp từ `output/facebook_post.txt`, `cahn-vs-bac-ninh-bay-cach-biet-o-hang-day.mp4` và `cahn-vs-bac-ninh-bay-cach-biet-o-hang-day.png`, hoặc khởi tạo kênh/tập mới bằng `scripts/init_channel.py` và `[Mode: Auto-Produce]`.
