"""Chạy:  python build.py            -> lấy dữ liệu thật qua API và xuất site/index.html
          python build.py --sample   -> dùng dữ liệu mẫu (không cần quyền Google)
          python build.py --cached   -> dùng lại data/raw/raw.json đã lấy lần trước
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import config  # noqa: E402
from src.transform import build_report  # noqa: E402


def render(report, out_path):
    tpl_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "templates", "report.html")
    with open(tpl_path, encoding="utf-8") as f:
        html = f.read()
    data = json.dumps(report, ensure_ascii=False, default=str).replace("</", "<\\/")
    html = html.replace("/*__DATA__*/null", data)
    # Nhúng Chart.js vào trang để không phụ thuộc CDN
    vendor = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor", "chart.umd.js")
    with open(vendor, encoding="utf-8") as f:
        lib = f.read().replace("</script", "<\\/script")
    html = html.replace('<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.4/dist/chart.umd.min.js"></script>',
                        "<script>" + lib + "</script>")
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Đã xuất {out_path} ({len(html) // 1024} KB)")


def main():
    args = sys.argv[1:]
    if "--sample" in args:
        from src.sample import make_sample
        raw = make_sample()
    elif "--connector" in args:
        from src.connector import load_raw
        raw = load_raw()
    elif "--cached" in args:
        with open(os.path.join(config.RAW_DIR, "raw.json"), encoding="utf-8") as f:
            raw = json.load(f)
    else:
        from src.fetch import fetch_all
        raw = fetch_all()
    now = None
    if raw.get("sample"):
        import datetime as dt
        from src.transform import VN_TZ
        now = dt.datetime(2026, 12, 2, 8, 0, tzinfo=VN_TZ)
    report = build_report(raw, now=now)
    render(report, config.OUTPUT_HTML)


if __name__ == "__main__":
    main()
