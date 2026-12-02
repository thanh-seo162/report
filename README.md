# Report SEO – fpt.vn/tin-tuc

Trang report HTML tĩnh, tự cập nhật **8h sáng thứ Hai** (giờ Việt Nam) bằng GitHub Actions và đăng lên GitHub Pages.

## Ba phạm vi số liệu
- **Phần của tôi**: chỉ các bài có URL trong sheet "Topic – Thanh" (tab *Total bài viết*).
- **Toàn blog /tin-tuc/**: mọi trang có đường dẫn `/tin-tuc/` trên GSC và GA4.
- **Toàn fpt.vn**: toàn bộ website, không lọc.

## Nguồn dữ liệu
| Nguồn | Nội dung |
|---|---|
| Google Sheet | Total bài viết, Leads, Topic Cluster |
| Search Console | Ngày (blog + toàn site), Tuần × Trang (blog, cả năm), Trang × Truy vấn (90 ngày) |
| GA4 | isoYearIsoWeek × landingPage (blog), isoYearIsoWeek (toàn site) |

## Chạy trên máy
```bash
pip install -r requirements.txt
python build.py --sample          # xem thử bằng dữ liệu mẫu, không cần quyền Google
# dữ liệu thật: đặt file chìa khóa vào credentials.json rồi
GSC_SITE="sc-domain:fpt.vn" GA4_PROPERTY_ID="123456789" python build.py
python build.py --cached          # tính lại từ dữ liệu đã tải lần trước
```
Kết quả: `site/index.html`.

## Cài đặt trên GitHub (làm một lần)
1. **Settings → Secrets and variables → Actions → Secrets**: tạo `GOOGLE_CREDENTIALS`, dán toàn bộ nội dung file JSON chìa khóa service account.
2. Cùng trang, tab **Variables**: tạo `GSC_SITE` (vd `sc-domain:fpt.vn` hoặc `https://fpt.vn/`) và `GA4_PROPERTY_ID` (dãy số).
3. **Settings → Pages → Source**: chọn **GitHub Actions**.
4. Tab **Actions → Cập nhật report SEO hàng tuần → Run workflow** để chạy thử lần đầu.

## Cấu trúc
- `build.py`: điểm chạy chính.
- `src/fetch.py`: gọi Google Sheets / Search Console / GA4.
- `src/transform.py`: tính KPI, ranking, tiến độ, ghép dữ liệu theo URL.
- `src/sample.py`: dữ liệu mẫu.
- `templates/report.html`: giao diện (9 tab, sáng/tối, 3 bộ màu, dùng tốt trên điện thoại).
- `config.py`: tên sheet, mốc team bắt đầu (`TEAM_START`), ngưỡng phân tích.
- `vendor/chart.umd.js`: thư viện biểu đồ Chart.js (giấy phép MIT), được nhúng thẳng vào trang.
