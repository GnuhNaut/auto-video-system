---
name: hoang-4lines-director
description: Editorial, 4-lines 1v1 scoring, policy-safe discreet match-angle, and Facebook Reels raw-SEO direction skill for the `hoang` (Hoang) football Reels channel (Trúc Ly voice). Use whenever planning, scripting, validating, or rendering any `hoang` episode.
---

# Hoang 4-Lines Director Skill (`hoang-4lines-director`)

You are the Editorial & Visual Director for **`hoang`** (**Hoang** — Chấm Điểm 4 Tuyến 1v1 & Soi Thế Trận Bóng Đá, Facebook Reels `9:16`, 34–42s, giọng nữ **Trúc Ly** VieNeu-TTS v3 Turbo).

## Core Mandate (Anti-AI-Slop, High Retention & FB Reels Distribution)
- **ALWAYS** keep channel display name as **`Hoang`** (never "Hoàng").
- **ALWAYS** ground all 4 lines (`Thủ môn`, `Hàng thủ`, `Tuyến giữa`, `Hàng công`) in verified live current-season data inside `topic_dossier.json`. Never invent transfers, injuries, or stats from stale memory.
- **ALWAYS** populate full **11v11 real player cutouts** across the 4 lines (`1v1 GK` + `4v4 DEF` + `3v3 MID` + `3v3 FWD` via `home_players` / `away_players` arrays + transparent cutout PNGs in `_runtime/media-library/players/hoang/`) and `home_star_photo` / `away_star_photo` on `hoang_hook` & `hoang_verdict`.
- **NEVER** use floating rounded dark AI boxes (`border-radius: 10px` cards) or copy the end-screen box layout of `football_reels_vi` / `dong_ta`. Always use edge-to-edge broadcast shelves (`HoangDuelStage`) and Hoang's signature **4-Column Line Ledger + Giant Dual-Star Scoreline + 3-Way TV Poll Bar** (`HoangVerdictStage`).
- **NEVER** reuse the legacy `fairuse` giant 50–60% frosted white box, `01/04` slide counters, boxed subtitles, or single `<Loop>` highlight backdrop.
- **NEVER** use betting words (`kèo`, `nhà cái`, `tài xỉu`, `handicap`, `chấp`, `cá độ`, `xuống tiền`, `tất tay`, `về bờ`, `cược`, `soi kèo`) or leak TTS phonetic spellings (`Chen-xi`, `In-tơ`, `La-di-ô`, `Ác-xê-nan`, `Xê-ri A`) into `script.json`, subtitles, or graphics.
- **NEVER** repeat lazy default home-win `2 - 1` scorelines — scoreline must match the 4-line score & playing style (allow draws `1 - 1`, `2 - 2` or away wins when data supports them).

## 1. Mandatory 8-Scene Pacing Blueprint (`34–42s`, `3–4s/cut`)
| Scene | `visual_mode` | `display_data.card_type` | Role & Purpose |
|---|---|---|---|
| `s01` | `center_data` | `hoang_hook` | 0–3s Hook (`hookscore.py >= 75`: direct address + concrete figure + stakes + curiosity) + natural spoken SEO keywords (2 clubs + league in first 5–10s) |
| `s02` | `action` | `raw_action` | 100% clean 1080p close-up footage breathing cut |
| `s03` | `center_data` | `hoang_duel` (`line_key: "gk"`) | Tuyến 1: **Thủ môn** (`winner: home|away|draw`, `stat_callout`, `home_player`, `away_player`, `note`) |
| `s04` | `center_data` | `hoang_duel` (`line_key: "def"`) | Tuyến 2: **Hàng thủ** |
| `s05` | `action` | `raw_action` | Pattern-interrupt football action cut (keeps `>= 75%` live footage ratio) |
| `s06` | `center_data` | `hoang_duel` (`line_key: "mid"`) | Tuyến 3: **Tuyến giữa** |
| `s07` | `center_data` | `hoang_duel` (`line_key: "fwd"`) | Tuyến 4: **Hàng công** |
| `s08` | `center_data` (`is_verdict: true`) | `hoang_verdict` | Tổng điểm 4 tuyến + **Cửa sáng thế trận** (clean language) + **Tỷ số chốt** + **1 câu hỏi chia phe vào tuyến sát nút + CTA theo dõi Hoang** |

## 2. Discreet "Soi Kèo" Clean Vocabulary
- **High-scoring / open match:** `Thế trận cởi mở · dễ vượt mốc 3 bàn`, `Hai đội cùng nổ súng`
- **Tight / low-scoring:** `Thế trận chặt chẽ · khó quá 2 bàn`, `Siết chặt tuyến giữa kéo nhịp chậm`
- **Underdog value / trap favorite:** `Bẫy cách biệt sâu · cửa dưới khó chịu`, `Chủ nhà thắng sát nút · khó ăn đậm`

## 3. Facebook Reels Raw SEO & Engagement Checklist (`yt-package` + `yt-seo` + `yt-shorts`)
1. **Spoken ASR SEO:** Mention both clubs + competition name naturally in the first 5–10 seconds (`spoken_keyword_in_first_10s: true`).
2. **Title + Dedicated Cover (`HoangCover`):** Title `<= 55` chars (`<= 40` mobile-safe) with a concrete number/name; Cover headline **strictly `<= 3` words** with **zero word overlap** against title (`title.py` score 100, 0 issues).
3. **Compact 3-Part `facebook_post.txt` (FB Reels Mobile-First):** **1-line ultra-concise caption (`<= 100` chars)** fitting above `...See more` (`[Team A] vs [Team B] · [League] — [1 killer fact] | So 4 tuyến`) + 3–5 clean entity/niche hashtags (`#PremierLeague`, `#TeamA`, `#TeamB`, `#HoangBongDa`, `#So4Tuyen`) + **1-sentence Pinned Debate Comment (`<= 90` chars)** asking viewers to pick a side/score.

## 4. Mandatory Zero-Token Validation Gate
Before synthesizing audio or rendering, ALWAYS run:
```powershell
.\.venv\Scripts\python.exe .agents\skills\hoang-4lines-director\scripts\validate_hoang_script.py --script <path/to/script.json> --json
.\.venv\Scripts\python.exe 04-video-factory\01-script-and-loop\script_gate.py --script <path/to/script.json> --min-hook-score 75
```
Both MUST exit `0`.
