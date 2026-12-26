# Launch Checklist — `hoang` (Hoang — So Kè 4 Tuyến 1v1 · Giọng Trúc Ly)

- **Channel ID:** `hoang` | **Display Name:** `Hoang`
- **Format:** Facebook Reels `9:16` (`1080×1920`, `30 fps`, 34–42s, 8–10 fast cuts)
- **Voice:** VieNeu-TTS v3 Turbo preset **`Trúc Ly`** (`voice_id: "truc_ly"`, Nữ · Bắc · Phong cách tự nhiên)
- **Mandatory Compositions:** `AutoVideoMain` (`HoangMain`) + `HoangCover`
- **Badges folder:** `_runtime/media-library/badges/hoang/`
- **Script & Policy Gates:** `validate_hoang_script.py` + `script_gate.py --min-hook-score 75` (`hookscore.py` + `title.py` + 0 betting words + 0 TTS phonetic leaks)
- **Quantitative QA Gate:** `qa_validator.py` (7/7 PASS + 3 verification sheets + 0 betting LED boards required before NVENC finish)
- **Facebook Reels Raw SEO:** Spoken club/league keywords in first 5–10s + `output/facebook_post.txt` (Caption + Entity/Niche Hashtags + Pinned Debate Comment) + `.srt` + `-map_metadata -1`
