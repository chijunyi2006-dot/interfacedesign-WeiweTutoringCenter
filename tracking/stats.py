"""
統計：把 UIEvent（操作紀錄）與 Feedback（意見回饋）整理成統計頁要用的數字。

  - 各頁面：瀏覽次數、訪客數、總停留時間、平均每次停留時間（來自 page_view、page_duration）
  - 功能使用排行：哪些按鈕／連結／搜尋／篩選被用最多次、被多少訪客用過
  - 篩選、搜尋、表單錯誤的細項
  - 意見回饋：各頁有幫助／沒幫助、各組回饋數

「訪客」＝ session_id（同一個瀏覽器分頁一組，關掉分頁就換一組），不是真正的人數。
停留時間：每一段可見時間最多算 30 分鐘，避免分頁開著不管把平均值拉得很誇張。
"""
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta

from django.db.models import Count
from django.utils import timezone

from .models import FEEDBACK_FEATURE_LABELS, FEEDBACK_FEATURES, Feedback, UIEvent

MAX_SEGMENT_MS = 30 * 60 * 1000   # 單段停留時間上限：30 分鐘
# 作業二「各組網站互訪」期間（簡報第 2 頁：11/23～12/4），統計頁有一個按鈕可直接只看這段
VISIT_START = date(2026, 11, 23)
VISIT_END = date(2026, 12, 4)
PERIODS = [("all", "全部"), ("visit", "互訪期間（11/23～12/4）"), ("1", "最近 24 小時"), ("7", "最近 7 天"),
           ("30", "最近 30 天")]
RECENT_EVENTS = 30   # 「最新操作紀錄（從資料庫讀回）」顯示筆數
NON_FEATURE_EVENTS = ("page_view", "page_duration")

PAGE_LABELS = {
    "home": "首頁", "courses": "升學方案總覽", "courses_detail": "課程詳情", "teachers": "師資介紹",
    "rankings": "榜單榮譽", "contact": "聯絡我們", "member": "會員中心", "learning": "雲端學習", "login": "會員登入",
    "ranking": "榜單榮譽", "register": "註冊會員", "account": "帳號設定", "account_history": "歷史紀錄",
    "account_close": "註銷帳號", "account_forgot": "忘記密碼", "faq": "常見問題", "news": "消息公告", "news_detail": "消息內容", "account_detail": "會員帳號頁（舊）",
}
EVENT_LABELS = {
    "page_view": "進入頁面", "page_duration": "停留時間", "nav_click": "點連結", "button_click": "按按鈕",
    "search": "搜尋", "filter_change": "篩選", "form_invalid": "表單填錯", "form_validated": "表單通過驗證",
    "feedback_submit": "送出意見回饋",
}
TARGET_LABELS = {
    "nav_brand": "Logo（回首頁）", "open_dialog": "開啟對話框", "share": "分享", "compare_toggle": "加入／移除比較",
    "compare_open": "開啟方案比較", "filter_reset": "清除篩選條件", "map_tab": "切換地圖分校", "nav_dropdown": "主要課程下拉選單",
    "menu_toggle": "手機版選單", "export_json": "匯出操作紀錄", "button": "其他按鈕", "feedback-submit": "送出回饋按鈕（按下次數，含沒填完的）",
    "feedback-form": "意見回饋（成功送出）", "inquiryDemoForm": "Email 驗證練習表單", "registerForm": "註冊表單", "closeAccountForm": "註銷帳號表單",
    "feedback_satisfied": "回饋處理結果：滿意", "feedback_unsatisfied": "回饋處理結果：不滿意",
    "profileForm": "帳號設定：基本資料", "passwordForm": "帳號設定：更改密碼", "forgotForm": "忘記密碼申請表單", "form": "表單（聯絡我們／登入等）",
    "courseKeyword": "課程搜尋框", "teacherKeyword": "師資搜尋框", "rankKeyword": "榜單搜尋框", "syllabusKeyword": "課綱重點搜尋框", "faqKeyword": "常見問題搜尋框",
    "keyword": "搜尋框", "filter_category": "類別篩選", "filter_department": "科系篩選", "filter_mode": "上課方式篩選",
    "filter_year": "年度篩選", "rank_chart_type": "榜單圖表形式", "page": "頁面",
}
FAQ_LABELS = {   # templates/faq.html 每一題的 id → 統計頁顯示的短名稱
    "q-feedback": "回饋表單在哪填", "q-feedback-fields": "回饋要填哪些資料", "q-student-id": "學號格式不符",
    "q-feedback-again": "要不要重填學號姓名", "q-feedback-history": "追蹤回饋處理進度", "q-feedback-failed": "回饋送出失敗",
    "q-register": "怎麼註冊", "q-forgot": "忘記密碼", "q-login-failed": "帳號或密碼錯誤", "q-change-name": "更改名稱或密碼",
    "q-history": "歷史紀錄記什麼", "q-close-account": "怎麼註銷帳號", "q-closed-login": "已註銷能否恢復",
    "q-find-course": "怎麼找課程", "q-favorite": "收藏在哪看", "q-download": "下載試題要登入", "q-compare": "怎麼比較老師",
    "q-video": "課程影片在哪看", "q-trial": "可以試聽嗎", "q-contact": "怎麼報名或詢問", "q-reply": "諮詢多久回覆",
    "q-mix-mode": "上課方式能混搭嗎", "q-installment": "學費可以分期嗎", "q-tracking": "網站會記錄操作嗎",
    "q-not-working": "按鈕沒反應", "q-mobile": "手機可以用嗎",
}
DIALOG_LABELS = {"lineDialog": "LINE 諮詢", "loginDialog": "需要登入", "forgotDialog": "忘記密碼", "compareDialog": "方案比較"}
FILTER_LABELS = {"category": "類別", "department": "科系", "mode": "上課方式", "year": "年度", "chart_type": "圖表形式"}
REASON_LABELS = {"value_missing": "沒填", "type_mismatch": "格式不符", "pattern_mismatch": "格式不符", "invalid": "其他錯誤"}


def page_label(page_id):
    return PAGE_LABELS.get(page_id, page_id or "（未知）")


def _link_label(prefix, rest):
    """nav_courses_研究所_資訊工程類 → 課程列表（研究所／資訊工程類）；link_courses_3 → 課程詳情 #3"""
    parts = rest.split("_")
    page = parts[0]
    extra = parts[1:]
    if page == "courses" and extra and extra[0].isdigit():
        name = f"課程詳情 #{extra[0]}"
        extra = extra[1:]
        if extra and extra[0] == "favorite":
            name, extra = f"收藏課程 #{parts[1]}", extra[1:]
    elif page in PAGE_LABELS:
        name = page_label(page)
    else:
        return f"{prefix}：{rest}"
    if extra:
        name += "（" + "／".join(extra) + "）"
    return f"{prefix}：{name}"


def target_label(event_type, target_id, dialog=""):
    if target_id == "open_dialog" and dialog:
        if dialog.startswith("teacher-"):
            return "開啟對話框：老師介紹"
        return "開啟對話框：" + DIALOG_LABELS.get(dialog, dialog)
    if target_id.startswith("faq_"):
        return "常見問題：" + FAQ_LABELS.get(target_id[4:], target_id[4:])
    if target_id in TARGET_LABELS:
        return TARGET_LABELS[target_id]
    if target_id.startswith("nav_"):
        return _link_label("導覽列／頁尾", target_id[4:])
    if target_id.startswith("link_"):
        return _link_label("內容連結", target_id[5:])
    return target_id or "（未命名）"


def _seconds(ms):
    return round(ms / 1000, 1)


def format_duration(ms):
    """毫秒 → 「1 分 05 秒」這種給人看的字串"""
    seconds = int(round(ms / 1000))
    if seconds < 60:
        return f"{seconds} 秒"
    minutes, seconds = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes} 分 {seconds:02d} 秒"
    hours, minutes = divmod(minutes, 60)
    return f"{hours} 小時 {minutes:02d} 分"


def _visible_ms(data):
    value = (data or {}).get("visible_ms")
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value <= 0:
        return 0
    return min(value, MAX_SEGMENT_MS)


def _day_start(day):
    """當地（Asia/Taipei）某一天 00:00 的時間。"""
    return timezone.make_aware(datetime.combine(day, time.min))


def filter_events(period, start=None, end=None):
    """依期間篩選。start／end 是日期（含當天），有給就以它為準；否則用 period。"""
    events = UIEvent.objects.all()
    feedback = Feedback.objects.all()
    if period == "visit" and not (start or end):
        start, end = VISIT_START, VISIT_END
    if start or end:
        if start:
            events = events.filter(occurred_at__gte=_day_start(start))
            feedback = feedback.filter(created_at__gte=_day_start(start))
        if end:
            events = events.filter(occurred_at__lt=_day_start(end + timedelta(days=1)))
            feedback = feedback.filter(created_at__lt=_day_start(end + timedelta(days=1)))
    elif period in ("1", "7", "30"):
        since = timezone.now() - timedelta(days=int(period))
        events = events.filter(occurred_at__gte=since)
        feedback = feedback.filter(created_at__gte=since)
    return events, feedback


def build_stats(period="all", start=None, end=None):
    events, feedback = filter_events(period, start, end)

    # ---------- 各頁面：瀏覽、訪客、停留 ----------
    pages = defaultdict(lambda: {"views": 0, "visitors": 0, "total_ms": 0, "segments": 0, "ops": 0})
    for row in events.filter(event_type="page_view").values("page_id").annotate(
            views=Count("id"), visitors=Count("session_id", distinct=True)):
        pages[row["page_id"]].update(views=row["views"], visitors=row["visitors"])
    for page_id, data in events.filter(event_type="page_duration").values_list("page_id", "data").iterator():
        ms = _visible_ms(data)
        if ms:
            pages[page_id]["total_ms"] += ms
            pages[page_id]["segments"] += 1

    # ---------- 功能使用排行 ----------
    feature_qs = events.exclude(event_type__in=NON_FEATURE_EVENTS)
    # 開啟對話框要分是哪一個對話框，所以 open_dialog 另外用 data.dialog 細分
    counts = Counter()
    sessions = defaultdict(set)
    where = defaultdict(Counter)
    for event_type, target_id, page_id, session_id, data in feature_qs.values_list(
            "event_type", "target_id", "page_id", "session_id", "data").iterator():
        dialog = (data or {}).get("dialog", "") if target_id == "open_dialog" else ""
        if isinstance(dialog, str) and dialog.startswith("teacher-"):
            dialog = "teacher-"
        key = (event_type, target_id, dialog if isinstance(dialog, str) else "")
        counts[key] += 1
        sessions[key].add(session_id)
        where[key][page_id] += 1
        pages[page_id]["ops"] += 1          # 各頁面操作次數（簡報統計方向 1）

    feature_rows = []
    for (event_type, target_id, dialog), count in counts.most_common():
        main_page = where[(event_type, target_id, dialog)].most_common(1)[0][0]
        feature_rows.append({
            "event_type": event_type, "event_label": EVENT_LABELS.get(event_type, event_type),
            "target_id": target_id, "label": target_label(event_type, target_id, dialog),
            "count": count, "visitors": len(sessions[(event_type, target_id, dialog)]),
            "main_page": page_label(main_page),
        })

    page_rows = []
    for page_id, p in pages.items():
        avg_ms = p["total_ms"] / p["views"] if p["views"] else 0
        page_rows.append({
            "page_id": page_id, "label": page_label(page_id), "views": p["views"], "visitors": p["visitors"],
            "total_ms": p["total_ms"], "total_text": format_duration(p["total_ms"]),
            "avg_ms": avg_ms, "avg_text": format_duration(avg_ms) if p["views"] else "—",
            "avg_seconds": _seconds(avg_ms), "ops": p["ops"],
        })
    page_rows.sort(key=lambda r: (-r["total_ms"], -r["views"]))


    type_rows = [
        {"event_type": r["event_type"], "label": EVENT_LABELS.get(r["event_type"], r["event_type"]), "count": r["count"]}
        for r in feature_qs.values("event_type").annotate(count=Count("id")).order_by("-count")
    ]

    # ---------- 篩選、搜尋、表單錯誤 ----------
    filter_counter = Counter()
    for data, in events.filter(event_type="filter_change").values_list("data").iterator():
        data = data or {}
        name = data.get("filter_name", "")
        filter_counter[(FILTER_LABELS.get(name, name or "（未知）"), str(data.get("selected_value", "")) or "all")] += 1
    filter_rows = [
        {"filter": f, "value": "全部" if v == "all" else v, "count": c}
        for (f, v), c in filter_counter.most_common(15)
    ]

    search_total = 0
    search_zero = 0
    search_by_box = Counter()
    for target_id, data in events.filter(event_type="search").values_list("target_id", "data").iterator():
        search_total += 1
        search_by_box[target_label("search", target_id)] += 1
        if (data or {}).get("result_count") == 0:
            search_zero += 1
    search_rows = [{"label": k, "count": v} for k, v in search_by_box.most_common()]

    invalid_counter = Counter()
    for target_id, data in events.filter(event_type="form_invalid").values_list("target_id", "data").iterator():
        data = data or {}
        invalid_counter[(target_label("form_invalid", target_id), str(data.get("field", "")),
                         REASON_LABELS.get(data.get("reason"), data.get("reason") or ""))] += 1
    invalid_rows = [{"form": f, "field": fld, "reason": r, "count": c}
                    for (f, fld, r), c in invalid_counter.most_common(10)]

    # ---------- 意見回饋 ----------
    feedback_pages = defaultdict(lambda: {"like": 0, "dislike": 0})
    for row in feedback.values("page_id", "rating").annotate(count=Count("id")):
        feedback_pages[row["page_id"]][row["rating"]] = row["count"]
    feedback_page_rows = []
    for page_id, c in sorted(feedback_pages.items(), key=lambda kv: -(kv[1]["like"] + kv[1]["dislike"])):
        total = c["like"] + c["dislike"]
        feedback_page_rows.append({"label": page_label(page_id), "like": c["like"], "dislike": c["dislike"],
                                   "total": total, "like_rate": round(c["like"] * 100 / total) if total else 0})
    group_rows = [
        {"group": f"第 {r['group_no']:02d} 組" if r["group_no"] else "（舊資料，未填組別）",
         "count": r["count"], "students": r["students"]}
        for r in feedback.values("group_no").annotate(
            count=Count("id"), students=Count("student_id", distinct=True)).order_by("group_no")
    ]

    # 依「本次操作的功能」統計回饋（一則回饋可勾多個功能，所以加總會大於回饋數）
    feature_feedback = {key: {"like": 0, "dislike": 0} for key, _ in FEEDBACK_FEATURES}
    rating_totals = Counter()
    for features, rating in feedback.values_list("features", "rating").iterator():
        rating_totals[rating] += 1
        for key in features or []:
            if key in feature_feedback and rating in ("like", "dislike"):
                feature_feedback[key][rating] += 1
    feedback_feature_rows = []
    for key, c in feature_feedback.items():
        total = c["like"] + c["dislike"]
        if total:
            feedback_feature_rows.append({"label": FEEDBACK_FEATURE_LABELS[key], "like": c["like"], "dislike": c["dislike"],
                                          "total": total, "like_rate": round(c["like"] * 100 / total)})
    feedback_feature_rows.sort(key=lambda r: -r["total"])
    feedback_total = rating_totals["like"] + rating_totals["dislike"]
    feedback_summary = {
        "like": rating_totals["like"], "dislike": rating_totals["dislike"], "total": feedback_total,
        "like_rate": round(rating_totals["like"] * 100 / feedback_total) if feedback_total else 0,
        "students": feedback.exclude(student_id="").values("student_id").distinct().count(),
        "groups": feedback.exclude(group_no=None).values("group_no").distinct().count(),
        # 處理狀況：已處理幾則、會員回覆滿意／不滿意（滿意度＝滿意 ÷ 有回覆的）
        "handled": feedback.exclude(handled_at=None).count(),
        "satisfied": feedback.filter(satisfaction="satisfied").count(),
        "unsatisfied": feedback.filter(satisfaction="unsatisfied").count(),
    }
    replied = feedback_summary["satisfied"] + feedback_summary["unsatisfied"]
    feedback_summary["pending"] = feedback_total - feedback_summary["handled"]
    feedback_summary["satisfaction_rate"] = round(feedback_summary["satisfied"] * 100 / replied) if replied else None

    recent_feedback = list(feedback.order_by("-id")[:30])
    for item in recent_feedback:
        item.page_label = page_label(item.page_id)

    # ---------- 每日趨勢（折線圖）：依台灣時間的日期分組 ----------
    days = defaultdict(lambda: {"ops": 0, "views": 0, "sessions": set()})
    for occurred_at, event_type, session_id in events.values_list("occurred_at", "event_type", "session_id").iterator():
        day = timezone.localtime(occurred_at).date()
        if event_type == "page_view":
            days[day]["views"] += 1
        elif event_type != "page_duration":
            days[day]["ops"] += 1
        days[day]["sessions"].add(session_id)
    feedback_days = Counter(timezone.localtime(t).date() for t in feedback.values_list("created_at", flat=True))
    all_days = sorted(set(days) | set(feedback_days))
    if all_days:   # 補齊中間沒有資料的日期，折線圖才不會跳過
        span = (all_days[-1] - all_days[0]).days
        all_days = [all_days[0] + timedelta(days=i) for i in range(span + 1)] if span <= 120 else all_days
    daily_rows = [{
        "date": day, "label": f"{day.month}/{day.day}", "ops": days[day]["ops"] if day in days else 0,
        "views": days[day]["views"] if day in days else 0,
        "visitors": len(days[day]["sessions"]) if day in days else 0, "feedback": feedback_days.get(day, 0),
    } for day in all_days]

    # ---------- 最新操作紀錄（直接從資料庫讀回，證明點擊與停留都有存進 Neon） ----------
    recent_events = []
    for e in events.order_by("-id")[:RECENT_EVENTS]:
        data = e.data or {}
        if e.event_type == "page_duration":
            detail = "前景停留 " + format_duration(_visible_ms(data) or 0)
        elif e.event_type == "page_view":
            detail = "進入頁面"
        else:
            detail = target_label(e.event_type, e.target_id, data.get("dialog", "") if isinstance(data.get("dialog"), str) else "")
        recent_events.append({
            "id": e.id, "time": e.occurred_at, "session": e.session_id[-6:], "seq": e.seq,
            "type": EVENT_LABELS.get(e.event_type, e.event_type), "page": page_label(e.page_id), "detail": detail,
        })

    total_ms = sum(r["total_ms"] for r in page_rows)
    ops_rows = sorted((r for r in page_rows if r["ops"]), key=lambda r: -r["ops"])
    return {
        "summary": {
            "events": events.count(),
            "visitors": events.values("session_id").distinct().count(),
            "page_views": sum(r["views"] for r in page_rows),
            "feature_uses": sum(r["count"] for r in type_rows),
            "total_time": format_duration(total_ms),
            "feedback": feedback.count(),
        },
        "pages": page_rows,
        "features": feature_rows[:30],
        "feature_total_kinds": len(feature_rows),
        "types": type_rows,
        "filters": filter_rows,
        "search": {"total": search_total, "zero": search_zero, "rows": search_rows},
        "invalid": invalid_rows,
        "feedback_pages": feedback_page_rows,
        "groups": group_rows,
        "recent_feedback": recent_feedback,
        "feedback_summary": feedback_summary,
        "feedback_features": feedback_feature_rows,
        "daily": daily_rows,
        "recent_events": recent_events,
        "charts": {
            # 簡報統計方向：1 各頁面操作次數、2 各功能使用次數、3 各頁面平均停留時間、4 使用者回饋統計；另加每日趨勢折線圖
            "page_ops": {"labels": [r["label"] for r in ops_rows], "values": [r["ops"] for r in ops_rows]},
            "features": {"labels": [r["label"] for r in feature_rows[:10]], "values": [r["count"] for r in feature_rows[:10]]},
            "pages": {"labels": [r["label"] for r in page_rows if r["views"]],
                      "values": [r["avg_seconds"] for r in page_rows if r["views"]]},
            "feedback_features": {"labels": [r["label"] for r in feedback_feature_rows],
                                  "values": [r["total"] for r in feedback_feature_rows]},
            "daily": {"labels": [r["label"] for r in daily_rows], "values": [r["ops"] for r in daily_rows]},
        },
    }
