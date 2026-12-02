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
                 "modem wifi", "kiểm tra tốc độ mạng", "wifi yếu", "lắp mạng cáp quang", "ping là gì",
                 "so sánh wifi 6 và wifi 7", "cáp quang và adsl khác nhau", "top router wifi tốt nhất", "lỗi wifi không vào được mạng",
                 "băng thông là gì", "modem và router khác nhau"],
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
        pic = "Bao Tran (đã nghỉ)" if deadline < dt.date(2026, 10, 5) and rnd.random() < 0.3 else rnd.choice(PICS[:4] if deadline < dt.date(2026, 10, 15) else PICS)
        rows.append([g, rnd.choice(ASSIGNERS), kw, rnd.choice(["New"] * 4 + ["Audit"]), pic,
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

    # ---------------- GSC (mô phỏng theo ngày rồi gộp theo tuần ISO)
    gsc_end = today - dt.timedelta(days=1)
    full_end = today - dt.timedelta(days=config.GSC_LAG_DAYS)
    page_w, blog_w, site_w, kw_w = {}, {}, {}, {}
    page_m, blog_m, site_m = {}, {}, {}
    rank_from = dt.date.fromisoformat(config.RANK_FROM)
    url_kw = {}
    for url, pub, q, sv, kw, g in pages:
        url_kw[url] = kw
        d = max(pub, dt.date(2026, 1, 1))
        base = (sv or 200) * q * 0.9
        while d <= gsc_end:
            age = (d - pub).days
            ramp = min(1, age / 45)
            partial = 0.55 if d > full_end else 1      # dữ liệu mấy ngày cuối chưa đủ
            imp = max(0, base * ramp * (1.25 if d.weekday() < 5 else 0.8) * rnd.uniform(0.6, 1.4)) * partial
            pos = max(1.2, 40 - 30 * q * ramp + rnd.uniform(-3, 3))
            clk = imp * max(0.002, 0.32 / pos ** 0.95) * rnd.uniform(0.5, 1.3) * (0.4 if q > 0.85 else 1)
            wk = iso_week(d)
            mk = f"{d.year}-{d.month:02d}"
            for acc in (page_w.setdefault((wk, url), [0, 0, 0]), blog_w.setdefault(wk, [0, 0, 0]),
                        page_m.setdefault((mk, url), [0, 0, 0]), blog_m.setdefault(mk, [0, 0, 0])):
                acc[0] += clk; acc[1] += imp; acc[2] += pos * imp
            sm = site_m.setdefault(mk, [0, 0, 0]); sw = site_w.setdefault(wk, [0, 0, 0])
            for acc in (sm, sw):
                acc[0] += clk; acc[1] += imp; acc[2] += pos * imp
            if d >= rank_from - dt.timedelta(days=7) and "bai-cu" not in url:
                kpos = max(1.0, pos * 0.55 - 3 + rnd.uniform(-1, 1))
                a = kw_w.setdefault((wk, kw), [url, 0, 0, 0])
                a[1] += clk * 0.4; a[2] += imp * 0.3; a[3] += kpos * imp * 0.3
            d += dt.timedelta(days=1)
    # phần còn lại của toàn site: cộng thêm mỗi ngày một lượng nền
    d = dt.date(2026, 1, 1)
    while d <= gsc_end:
        m = rnd.uniform(0.9, 1.1) * (0.55 if d > full_end else 1) * (1.15 if d.weekday() < 5 else 0.8)
        for acc in (site_w[iso_week(d)], site_m[f"{d.year}-{d.month:02d}"]):
            acc[0] += 52000 * m; acc[1] += 2150000 * m; acc[2] += 9.5 * 2150000 * m
        d += dt.timedelta(days=1)

    def wrow(dct):
        return [[k, round(v[0]), round(v[1]), v[2] / v[1] if v[1] else None] for k, v in sorted(dct.items()) if v[1] > 0]
    kw_rows = [[wk, kw, v[0], round(v[1]), round(v[2]), v[3] / v[2]] for (wk, kw), v in kw_w.items() if v[2] >= 1]
    queries = {"recent": [], "previous": []}
    recent_start = gsc_end - dt.timedelta(days=config.QUERY_RECENT_DAYS - 1)
    total_start = gsc_end - dt.timedelta(days=config.QUERY_TOTAL_DAYS - 1)
    for url, pub, q, sv, kw, g in pages:
        if pub > gsc_end - dt.timedelta(days=10):
            continue
        base = (sv or 200) * q * 0.9
        for j in range(rnd.randint(2, 7)):
            qy = kw if j == 0 else f"{kw} {rnd.choice(['là gì', 'ở đâu', 'cách', 'fpt', 'giá rẻ', 'iphone', 'android', 'tại nhà', 'miễn phí'])}"
            imp = base * 28 * rnd.uniform(0.05, 0.6) / (j + 1)
            pos = max(1, 40 - 30 * q + rnd.uniform(-5, 8))
            queries["recent"].append([qy, url, round(imp * 0.3 / pos), round(imp), pos])
            if not (pub > total_start or rnd.random() < 0.15):
                queries["previous"].append([qy, url, round(imp * 0.6 / pos), round(imp * 2.1), pos + rnd.uniform(-2, 4)])
    queries["recent_range"] = [str(recent_start), str(gsc_end)]
    gsc = {"site_weekly": wrow(site_w), "blog_weekly": wrow(blog_w), "site_monthly": wrow(site_m), "blog_monthly": wrow(blog_m),
           "page_monthly": [[mk, u, round(v[0]), round(v[1]), v[2] / v[1]] for (mk, u), v in page_m.items() if v[1] >= 1],
           "page_weekly": [[wk, u, round(v[0]), round(v[1]), v[2] / v[1]] for (wk, u), v in page_w.items() if v[1] >= 1],
           "kw_weekly": kw_rows, "queries": queries, "end": str(gsc_end)}

    # ---------------- Rank Tracker (một phần từ khóa được theo dõi)
    tracked = {kw for url, pub, q, sv, kw, g in pages if rnd.random() < 0.3 and "bài cũ" not in kw}
    rt = []
    for (wk, kw), v in kw_w.items():
        if kw in tracked and v[2] >= 1:
            rt.append([wk, kw, max(1, round(v[3] / v[2] + rnd.uniform(-2, 2))), v[0]])

    # ---------------- GA4
    ga_rows = []
    for (w, u), v in page_w.items():
        if w.startswith("2025"):
            continue
        sess = v[0] * rnd.uniform(1.05, 1.5)
        if sess < 1:
            continue
        ga_rows.append([w.replace("-W", ""), u.replace(config.SITE_URL, ""), round(sess), round(sess * 0.92),
                        round(sess * rnd.uniform(1.1, 1.6)), round(sess * rnd.uniform(25, 70)),
                        round(sess * rnd.uniform(0, 0.03) * (2.5 if "wifi" in u or "mang" in u else 1))])
    ga_mrows = []
    for (mk, u), v in page_m.items():
        sess = v[0] * rnd.uniform(1.05, 1.5)
        if sess < 1:
            continue
        ga_mrows.append([mk.replace("-", ""), u.replace(config.SITE_URL, ""), round(sess), round(sess * 0.92),
                         round(sess * rnd.uniform(1.1, 1.6)), round(sess * rnd.uniform(25, 70)),
                         round(sess * rnd.uniform(0, 0.03) * (2.5 if "wifi" in u or "mang" in u else 1))])
    site_macc = defaultdict(lambda: [0] * 5)
    for r in ga_mrows:
        for j in range(5):
            site_macc[r[0]][j] += r[2 + j]
    site_mrows = []
    for mk, v in sorted(site_macc.items()):
        y, mo = int(mk[:4]), int(mk[4:])
        days = ((dt.date(y + (mo == 12), mo % 12 + 1, 1) - dt.date(y, mo, 1)).days if (y, mo) != (today.year, today.month) else today.day - 1)
        base = [58500, 47000, 140000, 58500 * 75, 1310]
        site_mrows.append([mk] + [round(v[j] + base[j] * days * rnd.uniform(0.95, 1.05)) for j in range(5)])
    site_acc = defaultdict(lambda: [0] * 5)
    for r in ga_rows:
        for j in range(5):
            site_acc[r[0]][j] += r[2 + j]
    site_rows = []
    for wk, v in sorted(site_acc.items()):
        m = rnd.uniform(0.95, 1.05)
        base = [410000, 330000, 980000, 410000 * 75, 9200]
        site_rows.append([wk] + [round(v[j] + base[j] * m) for j in range(5)])
    ga4 = {"columns": ["isoYearIsoWeek", "landingPage", "sessions", "totalUsers", "screenPageViews",
                       "userEngagementDuration", "keyEvents"], "rows": ga_rows,
           "site_columns": ["isoYearIsoWeek", "sessions", "totalUsers", "screenPageViews", "userEngagementDuration", "keyEvents"],
           "site_rows": site_rows, "month_rows": ga_mrows, "site_month_rows": site_mrows}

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

    return {"sheets": {config.SHEET_ARTICLES: rows, config.SHEET_LEADS: leads, config.SHEET_CLUSTER: cluster},
            "gsc": gsc, "rank_tracker": rt, "ga4": ga4, "today": str(today),
            "fetched_at": dt.datetime(2026, 12, 2, 1, 0).isoformat() + "Z", "sample": True}


def iso_week(d):
    y, w, _ = d.isocalendar()
    return f"{y}-W{w:02d}"


def week_end(wk):
    y, w = wk.split("-W")
    return dt.date.fromisocalendar(int(y), int(w), 7)
