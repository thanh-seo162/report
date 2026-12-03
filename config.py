"""Cấu hình report. Giá trị bí mật lấy từ biến môi trường (GitHub Secrets / Variables)."""
import os

# ---- Google Sheet "Topic – Thanh"
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID", "1Bm8k7voQeprT_Sa_3p_ye1eep7tNeD8cPwxGVtS5yoE")
SHEET_ARTICLES = "Total bài viết"
SHEET_LEADS = "Leads"
SHEET_CLUSTER = "Topic Cluster"

# ---- Nguồn Search Console: "ahrefs" (mặc định) hoặc "google"
GSC_SOURCE = os.getenv("GSC_SOURCE", "ahrefs")
AHREFS_API_KEY = os.getenv("AHREFS_API_KEY", "")
AHREFS_PROJECT_ID = int(os.getenv("AHREFS_PROJECT_ID", "7315768"))       # project "FTEL FES" (fpt.vn) đã nối GSC
AHREFS_RT_PROJECT_ID = int(os.getenv("AHREFS_RT_PROJECT_ID", "7315768"))  # Rank Tracker (0 = tắt)
AHREFS_RT_DEVICE = os.getenv("AHREFS_RT_DEVICE", "mobile")
AHREFS_PAGE_LIMIT = 10000     # số trang /tin-tuc/ tối đa mỗi tuần
AHREFS_KW_BATCH = 80          # số từ khóa mỗi lần hỏi ranking
AHREFS_QUERY_LIMIT = 20000    # số truy vấn tối đa (phần "truy vấn mới")
GSC_SITE = os.getenv("GSC_SITE", "sc-domain:fpt.vn")   # chỉ dùng khi GSC_SOURCE=google

# ---- GA4 + Sheets (service account)
GA4_PROPERTY_ID = os.getenv("GA4_PROPERTY_ID", "")
CREDENTIALS_FILE = os.getenv("GOOGLE_APPLICATION_CREDENTIALS", "credentials.json")

# ---- Phân tích
PATH_FILTER = "/tin-tuc/"
YEAR = int(os.getenv("REPORT_YEAR", "2026"))
TEAM_START = "2026-09-01"     # mốc team bắt đầu (đánh dấu trên biểu đồ)
RANK_FROM = "2026-09-01"      # lấy ranking theo tuần kể từ ngày này
GSC_LAG_DAYS = 3              # GSC trễ 2–3 ngày: tuần kết thúc sau (hôm nay - 3) coi là chưa đủ
QUERY_RECENT_DAYS = 28
QUERY_TOTAL_DAYS = 90
INTERNET_GROUPS = ["Internet"]   # các giá trị cột "Nhóm" thuộc tab Internet
AUDIT_WINDOW_WEEKS = 4           # so sánh trước/sau khi audit

SITE_URL = "https://fpt.vn"
OUTPUT_HTML = os.environ.get("OUTPUT_HTML", "docs/index.html")
RAW_DIR = "data/raw"
