"""Sinh dữ liệu MẪU có cùng cấu trúc với dữ liệu thật, để xem thử giao diện khi chưa có quyền API."""
import datetime as dt
import random
from collections import defaultdict

import config

GROUPS = ["Internet", "Camera", "Thủ thuật", "Hình nền", "Truyền hình", "Game", "Công nghệ"]
PICS = ["Hong Ngoc", "Tran Thi Luong", "Minh Anh", "Quoc Bao", "Thu Ha"]
ASSIGNERS = ["Thuy Thanh", "Thanh"]
TOPICS = {
    "Internet": ["usb wifi", "tivi không kết nối được wifi", "cách đổi mật khẩu wifi", "wifi 7 là gì", "mesh wifi",
                 "modem wifi", "kiểm tra tốc độ mạng", "wifi yếu", "lắp mạng cáp quang", "ping là gì"],
    "Camera": ["camera không nhận thẻ nhớ", "camera imou bị ngược hình ảnh", "camera 360", "camera ngoài trời",
               "cách xem camera trên điện thoại", "camera wifi"],
    "Thủ thuật": ["up ảnh từ album lên locket", "cách quay màn hình iphone", "chụp màn hình máy tính",
                  "xóa trang trắng trong word", "đổi tên zalo"],
    "Hình nền": ["hình ảnh trung thu đẹp nhất", "hình nền iphone 18 pro max", "hình nền noel", "hình nền tết 2027",
                 "hình nền máy tính 4k"],
    "Truyền hình": ["xem bóng đá trực tiếp", "lịch thi đấu ngoại hạng anh", "kênh vtv3", "xem phim trên tivi"],
    "Game": ["code liên quân", "cấu hình chơi game", "game offline hay", "ping cao khi chơi game"],
    "Công nghệ": ["ai là gì", "iot là gì", "website là gì", "chatgpt là gì", "5g là gì"],
}
STATUS_W = [("Đã duyệt", 78), ("Cần sửa", 6), ("Đợi duyệt", 5), ("Đã order", 8), ("Đã sửa", 3)]
CHECKS = ["2/12", "30/11", "23/11", "16/11", "9/11", "4/11", "22/10", "19/10", "13/10", "01/10"]


def _slug(s):
    import unicodedata
    s = unicodedata.normalize("NFD", s.replace("đ", "d"))
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return "-".join("".join(c if c.isalnum() else " " for c in s.lower()).split())


def _fmt(n):
    return f"{int(n):,}".replace(",", ".")


def make_sample(today=dt.date(2026, 12, 2), seed=7):
    rnd = random.Random(seed)
    articles, n = [], 0
    for g, kws in TOPICS.items():
        for base in kws:
            for variant in range(rnd.randint(4, 9)):
                n += 1
                kw = base if variant == 0 else f"{base} {rnd.choice(['là gì', 'cách', '2026', 'tốt nhất', 'giá', 'mới nhất', 'hướng dẫn', 'nguyên nhân', 'có tốt không'])}"
                articles.append((g, kw, 15300 + n))
    rnd.shuffle(articles)

    header = ["Nhóm", "Người giao", "Keywords", "Type", "PIC", "Deadline", "Link docs", "Note", "Trạng thái",
              "URL xuất bản", "Ngày xuất bản", "Tuần", "Link GA4", "SV", "Traffic tháng", "Tháng"] + CHECKS
    rows = [header]
    pages = []
    statuses = [s for s, w in STATUS_W for _ in range(w)]
    for i, (g, kw, pid) in enumerate(articles):
        deadline = dt.date(2026, 9, 1) + dt.timedelta(days=int(i / len(articles) * 92) + rnd.randint(0, 3))
        st = rnd.choice(statuses) if deadline < dt.date(2026, 11, 10) else rnd.choice(
            ["Đã order", "Đợi duyệt", "Cần sửa", "Đã duyệt", "Đã sửa", "Đã order"])
        published = st in ("Đã duyệt", "Đã sửa") and deadline < today
        pub = deadline + dt.timedelta(days=rnd.randint(1, 5)) if published else None
        if pub and pub >= today:
            pub = today - dt.timedelta(days=1)
        url = f"{config.SITE_URL}{config.PATH_FILTER}{_slug(kw)}-{pid}.html" if published else ""
        sv = rnd.choice([0, 90, 150, 300, 450, 800, 1300, 2400, 5400, 9900])
        quality = rnd.random()
        ranks, cur = [], None
        for c in reversed(CHECKS[1:]):  # cũ -> mới
            d, m = map(int, c.split("/"))
            cdate = dt.date(2026, m, d)
            if not pub or cdate < pub + dt.timedelta(days=5):
                ranks.append("n/a")
                continue
            if cur is None:
                cur = rnd.randint(8, 60) if quality > 0.25 else None
            elif quality > 0.25:
                cur = max(1, min(100, cur + rnd.randint(-6, 3) if quality > 0.55 else cur + rnd.randint(-3, 5)))
            ranks.append(str(cur) if cur else "n/a")
        ranks = [""] + list(reversed(ranks))  # cột 2/12 chưa nhập
        rows.append([g, rnd.choice(ASSIGNERS), kw, rnd.choice(["New"] * 4 + ["Audit"]), rnd.choice(PICS),
                     deadline.strftime("%d/%m/%Y"), "", "", st, url,
                     pub.strftime("%d/%m/%Y") if pub else "", str(pub.isocalendar()[1]) if pub else "",
                     url.replace(config.SITE_URL, ""), _fmt(sv) if sv else "",
                     _fmt(rnd.randint(0, 2000) * quality) if pub else "", str(pub.month) if pub else ""] + ranks)
        if pub:
            pages.append((url, pub, quality, sv, kw, g))

    # Bài cũ (trước khi team bắt đầu)
    for k in range(120):
        pub = dt.date(2025, 1, 1) + dt.timedelta(days=rnd.randint(0, 600))
        if pub >= dt.date(2026, 9, 1):
            pub = dt.date(2026, 8, rnd.randint(1, 28))
        pages.append((f"{config.SITE_URL}{config.PATH_FILTER}bai-cu-{k}-{14000 + k}.html", pub,
                      rnd.random() * 0.8, rnd.choice([100, 500, 1000]), f"bài cũ {k}", "Khác"))

    # ---------------- GSC
    end = today - dt.timedelta(days=config.GSC_LAG_DAYS)
    daily, weekly = {}, {}
    pq_recent, pq_prev = [], []
    recent_start = end - dt.timedelta(days=config.QUERY_RECENT_DAYS - 1)
    total_start = end - dt.timedelta(days=config.QUERY_TOTAL_DAYS - 1)
    for url, pub, q, sv, kw, g in pages:
        d = max(pub, dt.date(2026, 1, 1))
        base = (sv or 200) * q * 0.9
        while d <= end:
            age = (d - pub).days
            ramp = min(1, age / 45)
            season = 1.25 if d.weekday() < 5 else 0.8
            imp = max(0, base * ramp * season * rnd.uniform(0.6, 1.4))
            pos = max(1.2, 40 - 30 * q * ramp + rnd.uniform(-3, 3))
            ctr = max(0.002, 0.32 / pos ** 0.95) * rnd.uniform(0.5, 1.3) * (0.4 if q > 0.85 else 1)
            clk = imp * ctr
            dd = daily.setdefault(str(d), [0, 0, 0])
            dd[0] += clk; dd[1] += imp; dd[2] += pos * imp
            iy, iw, _ = d.isocalendar()
            wk = weekly.setdefault((f"{iy}-W{iw:02d}", url), [0, 0, 0])
            wk[0] += clk; wk[1] += imp; wk[2] += pos * imp
            d += dt.timedelta(days=1)
        # truy vấn
        if pub < end - dt.timedelta(days=10):
            for j in range(rnd.randint(2, 7)):
                qy = kw if j == 0 else f"{kw} {rnd.choice(['là gì', 'ở đâu', 'cách', 'fpt', 'giá rẻ', 'iphone', 'android', 'tại nhà', 'miễn phí'])}"
                imp = base * 28 * rnd.uniform(0.05, 0.6) / (j + 1)
                pos = max(1, 40 - 30 * q + rnd.uniform(-5, 8))
                row = [url, qy, round(imp * 0.3 / pos), round(imp), pos]
                new = pub > total_start or rnd.random() < 0.15
                pq_recent.append(row)
                if not new:
                    pq_prev.append([url, qy, round(row[2] * 2.2), round(row[3] * 2.1), pos + rnd.uniform(-2, 4)])

    daily_site = []
    for k, v in sorted(daily.items()):
        d = dt.date.fromisoformat(k)
        mult = rnd.uniform(0.95, 1.05)
        c = v[0] + 52000 * mult * (1.2 if d.weekday() < 5 else 0.75)
        i = v[1] + 2100000 * mult * (1.15 if d.weekday() < 5 else 0.8)
        daily_site.append([k, round(c), round(i), (v[2] + 9.5 * (i - v[1])) / i])
    gsc = {
        "daily_site": daily_site,
        "daily": [[k, round(v[0]), round(v[1]), v[2] / v[1] if v[1] else 0] for k, v in sorted(daily.items())],
        "weekly_page": [[w, u, round(v[0]), round(v[1]), v[2] / v[1] if v[1] else 0]
                        for (w, u), v in weekly.items() if v[1] >= 1],
        "page_query": {"recent": pq_recent, "previous": pq_prev},
        "range": ["2026-01-01", str(end)], "recent_range": [str(recent_start), str(end)],
    }

    # ---------------- GA4
    ga_rows = []
    for (w, u), v in weekly.items():
        if w.startswith("2025"):
            continue
        sess = v[0] * rnd.uniform(1.05, 1.5)
        if sess < 1:
            continue
        ga_rows.append([w.replace("-W", ""), u.replace(config.SITE_URL, ""), round(sess), round(sess * 0.92),
                        round(sess * rnd.uniform(1.1, 1.6)), round(sess * rnd.uniform(25, 70)),
                        round(sess * rnd.uniform(0, 0.03) * (2.5 if "Internet" in u or "wifi" in u else 1))])
    site_w = defaultdict(lambda: [0] * 5)
    for r in ga_rows:
        for j in range(5):
            site_w[r[0]][j] += r[2 + j]
    site_rows = []
    for wk, v in sorted(site_w.items()):
        m = rnd.uniform(0.95, 1.05)
        base = [410000, 330000, 980000, 410000 * 75, 9200]
        site_rows.append([wk] + [round(v[j] + base[j] * m) for j in range(5)])
    ga4 = {"site_columns": ["isoYearIsoWeek", "sessions", "totalUsers", "screenPageViews", "userEngagementDuration", "keyEvents"],
           "site_rows": site_rows, "columns": ["isoYearIsoWeek", "landingPage", "sessions", "totalUsers", "screenPageViews",
                       "userEngagementDuration", "keyEvents"], "rows": ga_rows}

    # ---------------- Leads
    leads = [["Applied filters:\nDate is on or after 09/21/2026 and is before 11/09/2026\n(DỮ LIỆU MẪU)"], [],
             ["Final Url", "Total KHTN", "Đơn Thành Công", "Đơn Hoàn Tất", "% Đơn Thành Công", "% Online / Leads",
              "% Đơn Hoàn Tất", "AVG KHTN", "AVG Gross", "AVG Online"], ["", "7,915", "1,471", "1,001", "19%"],
             ["fpt.vn/vi", "1,301", "156", "116", "12%", "9%", "74%"],
             ["fpt.vn/lap-mang-wifi", "670", "211", "141", "31%", "21%", "67%"]]
    for url, pub, q, sv, kw, g in pages:
        if g in ("Internet", "Truyền hình", "Camera") and rnd.random() < 0.55:
            k = max(1, round(q * rnd.uniform(1, 40)))
            ok = round(k * rnd.uniform(0.05, 0.35))
            leads.append([url.replace("https://", ""), f"{k:,}", f"{ok:,}", f"{round(ok * 0.7):,}",
                          f"{round(ok / k * 100)}%", "", "70%"])

    cluster = [["Mã topic", "Nhóm chủ đề", "Topic (KW chính)", "Vai trò", "Keyword", "SV VN / tháng", "KD",
                "Parent topic", "Nguồn", "Tổng SV topic", "Số KW trong topic"]]
    for i, (g, kws) in enumerate(TOPICS.items()):
        for j, kw in enumerate(kws):
            cluster.append([f"T{i:02d}{j}", g, kws[0], "KW chính" if j == 0 else "KW phụ", kw, "1.000", "5",
                            kws[0], "Mẫu", "5.000", str(len(kws))])
    for j in range(25):
        cluster.append([f"T9{j}", "Chưa viết", f"chủ đề mới {j}", "KW chính", f"chủ đề mới {j}", "500", "3", "",
                        "Mẫu", "500", "1"])

    return {"sheets": {config.SHEET_ARTICLES: rows, config.SHEET_LEADS: leads, config.SHEET_RANKING: [],
                       config.SHEET_CLUSTER: cluster},
            "gsc": gsc, "ga4": ga4, "fetched_at": dt.datetime(2026, 12, 2, 1, 0).isoformat() + "Z", "sample": True}
