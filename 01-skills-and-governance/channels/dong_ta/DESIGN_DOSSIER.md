# DESIGN DOSSIER — Kênh `dong_ta` (Đông Tà — Bóc Lệch Pha Bóng Đá Châu Âu)

- **Phiên bản thiết kế:** `v1.0` (Chuẩn tích hợp đa kênh vào `auto-video-system`, Zero Regression cho `football_reels_vi`)
- **Trạng thái:** Kiến trúc đã chốt sau kiểm toán thực tế mã nguồn & thành phẩm `Inter Milan vs Lazio` tại `E:\Workspace\fairuse`
- **Tài sản gốc đã xác minh tồn tại:**
  - Avatar thương hiệu: `E:\Workspace\fairuse\remotion-studio\public\dong_ta\brand\dong_ta_avatar.jpg` (`1024×1024`, 149 KB)
  - BGM thể thao gốc: `E:\Workspace\fairuse\remotion-studio\public\football_ars_rm\audio\sports_bgm.wav` (3.17 MB) *(lưu ý: nằm trong `remotion-studio\public\`, không phải `channels\football_ars_rm\`)*
  - SFX nhịp nhẹ: `E:\Workspace\fairuse\remotion-studio\public\football_ars_rm\audio\sfx_odds_tick.wav` (26.9 KB)
  - Logo CLB hiện có: `public\dong_ta\inter_milan_vs_lazio\{logo_home,logo_away}.png`, `public\dong_ta\chelsea_vs_aston_villa\{logo_home,logo_away,logo_league}.png`
  - Mẫu giọng VieNeu-TTS: `D:\Workspace\vieneu-studio\custom_voices\Nhật Phong - Nam - Miền Bắc.wav` (xác nhận tồn tại)

---

## 1. Ranh giới chống trùng lặp: `dong_ta` vs `football_reels_vi`

Hai kênh chia sẻ chung 1 động cơ đa kênh (`auto-video-system`), nhưng **khóa cứng khác biệt 100% trên 8 trục** để không tự ăn thịt tệp khán giả hay trùng mô-típ kịch bản:

| Trục phân biệt | `dong_ta` (Đông Tà) | `football_reels_vi` (Góc Chiến Thuật Bóng Đá Việt) |
|---|---|---|
| **1. Góc nội dung lõi** | **Bóc lệch pha đám đông (Crowd vs Reality):** Phản biện niềm tin quán tính của số đông bằng 3 lát cắt dữ kiện trái chiều sắc lẹm | **Đọc vị thế trận & bài toán chiến thuật:** Phân tích động cơ điểm số, điểm gãy chiến thuật và dự báo kịch bản trận đấu |
| **2. Cách chốt quan điểm** | **KHÔNG chốt tỷ số cụ thể.** Chốt hướng lệch pha / ngưỡng rủi ro (`conclusion.badge <= 8 chữ`) + câu hỏi thách thức fan cửa trên | **CHỐT tỷ số rõ ràng** (`ScoreSlamCard` lớn, ví dụ `CAHN 3-1 Bắc Ninh`) kèm hệ quả bảng xếp hạng |
| **3. Giải đấu & phạm vi** | **Bóng đá châu Âu đỉnh cao:** Premier League, Serie A, La Liga, Bundesliga, Champions League, Siêu Cúp châu Âu/Ý/TBN | **Bóng đá Việt Nam:** LPBank V-League, Cúp Quốc gia, Đội tuyển Quốc gia Việt Nam |
| **4. Thời lượng & nhịp dựng** | **20–26 giây** (`5 beats`: `crowd` → `point1` → `point2` → `point3` → `conclusion`), nhịp cực nhanh ~4.5s/beat | **35–42 giây** (`9 cảnh` luân phiên `action` toàn màn hình và `center_data` vùng vàng) |
| **5. Hệ màu & thị giác** | **Nền sáng thẻ trắng editorial:** Thẻ `#FFFFFF` viền `#1E293B`, nhấn Xanh lục ngọc `#1F5137` + gạch xóa Đỏ thẫm `#B91C1C`, footage 100% nét không làm mờ | **Nền tối broadcast:** Thẻ `#0B0F17` (opacity `0.94`, blur nền ở cảnh `center_data`), nhấn Đỏ `#E11D48` / Xanh `#10B981`, cảnh `action` sạch hộp chữ |
| **6. Giọng đọc (VieNeu-TTS)** | **Nhật Phong** (`Nhật Phong - Nam - Miền Bắc.wav`) — tông điềm tĩnh, sắc lạnh, hơi giễu nhẹ kiểu "chuyên gia bóc phốt" | **Hải Đăng** (`Hải Đăng.wav`) — tông bình luận viên phân tích chiến thuật giàu năng lượng, `speech_rate: 1.07` |
| **7. Cơ chế vòng lặp (Loop)** | **5-beat Seamless Infinite Loop chủ đích:** Câu cuối mở bằng liên từ nối trực tiếp về câu mở đầu (âm thanh + khung hình hòa mượt về Frame 0) | **Kết câu trọn vẹn ngữ pháp:** Cấm kết lửng (`khi/vì/nên/nhưng/mà/để/nếu/bởi`), nối vòng lặp bằng ý niệm nội dung + `tail_pad 0.35s` |
| **8. CTA bình luận** | **Thách thức trực diện fan cửa trên** (*"Fan Inter dám chắc thắng gọn trong 90 phút không?"*) để kích tranh luận 2 phe | **Hỏi dự đoán kịch bản / tỷ số** (*"Anh em đoán CAHN có vượt rào 5 bàn hay dừng ở 3-1?"*) |

### Điểm trùng lặp cần chỉnh nhẹ trong `football_reels_vi/voice.md` (ở pha code sau)
Khi đối chiếu trực tiếp [voice.md](file:///e:/Workspace/auto-video-system/01-skills-and-governance/channels/football_reels_vi/voice.md), có **4 dòng** đang lấn sang đúng câu cửa miệng `"Số đông nghĩ..."` / Crowd-vs-Reality của `dong_ta`:
- **Dòng 1:** `# voice.md — football_reels_vi (Đọc Vị Đám Đông & Soi Thế Trận Kín Đáo)` → đổi thành `(Phân Tích Chiến Thuật & Đọc Vị Thế Trận Bóng Đá Việt)`.
- **Dòng 7:** `...tìm góc nhìn ngược đám đông và kịch bản thế trận thực chiến...` → đổi thành `...tìm bài toán chiến thuật thực chiến và kịch bản tỷ số sắc gọn...`.
- **Dòng 13:** `Văn phong đọc vị đám đông, soi thế trận kín đáo...` → đổi thành `Văn phong phân tích chiến thuật sắc gọn, soi thế trận kín đáo...`.
- **Dòng 15:** `1. Mở đầu từ niềm tin sai của số đông (crowd_belief): Đánh thẳng vào suy nghĩ mặc định của đám đông ngay giây 0–3.` → đổi thành `1. Mở đầu từ nghịch lý số liệu hoặc thế cờ bảng xếp hạng: Nêu ngay bài toán bắt buộc của trận đấu trong 0–3 giây đầu (không dùng câu cửa miệng "Số đông nghĩ..." của dong_ta).`

---

## 2. Ma trận 4 trụ cột nội dung "soi kèo kín đáo" cho `dong_ta`

Cấm tuyệt đối dùng từ khóa cá cược (`kèo`, `nhà cái`, `tài xỉu`, `handicap`, `chấp`, `cá độ`, `xuống tiền`, `tất tay`, `bóng rung`, `xỉu chủ`, `rung góc`, `nhồi tài`, `tỷ lệ ăn`). Toàn bộ phân tích sử dụng ngôn ngữ chuyên môn bóng đá để chống lặp 1 mô-típ:

| Trụ cột | Cấu trúc Hook đặc trưng (Beat 1 — `crowd_view`) | 3 dữ kiện cứng bắt buộc trong `topic_dossier.json` | Mẫu câu kết nối Seamless Infinite Loop (Beat 5 → Beat 1) | Mẫu `conclusion.badge` (`<= 8` chữ) |
|---|---|---|---|---|
| **1. Cửa trên rỗng ruột** *(Danh tiếng / H2H cũ che mờ sa sút thực tế)* | `"Nhiều người thấy [Đội A] [thành tích cũ / sân nhà] nên tin sẽ nuốt gọn [Đội B]. Nhưng nhìn kỹ thì hơi cấn."` | 1. Thứ hạng / điểm số hoặc chuỗi điểm 5–8 trận gần nhất thực tế.<br>2. Hiệu suất chuyển hóa cơ hội (xG vs bàn thắng thực tế / số trận tịt ngòi hoặc chỉ thắng tối thiểu).<br>3. Tỷ lệ cầm bóng cao nhưng số pha dứt điểm trúng đích thấp trước khối phòng ngự thấp. | **Kết (Beat 5):** `"...Fan [Đội A] dám chắc thắng gọn 90 phút không, hay lại bị đánh lừa như"` → **Mở (Beat 1):** `"nhiều người thấy [Đội A]..."` | `Cửa trên rỗng ruột • Khó thắng cách biệt` (8 chữ) |
| **2. Thể lực nén & mất trục dọc** *(Lịch đá dày 3 ngày/trận + vắng trụ cột tuyến giữa/trung vệ)* | `"Thấy [Đội A] xếp trên hẳn nên ai cũng mặc định họ áp đảo [Đội B]. Nhưng nhìn danh sách ra sân là thấy vấn đề."` | 1. Số ngày nghỉ giữa 2 trận (ví dụ đá C1 giữa tuần cách 72h) so với đối thủ được xoay tua/nghỉ trọn tuần.<br>2. Danh sách cụ thể 2–3 trụ cột chấn thương / treo giò (rõ vai trò: tiền vệ mỏ neo, trung vệ, tiền đạo cắm).<br>3. Số bàn thua ở 30 phút cuối hoặc số trận không giữ sạch lưới khi thiếu trụ cột đó. | **Kết (Beat 5):** `"...Đội hình chắp vá thế này fan [Đội A] có dám chắc ăn gọn không, hay vẫn"` → **Mở (Beat 1):** `"thấy [Đội A] xếp trên hẳn nên..."` | `Hụt hơi trục dọc • Cửa dưới cực khó chịu` (8 chữ) |
| **3. Kỵ giơ lối đá** *(Đội lớn dâng cao bẫy việt vị gặp khắc tinh chuyển trạng thái tốc độ)* | `"Ai cũng nghĩ [Đội A] kiểm soát bóng vượt trội sẽ bóp nghẹt [Đội B]. Nhưng lối đá này lại là mồi ngon của [Đội B]."` | 1. Độ cao hàng thủ / số bàn thua từ phản công nhanh của đội cửa trên.<br>2. Tỷ lệ thắng / bất bại hoặc số bàn ghi được của đội cửa dưới khi gặp nhóm Top 6 / đội kiểm soát bóng.<br>3. Chỉ số chạy chỗ / phản công của 1–2 mũi nhọn tốc độ bên cửa dưới. | **Kết (Beat 5):** `"...Gặp đúng khắc tinh thế này fan [Đội A] dám chắc giữ sạch lưới không, hay cũng"` → **Mở (Beat 1):** `"ai cũng nghĩ [Đội A] kiểm soát bóng..."` | `Kỵ giơ phản công • Cửa trên dễ dính đòn` (8 chữ) |
| **4. Ngược pha tổng bàn thắng** *(Đám đông nghĩ chặt chẽ nhưng dễ nổ bàn, hoặc nghĩ mưa bàn nhưng dễ bế tắc)* | `"Nhiều người tưởng [Đội A] gặp [Đội B] là trận cầu [chặt chẽ / mưa bàn thắng]. Nhưng dữ liệu 5 vòng gần nhất chỉ ngược lại."` | 1. Tổng số bàn thắng & số bàn thủng lưới của cả hai đội ở 3–5 trận gần nhất.<br>2. Tần suất cả hai đội cùng ghi bàn (BTTS) hoặc số trận giữ sạch lưới trên sân nhà/sân khách.<br>3. Tính chất trận đấu (loại trực tiếp cần bảo toàn vs buộc phải thắng / thiếu hậu vệ trụ cột). | **Kết (Beat 5):** `"...Nhìn thống kê đó còn ai tin trận này [ít bàn / dễ vỡ trận] không, hay giống"` → **Mở (Beat 1):** `"nhiều người tưởng [Đội A] gặp [Đội B]..."` | `Hai đội dễ nổ súng • Khó dưới 3 bàn` (8 chữ) |

> **Giải quyết triệt để mâu thuẫn Seamless Loop giữa 2 kênh:** Trong `script_gate.py`, thêm cờ theo kênh `allow_loop_bridge_ending: true` trong `dong_ta/channel.json` (mặc định `false` cho `football_reels_vi`). Khi `true`, `script_gate.py` kiểm định **2 chiều**: (a) Beat 5 kết bằng cụm nối mở có kiểm soát (`như`, `giống`, `vẫn`, `mà`) khớp cú pháp với chữ đầu của Beat 1 (tạo 1 câu hoàn chỉnh khi phát lại), (b) vẫn chặn các câu kết cụt vô nghĩa và bảo vệ đuôi âm thanh bằng `tail_fade` thay vì `areverse,silenceremove`.

---

## 3. Đánh giá khách quan bản mẫu `Inter Milan vs Lazio`

- **Thông số đo thực tế (`ffprobe` + `ffmpeg loudnorm`):** `1080×1920`, `30 fps`, thời lượng `25.813s` (`totalDurationSec: 25.775s`), `32.89 MB` (`10.19 Mbps`), AAC `48 kHz` stereo, **Integrated LUFS `-14.41`**, `True Peak -4.15 dBTP`, `LRA 1.70 LU`.

### A. Những điểm mạnh PHẢI GIỮ (từ `DongTaCrowdVsReality.tsx` & `DongTaCover`)
1. **Nhận diện thị giác sáng – sạch – khác biệt 100% với `football_reels_vi`:** Thẻ trắng `#FFFFFF` viền `#1E293B` + dải Xanh lục ngọc `#1F5137` + gạch đỏ `#B91C1C` cực dễ nhận ra trên feed tối của Facebook Reels.
2. **Footage thật 100% sắc nét không làm mờ:** Giữ sự sống động của sân cỏ thay vì làm mờ toàn cảnh.
3. **Thanh nhắc giả định đám đông bị gạch đỏ xuyên suốt Beats 2–4:** Ghim gọn phía trên thẻ dữ kiện kèm 3 chấm tiến độ giúp khán giả không bao giờ quên luận điểm gốc đang bị lật tẩy.
4. **Hệ thẻ bằng chứng đa dạng & dễ quét:** `versus_cards`, `injury_list` (icon `✕`/`!`, trạng thái `CHẤN THƯƠNG CƠ` / `CHƯA ĐẠT 100%`), `stat_meter`, `streak`, `h2h_bar`, `callout` kết hợp Logo CLB thật và avatar `ĐÔNG TÀ`.
5. **Kiến trúc 5-Segment WAV rời:** Mỗi beat có file WAV và `durationSec` riêng, tự nhiên khớp chuyển cảnh đúng nhịp nói mà không phụ thuộc ước lượng.

### B. 9 lỗi thực tế đã soi thấy trên `cover.jpg`, lưới 6 khung `inter_milan_vs_lazio.mp4` và mã nguồn

| # | Vị trí quan sát | Lỗi thực tế phát hiện | Tác động & Hướng xử lý bắt buộc |
|---|---|---|---|
| **1** | Khung 1–5 (`dongta_bench_grid.jpg`) | **Lộ chữ phiên âm TTS lên phụ đề hiển thị:** `In-tơ`, `La-di-ô`, `Xê-ri A`, `Chan-ha-nô-glu` hiện thẳng trên video | Nguyên nhân do `DongTaCrowdVsReality.tsx` lấy trực tiếp `activeSeg.tts` làm phụ đề. **Bắt buộc tách `display_text` khỏi `pronunciation-map.json`.** |
| **2** | Khung 4 (`17.5s` — `clip_p3.mp4`) | **Dính biển LED nhà cái `1XBET` (`1XBET | VIRTUAL`)** ngay giữa phía trên thẻ trắng | Rủi ro bị bóp tương tác / gỡ video trên Facebook & YouTube. **Bắt buộc có cổng quét OCR/biển LED nhà cái** (`1XBET`, `betsson`, `DAZNBET`, `Betano`, `Stake`, `BK8`, `Fun88`...) ở Trạm 3–4. |
| **3** | Khung 1–6 (`getActiveSubtitleChunk`) | **Cắt phụ đề thô 8 từ/nhịp, gộp 2 câu & cắt đôi từ ghép:** Khung 1 cắt `"liền"` khỏi `"mạch"`, Khung 2 treo `"đang"`, Khung 3 treo `"vì"`, Khung 5 gộp `"bàn trở lên. Fan In-tơ dám chắc thắng"` | Dùng chung bộ `chunk_words_punctuation_first` + `is_locked_vi_pair` (v2.2) và căn thời gian từ thật bằng Whisper trên `display_text`. |
| **4** | `DongTaCrowdVsReality.tsx:1254` & `:905` | **Vi phạm vùng an toàn Reels ở cả trên lẫn dưới:** Thanh tiến độ ở `top: 108px`, header pill ở `top: 132px` (`< 175px`); phụ đề ở `bottom: 300px` (`< 320–340px`) và `right: 72px` (`< 140px`) | Dời header xuống `top >= 175px` (hoặc gọn 1 pill góc trên trái); đặt phụ đề tại `bottom: 340px`, `left: 60px`, `right: 60px` căn giữa không hộp nền tối dày. |
| **5** | `cover.jpg` | **Thẻ trắng khổng lồ che ngang đầu/thân cầu thủ** (chỉ còn 2 đầu gối thò dưới đáy thẻ); **nền `cover_bg.jpg` 1080×1920 bị crop dọc nên mờ hạt**; **gạch đỏ `top: 52%` nằm lọt khe giữa 2 dòng chữ** thay vì gạch ngang chữ | Đổi sang bố cục Cover 2 tầng như chuẩn v2.2: nửa trên ảnh hành động **16:9 gốc nguyên nét (`>= 1280px`)**, nửa dưới thẻ trắng/Xanh lục ngọc `#1F5137` sắc nét; giới hạn `crowd_view.text` 1 dòng ngắn hoặc dùng CSS `textDecoration: "line-through"` đúng theo từng dòng chữ. |
| **6** | Khung 2–4 (`dongta_bench_grid.jpg`) | **Thẻ trắng + thanh crowd chiếm ~42–48% chiều cao khung hình**, che khuất mặt cầu thủ (Khung 2 cắt ngang mặt) | Thu gọn padding & chiều cao cụm thẻ xuống tối đa **30–34% chiều cao** (`maxHeight: 34%`), ưu tiên cảnh nền có không gian thoáng phía giữa. |
| **7** | Khung 6 (`25.3s`) & `build_dong_ta.py` | **Rủi ro cụt âm cuối loop & cảnh cuối loãng:** `tail_pad: 0.0` kết hợp `areverse,silenceremove` dễ xén phụ âm cuối `"như"`; khung cuối `clip_concl.mp4` quay hậu cảnh cầu thủ áo vàng số 10 quay lưng đi bộ rời sân trong khi thẻ verdict mờ dần 85% | Bỏ hoàn toàn `areverse,silenceremove`; chỉ cắt im lặng đầu + giữ `0.06s` cross-loop mượt; chọn footage Beat 5 giàu cảm xúc/căng thẳng và giữ chữ rõ ràng đến khi cắt chuyển vòng lặp. |
| **8** | `DongTaCrowdVsReality.tsx` (1,468 dòng) | **File Remotion nguyên khối 44.7 KB**, khó bảo trì & tốn context token mỗi lần sửa | Tách thành 4 module độc lập `< 250 dòng/file`. |
| **9** | `facebook_metadata.md` | **Thiếu mục `BÌNH LUẬN GHIM`** (dù `script.json` đã có `question_cta`), dùng header markdown YouTube (`## Tiêu đề`, `## Playlist`), hashtag chung chung `#BongDa` | Chuẩn hóa xuất `output/facebook_post.txt` 3 phần giống `packager.py` (tái dùng trực tiếp engine có sẵn). |

---

## 4. Thiết kế tích hợp chuẩn đa kênh vào `auto-video-system` (Zero Regression cho `football_reels_vi`)

### 4.1. Cắt đứt 100% phụ thuộc vào `E:\Workspace\fairuse`
Toàn bộ tài sản dùng lại của `dong_ta` được sao chép 1 lần duy nhất vào `_runtime/media-library/` và quản lý chuẩn theo kênh:
- `_runtime/media-library/branding/dong_ta/dong_ta_avatar.jpg` ← từ `fairuse\remotion-studio\public\dong_ta\brand\dong_ta_avatar.jpg`
- `_runtime/media-library/bgm/dong_ta_sports_bgm.wav` ← từ `fairuse\remotion-studio\public\football_ars_rm\audio\sports_bgm.wav`
- `_runtime/media-library/sfx/dong_ta_tick.wav` ← từ `fairuse\remotion-studio\public\football_ars_rm\audio\sfx_odds_tick.wav`
- `_runtime/media-library/badges/dong_ta/<club_slug>.png` ← chép logo Inter, Lazio, Chelsea, Aston Villa... hiện có + tự động tải/cache logo CLB châu Âu mới khi sản xuất tập sau
- Giọng đọc cấu hình trong `01-skills-and-governance/channels/dong_ta/voice-config.json` trỏ thẳng `ref_audio: "D:\\Workspace\\vieneu-studio\\custom_voices\\Nhật Phong - Nam - Miền Bắc.wav"` (`voice_id: "nhat_phong"`).

### 4.2. Kiến trúc Audio **5-Segment WAV + Exact Duration** (sạch lỗi cụt đuôi & tách bạch phiên âm)
- **Tách sạch `display_text` vs `pronunciation-map.json`:**
  - `script.json` chỉ lưu tiếng Việt & tên CLB/cầu thủ **chuẩn chính tả** (`Inter Milan`, `Lazio`, `Serie A`, `Arsenal`, `Crystal Palace`, `Calhanoglu`).
  - `01-skills-and-governance/channels/dong_ta/pronunciation-map.json` lưu bản đồ phiên âm **không gạch nối** (`Inter` → `In tơ`, `Lazio` → `La di ô`, `Serie A` → `Xê ri A`, `Arsenal` → `Ác xê nan`, `Palace` → `Pa lét`, `Calhanoglu` → `Chan ha nô glu`...) chỉ áp dụng ngay trước khi gọi VieNeu-TTS.
- **Tổng hợp 5 WAV rời theo beat (`01_crowd.wav` .. `05_conclusion.wav`) trong `audio_processor.py` (kích hoạt khi `audio-profile.json` có `"segment_mode": "per_scene"`):**
  - Với mỗi beat: chuẩn hóa text bằng `pronunciation-map.json` → gọi VieNeu-TTS (giọng Nhật Phong) → chạy FFmpeg **CHỈ cắt im lặng đầu** (`silenceremove=start_periods=1:start_duration=0.04:start_threshold=-42dB`, **cấm tuyệt đối `areverse,silenceremove`**) + loudnorm `-14 LUFS` + giữ `0.06s` đuôi tự nhiên (tránh cắt cụt phụ âm cuối `"như"`, `"vẫn"`, `"từ"`).
  - Ghép 5 WAV sạch kèm khoảng thở `0.10s` giữa beat `1→2→3→4→5` thành `assets/voice_clean.wav` (và lưu mảng `segment_timings` chính xác từng mili-giây) → chạy Whisper thật + `map_whisper_timings_to_script` để căn từng từ trên `display_text` chuẩn chính tả 100%, áp dụng ngay `chunk_words_punctuation_first` + `is_locked_vi_pair` (v2.2).
  - Nhờ đó: `timeline_builder.py`, `aligner.py`, `packager.py` chạy chung 1 lõi duy nhất, **0 ảnh hưởng** tới `football_reels_vi` (vốn dùng `"segment_mode": "single_track"` mặc định).

### 4.3. Cổng QA cứng theo cấu hình kênh (`channel.json` + `script_gate.py` + `qa_validator.py`)
1. **Cấu hình riêng cho `dong_ta` (`01-skills-and-governance/channels/dong_ta/channel.json` & `seo-template.json`):**
   - `composition_id`: `"DongTaMain"`, `cover_composition_id`: `"DongTaCover"`.
   - `allow_loop_bridge_ending`: `true` (chỉ bật cho `dong_ta`, giữ `false` cho `football_reels_vi`).
   - `hard_text_limits` (**FAIL cứng** thay vì `WARN`):
     - `crowd_view.text` `<= 52` ký tự (đảm bảo 1–2 dòng gọn, không vỡ thanh ghim).
     - `reality_points[i].text` `<= 64` ký tự.
     - `conclusion.badge` `<= 8` từ / `<= 42` ký tự.
     - `conclusion.question_cta` `<= 60` ký tự.
   - `banned_words` mở rộng: toàn bộ từ cấm cá cược (`kèo`, `nhà cái`, `cá độ`, `tài xỉu`, `handicap`, `chấp`, `kèo chấp`, `bóng rung`, `xuống tiền`, `tất tay`, `xỉu chủ`, `rung góc`, `nhồi tài`, `tỷ lệ ăn`, `kèo thơm`, `kèo dụ`, `về bờ`, `xa bờ`, `chốt kèo`) + cấm mọi phiên âm TTS (`in-tơ`, `la-di-ô`, `ác-xê-nan`, `pa-lét`, `xê-ri a`) lọt vào text hiển thị/phụ đề.
2. **Cổng quét & chặn biển LED nhà cái (`check_betting_led_ads` trong `qa_validator.py`):**
   - Với các clip footage của kênh có cờ `"forbid_betting_led_ads": true`: trích 3 khung (`15%`, `50%`, `85%`) mỗi clip, chạy bộ kiểm tra nhận diện chữ nhẹ (hoặc ROI LED band scan + danh sách đen `1XBET`, `BETSSON`, `DAZNBET`, `BETANO`, `STAKE`, `BK8`, `FUN88`, `W88`, `M88`, `MELBET`, `PARIMATCH`, `Dafabet`, `188BET`, `SBO`, `BWIN`) và đánh dấu `LED_AD!` trực tiếp trên `qa_all_scenes.png` + **FAIL cổng `check_footage_integrity`** nếu phát hiện. (Nếu chưa cài OCR engine nhẹ tại local, bổ sung bước crop ROI dải LED + cảnh báo bắt buộc kiểm mắt trên `qa_all_scenes.png` kèm danh sách hãng cá cược bị cấm).
3. **Cổng `check_layout_ergonomics` mở rộng đa kênh:** Đọc tọa độ safe zone theo `brand-dna.json` từng kênh (`dong_ta`: header `>= 175px`, cụm thẻ trắng nằm trong `[24%, 58%]`, phụ đề trong `[74%, 84%]`, `bottom >= 330px`, không đè lên nhau).

### 4.4. Tách module Remotion sạch `< 250 dòng/file`
Thay thế hoàn toàn file nguyên khối `DongTaCrowdVsReality.tsx` (1,468 dòng) bằng **4 file chuyên biệt** trong `04-video-factory/04-remotion-compositor/remotion-app/src/templates/dong_ta/`:
1. **`DongTaMain.tsx` (`~190 dòng`):** Khung 5-beat `<Sequence>` (KHÔNG dùng `<Loop>` gây giật clip, giữ 100% footage `1080×1920` sắc nét không làm mờ), thanh tiến độ + brand pill gọn ở `top: 178px`, bridge hình ảnh loop cuối mượt (`6 frames`), và phụ đề Karaoke căn giữa không hộp tối nặng đặt tại `bottom: 336px`, `left: 64px`, `right: 140px` (hoặc `left: 64px, right: 64px` căn giữa an toàn trên đáy `336px`), viền đen sắc + từ đang đọc sáng `#FACC15`.
2. **`CrowdRealityCard.tsx` (`~180 dòng`):** Render Beat 1 (thẻ giả định đám đông + gạch đỏ CSS `line-through` chuẩn từng dòng, không lệch khe 2 dòng), thanh ghim giả định bị gạch trên Beats 2–4 kèm 3 chấm tiến độ `#1F5137`, và Beat 5 Verdict Card (2 logo CLB + Avatar `ĐÔNG TÀ` + `conclusion.badge` + hộp CTA `#EDF6F1`). Khóa tổng chiều cao cụm thẻ `<= 34%` để footage luôn thoáng.
3. **`DongTaProofs.tsx` (`~220 dòng`):** 4 component proof tinh gọn (`versus_cards`, `injury_list`, `stat_meter`, `streak`/`h2h_bar`) dùng nền trắng `#FFFFFF` / `#EDF6F1`, viền `#1E293B`, chữ tối thiểu `>= 24px`, animation zero-lag từ frame 0 (`EditorialReveal` v2.2).
4. **`DongTaCover.tsx` (`~180 dòng`):** Poster `1080×1920` 2 tầng mang bản sắc riêng **Xanh lục ngọc `#1F5137` + Trắng `#FFFFFF` + Gạch đỏ `#B91C1C`**:
   - **Nửa trên (`top: 0`, `height: 54%`):** Ảnh hành động **16:9 gốc nguyên nét (`>= 1280px`)** phủ đầy chiều ngang (không còn crop dọc mờ hạt, không còn cắt ngang đầu cầu thủ!) kèm brand pill `ĐÔNG TÀ · <LEAGUE>` ở `top: 64px` và dải chuyển mượt vào nền `#122D1F`.
   - **Nửa dưới (`top: 46%` → `bottom: 8%`):** Thẻ trắng `#FFFFFF` viền trên `#1F5137` (`10px`) chứa: Logo 2 CLB cỡ lớn (`88px`) + tên cặp đấu `Oswald`, dòng `crowd_view.text` bị gạch đỏ đúng chữ (`line-through` `#B91C1C`), và thanh verdict nền `#1F5137` chữ trắng lớn (`padding` trên `>= 16px` chống chạm dấu tiếng Việt). 0 phụ đề, 0 thanh tiến độ.

---

## 5. Kế hoạch triển khai Antigravity-native (tối ưu 0-token cho mọi tập sau)

### A. Cấu trúc tự động hóa Antigravity
1. **`.agents/rules/dong-ta.md`** *(Glob-scoped: `01-skills-and-governance/channels/dong_ta/**`, `_runtime/episodes/dong_ta/**`, `**/templates/dong_ta/**`)*:
   - Chỉ nạp khi Agent làm việc với kênh `dong_ta` (0 token tiêu tốn khi làm `football_reels_vi` hoặc kênh 16:9).
   - Khóa cứng: 4 trụ cột nội dung, cấm chốt tỷ số, cấm từ khóa cá cược & lộ phiên âm TTS, yêu cầu 5 beat 20–26s, cấm biển LED nhà cái, bắt buộc soi `qa_all_scenes.png` + `cover_final.png` trước NVENC.
2. **`.agents/workflows/produce-dong-ta.md`** *(1 lệnh chạy trọn gói)*:
   - Quy trình 5 bước chuẩn: (1) Lập `topic_dossier.json` chọn 1 trong 4 trụ cột kèm 3 dữ kiện cứng đã kiểm chứng → (2) Sinh `script.json` chuẩn schema `dong_ta` + chạy `script_gate.py` → (3) Chạy Stage 2 (5-Segment VieNeu giọng Nhật Phong + Whisper căn `display_text`) & Stage 3 (cắt 5 clip sạch LED + trích `cover_bg.png` 16:9 gốc + cache logo CLB) → (4) Chạy `render_runner.py --qa-only`, soi 4 ảnh QA & `qa_report.json` (7/7 PASS) → (5) Render MP4 NVENC + đóng gói `output/facebook_post.txt`.

### B. Danh sách tệp chính xác sẽ tạo / sửa ở pha code (tối giản, Zero Regression)
- **Tạo mới (cô lập hoàn toàn trong namespace `dong_ta`):**
  1. `01-skills-and-governance/channels/dong_ta/{brand-dna.json, voice.md, voice-config.json, audio-profile.json, pronunciation-map.json, seo-template.json, channel.json}`
  2. `04-video-factory/04-remotion-compositor/remotion-app/src/templates/dong_ta/{DongTaMain.tsx, CrowdRealityCard.tsx, DongTaProofs.tsx, DongTaCover.tsx}`
  3. `.agents/rules/dong-ta.md` và `.agents/workflows/produce-dong-ta.md`
  4. `04-video-factory/tests/test_dong_ta_channel.py`
  5. Chép tài sản tĩnh vào `_runtime/media-library/{branding/dong_ta, bgm, sfx, badges/dong_ta}/` (thêm `.gitkeep` nếu cần).
- **Sửa tối thiểu ở lõi dùng chung (mọi thay đổi điều khiển bằng config kênh, mặc định giữ nguyên hành vi `football_reels_vi`):**
  1. `01-skills-and-governance/channels/football_reels_vi/voice.md` (sửa 4 dòng chống trùng câu cửa miệng `"Số đông nghĩ..."`).
  2. `01-skills-and-governance/schemas/models.py` (+ chạy `export_schemas.py`): thêm trường tùy chọn hỗ trợ `dong_ta` (`crowd_view`, `conclusion`, `seamless_loop` hoặc payload `channel_payload` sạch, không phá schema cũ).
  3. `04-video-factory/01-script-and-loop/script_gate.py`: hỗ trợ `allow_loop_bridge_ending`, `hard_text_limits` (`FAIL` cứng), và cấm lộ chuỗi phiên âm TTS.
  4. `04-video-factory/02-audio-and-sync/audio_processor.py`: thêm nhánh `segment_mode == "per_scene"` (5-Segment WAV + leading-only trim + `0.06s` đuôi sạch).
  5. `04-video-factory/04-remotion-compositor/{render_runner.py, qa_validator.py}` & `remotion-app/src/Root.tsx`: đăng ký `DongTaMain` + `DongTaCover`, phục vụ `/branding/` qua `LocalAssetServer`, và bật cổng quét biển LED nhà cái + ergonomics cho `dong_ta`.

---

## 6. Bộ 6 tiêu chí kiểm định nhị phân (PASS / FAIL) cho tập Smoke-Test đầu tiên

Tập smoke-test đầu tiên (nâng cấp `Inter Milan vs Lazio` hoặc 1 trận châu Âu mới) chỉ được phép xuất MP4 và nghiệm thu khi đạt **6/6 PASS**:

| # | Tiêu chí kiểm định | Điều kiện **PASS** (định lượng) | Điều kiện **FAIL** (chặn cứng) |
|---|---|---|---|
| **1** | **Sạch chính tả & tách bạch phiên âm** | 100% phụ đề `.srt` và thẻ chữ dùng tên chuẩn (`Inter`, `Lazio`, `Serie A`, `Calhanoglu`); 0 lỗi gộp 2 câu; 0 tách đôi từ ghép tiếng Việt | Xuất hiện bất kỳ chuỗi phiên âm (`In-tơ`, `La-di-ô`, `Ác-xê-nan`...) trên hình/phụ đề hoặc gộp 2 câu trong 1 nhịp |
| **2** | **Sạch biển LED nhà cái & footage 1080p nét** | 5/5 clip `1080×1920`, `clip_dur >= beat_dur + 1.0s`, 0 cú cắt nội bộ, soi trực tiếp `qa_all_scenes.png` **0 biển LED** (`1XBET`/`betsson`/`DAZNBET`/`Betano`...), 0 cảnh đi bộ rời sân loãng | Bất kỳ khung hình nào dính logo/LED nhà cái, mờ vỡ hạt, lặp clip hoặc lệch cảm xúc |
| **3** | **Bố cục chuẩn safe zone & thẻ không che mặt** | Header `top >= 175px`; cụm thẻ trắng `<= 34%` chiều cao khung hình; phụ đề căn giữa tại `bottom >= 330px`; 0 khung đen rỗng ở frame `+0` | Thẻ trắng `> 38%` che mặt cầu thủ, phụ đề `< 320px`, gạch đỏ lệch khe 2 dòng hoặc vi phạm vùng nút UI Reels |
| **4** | **Poster `DongTaCover` sắc nét & đúng hệ màu** | Nền nửa trên là ảnh 16:9 gốc `>= 1280px` không cắt ngang đầu cầu thủ; nửa dưới thẻ trắng + `#1F5137` + gạch đỏ `#B91C1C` không chạm dấu tiếng Việt; hash khác mọi `qa_frame` | Ảnh nền mờ crop dọc, cầu thủ bị thẻ che cụt thân, dấu tiếng Việt chạm mép hoặc dính phụ đề |
| **5** | **Âm thanh 5-Segment & Seamless Loop sạch** | Giọng Nhật Phong VieNeu thật; thời lượng **20–26s**; `-15.5 <= LUFS <= -13.0`; không cắt cụt phụ âm cuối (`pre_pad_rms > -45 dBFS`); câu kết nối mượt về Beat 1 | Cụt âm cuối Beat 5, lệch sync beat `> 0.08s`, LUFS ngoài dải hoặc âm lượng BGM đè giọng |
| **6** | **Zero Regression & Clean Gate toàn hệ thống** | `qa_report.json` 7/7 PASS; `output/facebook_post.txt` đủ 3 phần (có `BÌNH LUẬN GHIM`); `npx tsc --noEmit` exit `0`; toàn bộ `pytest` (kể cả toàn bộ test `football_reels_vi`) PASS 100%; `janitor.py --check` PASS | Bất kỳ test cũ nào của `football_reels_vi` gãy, sót `fairuse` path cứng, hoặc bẩn workspace |
