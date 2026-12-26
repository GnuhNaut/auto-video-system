# DESIGN DOSSIER — Kênh `hoang` (Hoang — Chấm Điểm 4 Tuyến 1v1 · Giọng Trúc Ly)

- **Phiên bản thiết kế:** `v1.0` (Chuẩn `auto-video-system`, Zero Regression cho `football_reels_vi` & `dong_ta`, 100% độc lập khỏi `E:\Workspace\fairuse`)
- **Định dạng:** Facebook Reels **`9:16` (`1080×1920`, `30 fps`)**
- **Giọng đọc:** **Trúc Ly** (*Nữ · Bắc · Phong cách tự nhiên* — preset chính thức `"Trúc Ly"` của VieNeu-TTS v3 Turbo, 48 kHz)

---

## 1. Ma trận tách biệt 3 kênh bóng đá `9:16` (Zero Overlap)

| Trục bản sắc | `football_reels_vi` | `dong_ta` (Human-Editor v3.0) | `hoang` (Hoang — 4 Tuyến 1v1) |
|---|---|---|---|
| **Giọng đọc** | Hải Đăng (Nam, `custom_voices`) | Nhật Phong (Nam Bắc, `custom_voices`) | **Trúc Ly (Nữ Bắc Tự nhiên, preset v3 Turbo)** |
| **Lõi nội dung** | Phân tích chiến thuật V-League | Phản biện 1 luận điểm châu Âu + phiếu dự đoán | **Chấm điểm So Kè 4 Tuyến 1v1** (*Thủ môn → Thủ → Giữa → Công*) + **Cửa sáng thế trận** + **Tỷ số chốt khớp điểm tuyến** |
| **Hệ màu chủ đạo** | Tối Broadcast `#0F131A` + Đỏ `#E11D48` / Xanh lá `#10B981` | Báo giấy sáng `#F4EFE6` + Mực đen `#141414` + Đỏ `#C81E1E` + Dạ quang vàng | **Tactical Cobalt & Amber:** Kính lam sâu `rgba(8, 18, 36, 0.80)` + **Xanh Cobalt `#0EA5E9`** + **Vàng Hổ Phách `#F59E0B`** |
| **Thủ pháp thị giác** | Luân phiên `action` & `center_data` vùng vàng | `raw_action` + `freeze_annotate` khoanh phấn + `paper_stat` | **Matchday 1v1 Duel HUD gọn nhẹ (`<= 26%` chiều cao)** + chấm tuyến `+1` nảy đúng phách + bảng điểm 4 ô mini góc trên phải + `raw_action` cắt nhanh 3–4s/cảnh |
| **Ảnh bìa riêng** | `FootballCover` (tối + chữ vàng/đỏ) | `DongTaCover` (báo sáng cắt chéo) | **`HoangCover` (2 tầng Cobalt/Slate + ảnh 16:9 gốc nửa trên + 4 chấm tuyến `GK·DEF·MID·FWD` + Headline <= 3 chữ)** |

---

## 2. Khắc phục triệt để 7 điểm yếu của bản `hoang` gốc (`fairuse`)

| # | Lỗi ở `hoang` gốc (`fairuse`) | Chuẩn nâng cấp trong `auto-video-system` |
|---|---|---|
| **1** | Thẻ trắng mờ chiếm `50–60%` khung hình che mất cầu thủ | Thu gọn HUD đối đầu 1v1 xuống **`<= 26%` chiều cao** trong vùng `[24%, 54%]`, giữ **`>= 75%` footage thật 1080p sáng nét** (tuân thủ `01-taste-layout.md`) |
| **2** | Thanh số đếm slide `01/04` + hộp phụ đề trắng lệch chuẩn | **Xóa sạch `01/04`**, đổi sang **4 chấm tuyến nhỏ không chữ số** + **phụ đề căn giữa không hộp nền** ở `bottom: 345px`, viền đen dày `2.8px`, từ đang nói sáng `#F59E0B` (`03-unslop-qa.md`) |
| **3** | Dùng `<Loop>` lặp 1 clip highlight duy nhất suốt video | **Cấm `<Loop>`**; cắt **8–10 clip footage 1080p thật** theo từng cảnh (`3–4s/cảnh`, `clip_dur >= scene_dur + 0.5s`, zoom `1.24x` sạch logo đài & 0 biển LED nhà cái) |
| **4** | Gắn phiên âm TTS trực tiếp vào kịch bản (`Chen-xi`, `In-tơ`) | Tách 100%: `script.json` & `.srt` viết chuẩn chính tả quốc tế; `pronunciation-map.json` chỉ dịch sang phiên âm không gạch nối ngay trước VieNeu-TTS |
| **5** | Dùng `areverse,silenceremove` + ước lượng thời gian phụ đề theo ký tự | Chỉ cắt im lặng đầu + giữ `tail_pad 0.30s` + **Whisper Exact Token-Cursor Sync** (`drift <= 0.08s`, 0 gộp 2 câu) |
| **6** | Chưa có cổng kiểm định tự động | Khóa cứng `script_gate.py` (`hookscore.py >= 75`, `title.py`, 0 từ cá cược) + `validate_hoang_script.py` (đủ 4 tuyến + logic điểm tuyến) + `qa_validator.py` (**7/7 PASS** + 3 ảnh kiểm chứng) |
| **7** | `Compare4LinesReel.tsx` nguyên khối 1,162 dòng | Tách sạch 4 module `< 250 dòng/file` tại `src/templates/hoang/` (`themes.ts`, `HoangScenes.tsx`, `HoangMain.tsx`, `HoangCover.tsx`) |

---

## 3. Kiến trúc 4 loại cảnh & Vùng an toàn Facebook Reels (`1080×1920`)

1. **`hoang_hook` (Cảnh 1 — 0–3s):** Footage cận cảnh 1080p sắc nét + thanh nhãn giải nhỏ gọn & cụm chữ mở màn 2 dòng trần (không hộp nặng) + cặp 2 Logo CLB đối đầu ngay khung đầu tiên.
2. **`raw_action` (Cảnh nhịp thở — xen giữa các tuyến):** 100% footage thật toàn màn hình không có thẻ dữ liệu che, chỉ giữ watermark `HOANG` mảnh ở `top: 184px` và phụ đề không hộp ở `bottom: 345px`.
3. **`hoang_duel` (4 cảnh chấm điểm: `Thủ môn`, `Hàng thủ`, `Tuyến giữa`, `Hàng công`):**
   - Đặt gọn trong vùng vàng `[24%, 52%]` (`left: 52px`, `right: 52px`), nền kính lam đậm `rgba(8, 18, 36, 0.82)` + `backdropFilter: blur(6px)`, viền mảnh `1px solid rgba(56, 189, 248, 0.32)`.
   - Gồm: nhãn tên tuyến + chỉ số 1 dòng sắc gọn + 2 cột đối đầu **1v1** (Logo CLB hoặc ảnh cầu thủ nếu có + tên cầu thủ + vai trò ngắn `<= 5` chữ) + huy hiệu **`+1`** màu `#0EA5E9` (chủ) hoặc `#F59E0B` (khách) hoặc `HÒA` bật nảy đúng phách, bên thua hạ độ bão hòa nhẹ để nhìn phát biết ngay ai thắng tuyến.
4. **`hoang_verdict` (Cảnh cuối — `is_verdict: true`):**
   - Nằm trong vùng `[24%, 55%]`: dải tiêu đề `TỔNG 4 TUYẾN · CHỐT THẾ TRẬN`, tổng điểm tuyến (`VD: 2 - 2`), 2 Logo CLB + **Tỷ số chốt lớn (`Oswald 88px`)**, thanh **Cửa sáng thế trận** nền `#F59E0B` chữ `#081224` đậm, và dòng câu hỏi tranh luận + `THEO DÕI HOANG`.
5. **Safe Zone khóa cứng (`02-hallmark-brand.md`):**
   - Mép trên: `top >= 184px` (tránh status bar & thanh tìm kiếm Reels).
   - Vùng đồ họa: `24%` → `56%` (`y = 460px .. 1075px`).
   - Phụ đề căn giữa không hộp nền: `bottom: 345px`, `left: 64px`, `right: 64px` (tránh caption, tên page, thanh nhạc và cột nút tương tác bên phải).
