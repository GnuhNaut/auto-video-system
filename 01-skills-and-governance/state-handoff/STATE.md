# STATE HANDOFF — `auto-video-system`

Cập nhật lần cuối: 2026-12-24 (**Hoàn tất Phiên 1 — Hạ tầng âm thanh thật & khởi tạo kênh `football_reels_vi`**)

## 1. Đã xong
- **Khung hệ thống `v1.0.1` (`2efde88`):** Hoàn tất Giai đoạn 1–4 + Hotfix `v1.0.1` (đã xác minh render Remotion thật).
- **Playbook `football_reels_vi` — Phiên 1 (`[Role: System Builder]`):**
  - Khởi tạo hồ sơ kênh có sẵn `football_reels_vi` (`vi`, `9:16`) tại `01-skills-and-governance/channels/football_reels_vi/` và `05-channel-ops-and-feedback/launch-kits/football_reels_vi/LAUNCH_CHECKLIST.md`.
  - Tạo 2 bridge CLI kết nối trực tiếp động cơ thật trên Python 3.11 hệ thống (CUDA RTX 3060, `vieneu==3.8.3`, `faster-whisper==1.2.1`, cache tại `E:\Cache\ai_models\hf`):
    - `04-video-factory/02-audio-and-sync/vieneu_cli_bridge.py` (giọng `hai_dang` -> `D:\Workspace\vieneu-studio\custom_voices\Hải Đăng.wav`).
    - `04-video-factory/02-audio-and-sync/whisper_cli_bridge.py` (`faster-whisper` `small` trên `cuda`).
  - Cấu hình `.env` (gitignored) tại gốc dự án cho `VIENEU_TTS_MODE=cli` và `WHISPER_ENGINE=cli`.
  - Cập nhật `01-skills-and-governance/channels/football_reels_vi/voice-config.json` (`voice_id: "hai_dang"`, `-14 LUFS`, `bgm_base_db: -21.0`, `enable_sfx: false`).
  - Chép nhạc nền `E:\Workspace\fairuse\data\bgm\ambient_pad.wav` sang `_runtime/media-library/bgm/ambient_pad.wav` (lưu ý: `E:\Workspace\fairuse\remotion-studio\public\` không có file font cục bộ `.ttf`/`.otf`/`.woff2`, `fairuse` nạp font qua `@remotion/google-fonts` cho Phiên 2 tham khảo).
  - Bổ sung cổng chặn `banned_words` chính sách bóng đá (và chuẩn hóa không dấu khi gọi `title.py` cho tiếng Việt) vào `04-video-factory/01-script-and-loop/script_gate.py` kèm unit test tại `04-video-factory/tests/test_script_gate.py`.
- **Kiểm thử & Clean Gate:**
  - `check_audio_engines.py`: `VieNeu-TTS` = **READY** (`cli`), `Whisper` = **READY** (`cli`), `Kokoro` = `MISSING` (chưa cần cho kênh `vi`).
  - `pytest` toàn dự án: **44/44 passed** (`12.94s`).
  - `python scripts/janitor.py --check`: **CLEAN GATE PASSED** (exit code `0`).

## 2. Đang dừng ở đâu
- **Phiên 1 (System Builder) đã hoàn tất 100%.** Chưa thiết kế lại giao diện (`brand-dna.json` / Remotion template) và chưa viết kịch bản trận CAHN vs Bắc Ninh.

## 3. Bước kế tiếp
- **Mở phiên chat mới sạch để chạy Phiên 2 (`[Role: Art Director]`):**
  - Thiết kế lại `01-skills-and-governance/channels/football_reels_vi/brand-dna.json` theo chuẩn *Editorial Sports Broadcast*.
  - Tạo `04-video-factory/04-remotion-compositor/remotion-app/src/templates/football_reels_vi/EditorialFootball.tsx` và đăng ký `football_reels_vi: EditorialFootball` vào `TEMPLATE_REGISTRY` trong `Root.tsx`.
- Sau đó tiếp tục **Phiên 3 (`[Role: Content Strategist]`)** và **Phiên 4 (`[Role: System Builder]`)**.
