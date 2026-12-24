# LAUNCH CHECKLIST — `football_reels_vi` (KÊNH CÓ SẴN (--existing))

- **Ngôn ngữ:** `vi` (`active_engine`: `vieneu-tts`)
- **Tỷ lệ khung hình:** `9:16`
- **Thư mục cấu hình:** `01-skills-and-governance/channels/football_reels_vi/`

## Quy trình cắm kênh có sẵn (Khám bệnh trước — Sản xuất sau)
1. [ ] **Khám bệnh Audience Retention:** Xuất CSV Audience Retention từ YouTube Studio của 3 video gần nhất và chạy:
   ```powershell
   python 05-channel-ops-and-feedback/retention-feedback/run_retention_audit.py --csv <retention.csv> --episode-id football_reels_vi_baseline
   ```
2. [ ] **Khóa văn phong (`voice.md`):** Trích transcript 3 video đạt hiệu suất tốt nhất trên kênh để điền chuẩn vào `01-skills-and-governance/channels/football_reels_vi/voice.md`.
3. [ ] **Khóa bản sắc (`brand-dna.json`):** Kích hoạt Art Director (`03-art-director.md`) rà soát bảng màu phẳng, cặp font và motif theo đúng quy tắc tuần tự (`Taste Skill` -> `Hallmark` -> `unslop`).
4. [ ] **Chống trùng footprint (`seo-template.json`):** Viết riêng khung mô tả & lời kêu gọi hành động cho `football_reels_vi`, không dùng chung boilerplate với kênh khác.
5. [ ] **Chạy thử tập đầu tiên xuyên 5 trạm** qua `03-local-bridge/pipeline-orchestrator/orchestrator.py` và duyệt 4 ảnh trong `qa_frames/` trước khi đăng.
