"""Cấu hình report. Các giá trị bí mật/riêng tư lấy từ biến môi trường (GitHub Secrets/Variables)."""
import os

# Google Sheet "Topic – Thanh"
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "1Bm8k7voQeprT_Sa_3p_ye1eep7tNeD8cPwxGVtS5yoE")
SHEET_ARTICLES = "Total bài viết"
SHEET_LEADS = "Leads"
SHEET_RANKING = "Data_Ranking"
SHEET_CLUSTER = "Topic Cluster"

# Search Console property, ví dụ "https://fpt.vn/" hoặc "sc-domain:fpt.vn"
GSC_SITE = os.getenv("GSC_SITE", "sc-domain:fpt.vn")
# GA4 property ID (chỉ là dãy số)
GA4_PROPERTY_ID = os.getenv("GA4_PROPERTY_ID", "")
# Đường dẫn file JSON của service account
CREDENTIALS_FILE = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "credentials.json")

PATH_FILTER = "/tin-tuc/"
YEAR = int(os.getenv("REPORT_YEAR", "2026"))
TEAM_START = "2026-09-01"          # mốc team bắt đầu (đánh dấu trên biểu đồ)
QUERY_RECENT_DAYS = 28             # "truy vấn mới" = có trong 28 ngày gần nhất...
QUERY_TOTAL_DAYS = 90              # ...nhưng không có trong phần còn lại của 90 ngày
GSC_LAG_DAYS = 3                   # GSC thường trễ 2–3 ngày

SITE_URL = "https://fpt.vn"
OUTPUT_HTML = os.getenv("OUTPUT_HTML", "site/index.html")
RAW_DIR = "data/raw"
