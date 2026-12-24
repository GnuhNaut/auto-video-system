# 04 — Quantitative Deterministic QA Gate (`04-critic-rubric.md`)

**Cấm tuyệt đối tự chấm điểm cảm tính (như 8/10 hay 9/10) để cho qua lỗi.** Mọi tiêu chuẩn chất lượng của hệ thống đa kênh (`9:16` & `16:9`, `vi` & `en`) được khóa cứng bằng mã kiểm định định lượng nhị phân (`PASS` / `FAIL`) tại `04-video-factory/04-remotion-compositor/qa_validator.py` và chạy **FAIL-FAST** ngay trước bước render MP4 NVENC.

## 7 Cổng kiểm định định lượng bắt buộc (`qa_report.json`)

| # | Tên cổng | Tiêu chuẩn định lượng PASS (Nhị phân) | Áp dụng |
| --- | --- | --- | --- |
| 1 | `check_audio_integrity` | `actual_audio_duration >= last_word_end + 0.20s`, năng lượng RMS trong `0.4s` trước vùng pad `> -45 dBFS` (không cụt từ cuối), `-15.5 <= integrated_lufs <= -13.0` | Mọi kênh |
| 2 | `check_exact_sync` | `abs(scene_end_last - audio_dur) <= 0.15s`; mỗi cảnh khớp chính xác mốc từ đầu/cuối của `alignment.json` với sai lệch `<= 0.08s` (Exact Token-Cursor Sync) | Mọi kênh |
| 3 | `check_subtitle_hygiene` | `0` nhịp phụ đề gộp 2 câu cách nhau bởi `. ? !` trên cùng 1 dòng; `0` lỗi chính tả so với toàn văn `script.json` | Mọi kênh |
| 4 | `check_footage_integrity` | Mọi `assets/<scene_id>.mp4` có `clip_dur >= scene_dur + 0.5s`, đúng độ phân giải chuẩn (`1080×1920` cho `9:16` hoặc `1920×1080` cho `16:9`), và `ad_or_cut_detected == False` | Mọi kênh có footage |
| 5 | `check_cover_sharpness` | `assets/cover_bg.png` có chiều rộng gốc `>= 1080px` (16:9/nguyên nét, cấm cắt dọc rồi kéo giãn) và `cover_final.png` có SHA-256 khác mọi ảnh trong `qa_frames/` | Mọi kênh có Cover |
| 6 | `check_layout_ergonomics` | Trên `9:16`: khối `center_data` nằm trọn trong vùng vàng `[34%, 60%]`, không giao cắt vùng phụ đề `[75%, 85%]` và không tràn vùng cấm nút Reels; trên `16:9`: tuân thủ khung an toàn `16:9` | Mọi kênh |
| 7 | `check_clean_package` | `0` từ cấm chính sách; `0` tiếng Anh kỹ thuật / mã hex / chuỗi `channel_id` thô lọt lên khung hình, phụ đề hay `facebook_post.txt` | Mọi kênh |

## 3 Ảnh kiểm chứng trực quan bắt buộc (`qa_frames/`)
Ngoài 4 ảnh QA tiêu chuẩn (`qa_00_start.png` .. `qa_03_end.png`), `qa_validator.py` bắt buộc sinh thêm:
1. `qa_frames/qa_all_scenes.png`: Lưới `100%` số cảnh × 3 mốc (`15%`, `50%`, `85%`) có nhãn `s01..sNN` để phát hiện ngay quảng cáo, sai màu áo đội hoặc cảnh mờ.
2. `qa_frames/qa_motion_strip.png`: 5 frame liên tiếp (`+0, +5, +10, +15, +20`) của cảnh `center_data` đầu tiên để kiểm chứng motion graphic hoạt động thật.
3. `qa_frames/qa_ergonomics_overlay.png`: 2 cảnh `center_data` (bao gồm cảnh chốt tỷ số) vẽ đè khung vùng vàng `[34%–60%]` và vùng cấm UI Reels/Shorts.

**Nguyên tắc khóa cứng:** Nếu bất kỳ cổng nào trong 7 cổng trả về `FAIL` hoặc ảnh kiểm chứng còn dính lỗi thị giác, pipeline **phải dừng ngay trước Trạm 5 NVENC**, tự sửa gốc và chạy kiểm định lại cho đến khi đạt `7/7 PASS`.
