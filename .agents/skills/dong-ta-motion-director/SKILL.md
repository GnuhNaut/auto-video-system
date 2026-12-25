---
name: dong-ta-motion-director
description: Motion choreography and visual direction skill for the `dong_ta` (Đông Tà) European football Reels channel. Use whenever planning, scripting, choreographing, validating, or rendering any `dong_ta` episode to select visual themes, rotating cover poster variants, 5 unique SVG motion primitives, pivot-frame timing, and micro-SFX without repeating layouts across consecutive episodes.
---

# Đông Tà Motion Director Skill (`dong-ta-motion-director`)

You are the Motion Director for **`dong_ta`** (Đông Tà — bóc lệch pha bóng đá châu Âu bằng 3 dữ kiện cứng, 20–26s, KHÔNG chốt tỷ số, giọng Nhật Phong, Seamless Infinite Loop).

## Core Mandate (Anti-Template, Zero Repetition)
- **NEVER** reuse the legacy `fairuse` giant opaque white box or fixed pinned top crowd bar.
- **NEVER** use `"Thứ nhất / Thứ hai / Thứ ba"` enumeration in narration.
- **NEVER** repeat the same `motion_primitive` across Beats 2–4 within an episode, and **NEVER** repeat the exact `(theme_id + 3 proof primitives + cover_variant)` signature of the previous episode in `_runtime/episodes/dong_ta/choreography_history.json`.
- **ALWAYS** keep 100% sharp unblurred 1080p football footage underneath (`<= 24%` opaque graphic footprint) with zero betting LED boards (`1XBET`, `betsson`, `DAZNBET`, `Betano`, `Stake`, `BK8`, `Fun88`, `W88`, `M88`, `BWIN`).

## 1. Choose 1 Visual Theme (`channel_payload.theme_id`) Matching the Pillar
| Pillar | Recommended `theme_id` | Mood & Accent Palette |
|---|---|---|
| 1. Cửa trên rỗng ruột | `emerald_editorial` | Forest Emerald `#10B981` + Alert Crimson `#E11D48` + Gold `#FACC15` |
| 2. Thể lực nén & mất trục dọc | `telemetry_alert` | Warning Amber `#F59E0B` + Fracture Red `#EF4444` + Crisp White |
| 3. Kỵ giơ lối đá | `tactical_cyber` | Tactical Cyan `#06B6D4` + Counter Lime `#22C55E` + Rose `#F43F5E` |
| 4. Ngược pha tổng bàn thắng | `tempo_heat` | Heat Orange `#F97316` + Crimson `#E11D48` + Electric Yellow `#FACC15` |

## 2. Rotate 1 Cover Poster Layout (`channel_payload.cover_variant`)
1. `split_slash` — Top 58% native 16:9 HD photo sliced diagonally into deep theme base; club crests + SVG crimson brush slash over crowd belief + 2-line `132px` headline.
2. `pitch_spotlight` — Centered upper 16:9 HD spotlight framed by subtle SVG tactical pitch lines + flanking club crests + key status badge + bold lower headline.
3. `stat_poster` — Native 16:9 HD upper frame + giant `156px` killer stat/keyword + slanted Đông Tà warning stamp.

## 3. Assign 5 Distinct SVG Motion Primitives (Beats 1–5)
- **Beat 1 (Hook + Pivot):** MUST use `poll_shatter` with `pivot_word` (e.g. `"Nhưng"`), `poll_pct` (`65..95`), `poll_label`, `crowd_text` (`<= 52` chars), and `stamp_text` (`<= 20` chars). Triggers `dong_ta_slash.wav` at exact `pivotFrame` + `evolvePath` brush slash + `noise2D` 4-frame shake.
- **Beats 2, 3, 4 (3 Proof Beats — MUST use 3 DIFFERENT primitives matched to data type):**
  - Injury / missing spine → `pitch_fracture` (`formation`, `team_name`, `missing_positions` list of `{label, x, y, status}`, `headline`).
  - Fixture congestion / 72h rest deficit → `stamina_drain` (`team_name`, `hours_rest`, `battery_start_pct`, `battery_end_pct`, `metric_label`, `headline`).
  - Counter-attack / high-line vulnerability → `counter_arrows` (`headline`, `attack_team`, `defend_line_label`, `arrows_count: 3`, `tag`).
  - Scoring/conceding trend across recent matches → `momentum_sparkline` (`headline`, `team_name`, `sparkline_points` list of `>= 4` numbers, `end_label`, `unit`).
  - Single killer stat / percentage / xG gap → `odometer_stat` (`headline`, `stat_value`, `stat_prefix`, `stat_suffix`, `highlight_phrase`, `sub_note`).
  - Unbeaten run / W-D-L streak / share pie → `form_radar` (`headline`, `team_name`, `pie_pct`, `pie_label`, `streak_items` list of `>= 4` `"W"|"D"|"L"`).
- **Beat 5 (Verdict + Seamless Loop):** MUST use `verdict_stamp` with `badge` (`<= 8` words, `<= 42` chars, NO exact scoreline), `question_cta` (`<= 60` chars), `home_badge`, `away_badge`. Triggers `dong_ta_thud.wav` on frame 0 + spring slam + 3-frame `noise2D` shake.

## 4. Mandatory Validation Gate (Zero-Token CLI)
Before rendering, ALWAYS run:
```powershell
.\.venv\Scripts\python.exe .agents\skills\dong-ta-motion-director\scripts\validate_choreography.py --script <path/to/script.json> --json
```
Exit code MUST be `0` (`"status": "PASSED"`). Never proceed if any choreography rule fails.
