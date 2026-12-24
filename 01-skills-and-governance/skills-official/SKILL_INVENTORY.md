# SKILL INVENTORY — `01-skills-and-governance/skills-official/`

Tài liệu kiểm kê đầy đủ toàn bộ các bộ skill và công cụ CLI chính thức đang hoạt động trực tiếp trên đĩa trong `01-skills-and-governance/skills-official/`.

---

## 1. Kho đã clone: `youtube-agent-skill`

- **Repository URL:** `https://github.com/Jakeschincariol/youtube-agent-skill`
- **Local Path:** `01-skills-and-governance/skills-official/youtube-agent-skill`
- **Commit Hash:** `a2feb2104981a375ffd4f87ee04f4f5344ac43c6`
- **Plugin Name / Version / License:** `youtube-agent` / `1.0.0` / `MIT` (theo `.claude-plugin/plugin.json`)
- **Lưu ý nguyên bản:** Không có tính năng tự đăng tải (publish). Mọi skill đều kết thúc bằng khối nội dung để người dùng copy và câu hỏi `ship it, or change it?`.

### 1.1. Danh sách 11 Skill (`skills/yt-*/SKILL.md`)

| # | Tên Skill / Lệnh | File nguồn | Đầu vào thực tế | Đầu ra thực tế |
| --- | --- | --- | --- | --- |
| 1 | `yt-script` (`/yt-script`) | `skills/yt-script/SKILL.md` | Ý tưởng video thô, hồ sơ giọng nói `~/.claude/youtube/voice.md` (hoặc 3 video mẫu của creator), bảng 21 công thức `skills/yt-script/hooks.json` | 2 hook tốt nhất kèm bảng điểm từ `hookscore.py`, kịch bản lời nói theo từng beat có đánh dấu `[ON SCREEN: ...]`, ước lượng thời lượng (150 từ/phút), tên công thức hook được chọn và lý do phù hợp |
| 2 | `yt-package` (`/yt-package`) | `skills/yt-package/SKILL.md` | Ý tưởng/tiêu đề video hiện có, text thumbnail dự kiến, `~/.claude/youtube/voice.md` | Top 3 tiêu đề (chọn từ 10 ứng viên đã chấm qua `title.py`) kèm điểm số và lỗi cụ thể; brief thumbnail cho phương án thắng (biểu cảm, khung hình, tối đa 3 chữ, độ tương phản nền) |
| 3 | `yt-edit` (`/yt-edit`) | `skills/yt-edit/SKILL.md` | Bản ghi transcript có mốc thời gian (`.srt`, `.vtt`, hoặc Whisper `.json`) | Danh sách quyết định cắt dựng (EDL) từ `deadair.py` gồm `DEAD`, `FILLER`, `REPEAT` kèm timecode, tổng thời lượng cắt và thời lượng sau cắt (không chạm trực tiếp file media) |
| 4 | `yt-comment` (`/yt-comment`) | `skills/yt-comment/SKILL.md` | Danh sách/luồng bình luận người dùng dán vào, `~/.claude/youtube/voice.md` | Phân loại bình luận vào 4 nhóm (`Questions`, `Corrections`, `Praise`, `Bait`) kèm số lượng từng nhóm, bản nháp phản hồi dưới 30 từ theo giọng creator, và chỉ định đúng 1 bình luận nên ghim kèm lý do |
| 5 | `yt-plan` (`/yt-plan`) | `skills/yt-plan/SKILL.md` | Số giờ thực tế mỗi tuần, danh sách nội dung đang làm dở, ngày đăng tốt nhất từ analytics kênh, `~/.claude/youtube/voice.md` | Bảng kế hoạch tuần (1 video anchor + 1 video chi phí thấp + 3 Shorts cắt từ anchor): ngày, định dạng, tiêu đề nháp, lời hứa 1 câu, tài nguyên đã có; kèm tổng số giờ ước tính và mục ưu tiên bỏ trước nếu vỡ lịch |
| 6 | `yt-viral` (`/yt-viral`) | `skills/yt-viral/SKILL.md` | File JSON danh sách video thu thập công khai (`channel`, `title`, `views`, `url`, `duration`; tối thiểu 4 video/kênh) | Top 5 video outlier (tính theo bội số so với median của chính kênh đó qua `swipe.py`), công thức tiêu đề khớp với `hooks.json`, 1 điểm chung về cấu trúc và đề xuất chủ đề creator có thể làm ngay trong tuần |
| 7 | `yt-retention` (`/yt-retention`) | `skills/yt-retention/SKILL.md` | File CSV Audience Retention xuất từ YouTube Studio, tùy chọn `--duration` và transcript `.srt`/`.vtt`/`.json` | Báo cáo 3 nhóm vấn đề (`HOOK LEAK`, `CLIFFS`, `SLIDE`) từ `retention.py`; chỉ ra 1 lỗ hổng lớn nhất kèm đúng 1 hành động sửa (hoặc chuyển sang `/yt-package` nếu retention ổn) |
| 8 | `yt-shorts` (`/yt-shorts`) | `skills/yt-shorts/SKILL.md` | Transcript video dài | Top 5 ứng viên Shorts (độ dài 20–55s, tự đủ nghĩa) kèm timecode và câu mở đầu; với mỗi Short: câu mở đầu mới đã chấm qua `hookscore.py`, text trên màn hình 2 giây đầu (khác lời thoại), điểm nối loop (loop point), ghi chú crop khung dọc 9:16 từ 16:9 |
| 9 | `yt-seo` (`/yt-seo`) | `skills/yt-seo/SKILL.md` | Nội dung/chủ đề video, chapters (nếu có), `~/.claude/youtube/voice.md` | Mô tả video (tối ưu 2 dòng đầu hiển thị trước `...more`, link tài nguyên, chapters, phần mô tả chi tiết), tối đa ~15 tag phân biệt ngữ nghĩa, và 3 truy vấn tìm kiếm mục tiêu (query test) |
| 10 | `yt-chapters` (`/yt-chapters`) | `skills/yt-chapters/SKILL.md` | Transcript có mốc thời gian (`.srt`, `.vtt`, hoặc Whisper `.json`) | Danh sách chapters hợp lệ theo luật YouTube (bắt đầu `00:00`, ít nhất 3 mục, mỗi mục >= 10s) từ `chapters.py` đã viết lại tiêu đề từng mục (3–5 từ theo giọng creator) |
| 11 | `yt-audit` (`/yt-audit`) | `skills/yt-audit/SKILL.md` | Kênh YouTube (10 tiêu đề gần nhất, thumbnail ở kích thước feed, transcript 15s đầu của 3 video gần nhất, nhịp đăng, retention CSV nếu có), `~/.claude/youtube/voice.md` | Đúng 1 vấn đề lớn nhất cần sửa ngay trong tuần, 3 điểm cụ thể đang làm tốt để giữ nguyên, và danh sách việc CHƯA nên làm lúc này kèm lý do |

### 1.2. Danh sách 6 công cụ Python CLI (Standard Library, không phụ thuộc ngoài)

| # | Tên Tool | File nguồn | Đầu vào (CLI / File) | Đầu ra thực tế |
| --- | --- | --- | --- | --- |
| 1 | `hookscore.py` | `skills/yt-script/hookscore.py` | `--hook "<chuỗi>"` hoặc `<file_hooks.txt>` (mỗi dòng 1 hook); tùy chọn `--json`; tự đọc `skills/yt-script/hooks.json` | Chấm điểm 5 tiêu chí (`SPECIFICITY`, `ADDRESS`, `STAKES`, `CURIOSITY`, `BREVITY`, thang 0–100), tính `verdict` (60% trung bình + 40% tiêu chí thấp nhất), phân hạng (`STRONG` >= 72, `WORKABLE` >= 55, `WEAK` < 55), phân loại theo 21 công thức trong `hooks.json` và gợi ý sửa tiêu chí yếu nhất (text hoặc JSON) |
| 2 | `title.py` | `skills/yt-package/title.py` | `--title "<tiêu đề>"` hoặc `<titles.txt>` (mỗi dòng 1 tiêu đề); tùy chọn `--thumb "<chữ thumbnail>"`, `--json` | Báo cáo độ dài ký tự (ngưỡng mobile 40, desktop 60, giới hạn cứng 100), kiểm tra viết hoa toàn bộ (>2 từ), từ mơ hồ, sự có mặt của con số, front-load 3 từ đầu, kiểm tra trùng từ giữa title & thumbnail và độ dài chữ thumbnail (>4 từ); xuất `score` (0–100), danh sách `issues` và `good` (text hoặc JSON) |
| 3 | `deadair.py` | `skills/yt-edit/deadair.py` | `<transcript.srt\|.vtt\|.json>`; tùy chọn `--floor <giây>` (mặc định `0.45`), `--json` | Danh sách `cuts` gồm `DEAD` (khoảng lặng dài hơn floor, chừa `floor/2` mỗi đầu), `FILLER` (câu chỉ chứa từ đệm), `REPEAT` (câu nói lặp mở đầu); kèm `duration`, `removed`, `out` và phần trăm rút ngắn (text hoặc JSON) |
| 4 | `chapters.py` | `skills/yt-chapters/chapters.py` | `<transcript.srt\|.vtt\|.json>`; tùy chọn `--target <số chapter>` (mặc định `7`), `--json` | Phát hiện ranh giới section dựa trên độ dài khoảng lặng + độ dịch chuyển từ vựng; xuất danh sách chapters (`start`, `label` dạng `m:ss`/`h:mm:ss`, `draft_title`, `seconds`) và cờ kiểm định hợp lệ YouTube (`valid`: >= 3 mục, bắt đầu `00:00`, mỗi mục >= 10s) |
| 5 | `retention.py` | `skills/yt-retention/retention.py` | `<retention.csv>`; tùy chọn `--duration <giây>`, `--transcript <file.srt\|.vtt\|.json>`, `--json` | Phân tích và xuất `hook_leak` (mất mát trong 30s đầu hoặc 10% đầu; phân loại `healthy`/`leaking`/`severe`), tối đa 5 `cliffs` (mức rơi > 0.8%, kèm đoạn lời thoại tại mốc đó nếu có `--transcript`), và `slide_per_unit` (tốc độ tụt đều ở phần giữa) |
| 6 | `swipe.py` | `skills/yt-viral/swipe.py` | `<collected.json>` (mảng object hoặc `{"videos": [...]}` gồm `channel`, `title`, `views`, `url`, `duration`); tùy chọn `--min <bội số>` (mặc định `1.5`), `--json`; tự đọc `skills/yt-script/hooks.json` | Tính median lượt xem của từng kênh (bỏ qua kênh có < 4 video vào `skipped_thin_channels`), lọc và xếp hạng `outliers` theo bội số `multiple = views / median`, gán nhãn công thức tiêu đề từ `hooks.json` và thống kê tần suất công thức |

### 1.3. File dữ liệu & mẫu đi kèm trong `youtube-agent-skill`

- `skills/yt-script/hooks.json`: Chứa `rules` (5 quy tắc hook) và danh sách chính xác **21 công thức hook** (`the-statistic`, `someone-elses-result`, `the-mistake`, `contrarian-flip`, `the-reveal`, `the-superlative`, `the-clock`, `i-tried-it`, `the-question`, `the-before-after`, `the-teardown`, `the-stack`, `the-warning`, `the-list`, `the-receipt`, `the-insider`, `the-impossible`, `the-comparison`, `the-origin`, `the-deadline`, `the-direct-address`).
- `templates/voice.md`: Mẫu hồ sơ giọng nói creator (6 mục: `Who I am talking to`, `How I actually talk`, `Words I never use`, `Words I do use`, `What I will not claim`, `My format`).

---

## 2. Bộ quy chuẩn thiết kế thị giác & chống AI Slop: `visual-standards`

- **Local Path:** `01-skills-and-governance/skills-official/visual-standards/`
- **Trạng thái:** `ACTIVE` (được Git theo dõi trực tiếp, thực thi bắt buộc cho vai trò `Art Director` và cổng `validate_production_qa`).

| # | Tên quy chuẩn | Vai trò sử dụng | Trạng thái | Đường dẫn thực tế trên đĩa | Nội dung kiểm soát cốt lõi |
| --- | --- | --- | --- | --- | --- |
| 1 | `Taste Layout` | Art Director (`03-art-director.md`) | `ACTIVE` | `01-skills-and-governance/skills-official/visual-standards/01-taste-layout.md` | Chủ thể/footage thật chiếm `>= 75%` khung hình (zoom `1.24x` dịch tâm bỏ `6%` mép trên); overlay số liệu `<= 22%` chiều cao; bắt buộc có Composition ảnh bìa chuyên biệt (cấm copy frame có phụ đề/số cảnh) |
| 2 | `Hallmark Brand` | Art Director (`03-art-director.md`) | `ACTIVE` | `01-skills-and-governance/skills-official/visual-standards/02-hallmark-brand.md` | Hệ màu bán trong suốt/phẳng có chủ đích (`rgba(10,14,20,0.72)` + `blur(6px)`), font `.ttf` tiếng Việt cục bộ, nhịp cắt `3–4s/cảnh` (10–12 cảnh cho `9:16`), vùng an toàn Reels (`top >= 175px`, `bottom >= 340px`, `right >= 140px`) |
| 3 | `Unslop QA` | Art Director (`03-art-director.md`) | `ACTIVE` | `01-skills-and-governance/skills-official/visual-standards/03-unslop-qa.md` | Cấm hộp đen lớn che màn hình; cấm thanh đếm cảnh `01/06` cố định; cấm hộp phụ đề lệch trái (bắt buộc căn giữa không hộp nền, viền đen dày + bóng đổ); cấm lộ `channel_id`, `visual_cue`, mã hex, tiếng Anh kỹ thuật |
| 4 | `Quantitative QA Gate` | Art Director & QA Auditor (`qa_validator.py`) | `ACTIVE` | `01-skills-and-governance/skills-official/visual-standards/04-critic-rubric.md` | Thay chấm điểm cảm tính bằng 7 cổng kiểm định nhị phân PASS/FAIL bằng code (`qa_validator.py` -> `qa_report.json`) + 3 ảnh kiểm chứng (`qa_all_scenes.png`, `qa_motion_strip.png`, `qa_ergonomics_overlay.png`), FAIL-FAST trước khi render NVENC |
