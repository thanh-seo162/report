# Report SEO – fpt.vn/tin-tuc

Trang report HTML tĩnh, tự cập nhật **8h sáng thứ Hai** (giờ Việt Nam) bằng GitHub Actions và đăng lên GitHub Pages.

## Ba phạm vi số liệu
- **Toàn web fpt.vn**: toàn bộ website.
- **Blog /tin-tuc/**: mọi trang có đường dẫn `/tin-tuc/`.
- **By Thanh**: chỉ các bài có URL trong sheet "Topic – Thanh" (tab *Total bài viết*).

## Bộ lọc thời gian
Tuần (thứ Hai–Chủ nhật) / Tháng / Năm (theo lịch dương). Mọi ▲▼ so với kỳ liền trước.

## Nguồn dữ liệu
| Nguồn | Cách lấy | Nội dung |
|---|---|---|
| Google Sheet | service account | Total bài viết, Leads, Topic Cluster |
| Search Console | **Ahrefs API** (project "FTEL FES" đã nối GSC) — hoặc thẳng Google | tuần + tháng: toàn site, blog, từng trang; ranking từ khóa theo tuần; truy vấn 90 ngày |
| Ahrefs Rank Tracker | Ahrefs API | hạng thật (bổ sung) cho từ khóa đang được theo dõi |
| GA4 | service account | tuần + tháng × landing page /tin-tuc/; toàn site |

**Ranking tự động**: vị trí trung bình (GSC) của đúng từ khóa chính mỗi bài, theo tuần, kể từ `RANK_FROM`. Không cần check tay.

## Chạy trên máy
```bash
pip install -r requirements.txt
python build.py --sample          # xem thử bằng dữ liệu mẫu
# dữ liệu thật:
export AHREFS_API_KEY=...  GA4_PROPERTY_ID=123456789  GOOGLE_APPLICATION_CREDENTIALS=credentials.json
python build.py
python build.py --cached          # tính lại từ dữ liệu đã tải lần trước (data/raw/raw.json)
```
Kết quả: `site/index.html`.

## Cài đặt trên GitHub (một lần)
1. **Settings → Secrets and variables → Actions → Secrets**:
   - `GOOGLE_CREDENTIALS`: toàn bộ nội dung file JSON của service account.
   - `AHREFS_API_KEY`: API key của Ahrefs.
2. Tab **Variables**: `GA4_PROPERTY_ID` (dãy số). Nếu không dùng Ahrefs: thêm `GSC_SOURCE=google` và `GSC_SITE` (vd `sc-domain:fpt.vn`).
3. **Settings → Pages → Source**: chọn **GitHub Actions**.
4. **Actions → Cập nhật report SEO hàng tuần → Run workflow** để chạy thử.

## Cấu trúc
- `build.py`: điểm chạy chính.
- `src/fetch.py`: gọi Google Sheets / GA4 / Ahrefs (hoặc Google Search Console).
- `src/transform.py`: chuẩn bị số liệu theo tuần và theo tháng, ghép theo URL, phân loại dạng bài (là gì / so sánh / hướng dẫn / lỗi / top).
- `src/sample.py`: dữ liệu mẫu.
- `templates/report.html`: giao diện (10 tab, bộ lọc kỳ, sáng/tối, 3 bộ màu, dùng tốt trên điện thoại). Mọi phép cộng theo kỳ chạy ngay trong trình duyệt.
- `config.py`: tên sheet, project Ahrefs, mốc team bắt đầu, nhóm thuộc tab Internet…
- `vendor/chart.umd.js`: Chart.js (MIT), được nhúng thẳng vào trang.

## Cách report đang được cập nhật (không cần API key)

Claude lấy số qua connector Ahrefs (dữ liệu Google Search Console) và Google Sheet, ghi vào `data/connector/`,
rồi chạy `python build.py --connector` để xuất `docs/index.html`. GitHub Pages hiển thị thư mục `docs/` của nhánh `main`.
Lịch tự cập nhật: 8h sáng thứ Hai (giờ Việt Nam), do Claude chạy.
