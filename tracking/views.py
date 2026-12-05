"""
接收前端資料的兩個 API（都只收 POST、都要 CSRF token）：
  POST /api/events/    ← static/js/tracker.js 每記一筆就送一筆
  POST /api/feedback/  ← static/js/feedback.js 送出意見回饋（學號、姓名、組別必填）
統計頁（只有管理員）：GET /stats/、/stats/feedback.csv、/stats/events.csv
成功回 {"success": true, "id": 紀錄編號}；失敗回 {"success": false, "message": 原因} 與 400。
"""
import csv
import json
import re

from django.contrib import messages
from django.contrib.admin.views.decorators import staff_member_required
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import JsonResponse, StreamingHttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import csrf_protect

from .models import FEEDBACK_FEATURE_LABELS, Feedback, UIEvent
from .stats import PERIODS, build_stats, filter_events, page_label

REQUIRED_EVENT_FIELDS = ["event_id", "session_id", "seq", "event_type", "page_id", "occurred_at"]
# data 白名單（與 tracker.js 的 ALLOWED_FIELDS、《tracker事件與欄位定義.md》第 5 節一致）。
# 後端再過濾一次：就算有人繞過前端直接 POST，也不會把姓名、電話等多餘欄位存進資料庫。
DATA_FIELDS = {"result_count", "keyword_length", "filter_name", "selected_value",
               "visible_ms", "reason", "dialog", "field", "rating"}
MAX_DATA_TEXT = 60           # 字串值最多 60 字（與前端 cleanData 相同）
MAX_SEQ = 2_147_483_647      # PostgreSQL integer 上限，超過會讓 Neon 回 500
STUDENT_ID_PATTERN = re.compile(r"^[A-Z][A-Z0-9]{8}$")  # 9 碼、第一碼是英文字母，例：B11317000（存成大寫）
STUDENT_ID_ERROR = "學號格式不符（需為 9 碼，第一碼為英文字母，例如 B11317000）"
MAX_NAME_LENGTH = 30
MAX_GROUP_NO = 99
FEEDBACK_PAGES = {"home", "courses", "courses_detail", "teachers", "rankings", "contact", "member", "learning", "login"}
MAX_EVENT_BYTES = 10_000     # 一筆事件只有幾百 bytes，擋掉異常大的請求
MAX_FEEDBACK_BYTES = 30_000  # 意見最多 2000 字；中文在 JSON 裡最多 6 bytes/字，留足空間


def _error(message, status=400):
    return JsonResponse({"success": False, "message": message}, status=status)


def _parse_json_object(request, limit):
    """回傳 (dict, None) 或 (None, 錯誤回應)。"""
    if len(request.body) > limit:
        return None, _error("資料過大", 413)
    try:
        payload = json.loads(request.body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None, _error("JSON 格式錯誤")
    if not isinstance(payload, dict):
        return None, _error("資料格式錯誤")
    return payload, None


def _text(value, limit):
    """轉成字串、去掉 PostgreSQL 不接受的 NUL 字元，再截到欄位長度。"""
    return str(value).replace("\x00", "").strip()[:limit]


def _clean_data(data):
    """只留白名單欄位；值只接受字串、整數、小數、布林，其餘（巢狀物件、陣列）丟掉。"""
    cleaned = {}
    for key, value in data.items():
        if key not in DATA_FIELDS or value is None:
            continue
        if isinstance(value, str):
            cleaned[key] = _text(value, MAX_DATA_TEXT)
        elif isinstance(value, (bool, int, float)):
            cleaned[key] = value
    return cleaned


@require_POST
@csrf_protect
def receive_event(request):
    payload, error = _parse_json_object(request, MAX_EVENT_BYTES)
    if error:
        return error

    missing = [name for name in REQUIRED_EVENT_FIELDS
               if payload.get(name) is None or _text(payload[name], 1000) == ""]
    if missing:
        return _error("缺少必要欄位：" + "、".join(missing))

    try:
        occurred_at = parse_datetime(str(payload["occurred_at"]))
    except ValueError:  # 格式像 ISO 但日期不存在，例如 2026-13-40
        occurred_at = None
    if occurred_at is None or occurred_at.tzinfo is None:
        return _error("occurred_at 必須是含時區的 ISO 時間")

    seq = payload["seq"]
    if isinstance(seq, str) and seq.strip().isdigit():  # 容許 "2" 這種字串數字
        seq = int(seq)
    if isinstance(seq, bool) or not isinstance(seq, int) or not 0 <= seq <= MAX_SEQ:
        return _error("seq 必須是 0 以上的整數")

    data = payload.get("data")
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return _error("data 必須是 JSON 物件")
    data = _clean_data(data)

    event_id = _text(payload["event_id"], 64)
    existing = UIEvent.objects.filter(event_id=event_id).first()
    if existing:  # 前端重送同一筆：視為成功，不重複寫入
        return JsonResponse({"success": True, "message": "事件已存在", "id": existing.id})

    try:
        with transaction.atomic():  # 兩個請求同時送同一筆時，由資料庫的 unique 擋下
            record = UIEvent.objects.create(
                event_id=event_id,
                session_id=_text(payload["session_id"], 64),
                seq=seq,
                event_type=_text(payload["event_type"], 40),
                page_id=_text(payload["page_id"], 100),
                target_id=_text(payload.get("target_id") or "", 200),
                occurred_at=occurred_at,
                ui_version=_text(payload.get("ui_version") or "", 20),
                test_phase=_text(payload.get("test_phase") or "", 40),
                data=data,
            )
    except IntegrityError:
        record = UIEvent.objects.get(event_id=event_id)
        return JsonResponse({"success": True, "message": "事件已存在", "id": record.id})

    return JsonResponse({"success": True, "message": "事件已儲存", "id": record.id})


@require_POST
@csrf_protect
def receive_feedback(request):
    payload, error = _parse_json_object(request, MAX_FEEDBACK_BYTES)
    if error:
        return error

    page_id = payload.get("page_id")
    rating = payload.get("rating")
    comment = payload.get("comment")

    # 學號、姓名、組別：三個都必填
    student_id = payload.get("student_id")
    name = payload.get("name")
    group_no = payload.get("group_no")
    if not isinstance(student_id, str) or not student_id.strip():
        return _error("請填寫學號")
    student_id = student_id.strip().upper()
    if not STUDENT_ID_PATTERN.match(student_id):
        return _error(STUDENT_ID_ERROR)
    if not isinstance(name, str):
        return _error("請填寫姓名")
    name = name.replace("\x00", "").strip()
    if not name:
        return _error("請填寫姓名")
    if len(name) > MAX_NAME_LENGTH:
        return _error(f"姓名不可超過 {MAX_NAME_LENGTH} 字")
    if isinstance(group_no, str) and group_no.strip().isdigit():   # 容許 "01" 這種字串
        group_no = int(group_no)
    if isinstance(group_no, bool) or not isinstance(group_no, int) or not 1 <= group_no <= MAX_GROUP_NO:
        return _error(f"請填寫組別（1～{MAX_GROUP_NO} 的數字）")

    # 本次操作的功能：至少勾一個，只收 FEEDBACK_FEATURES 裡的代碼（重複的只算一次、依清單順序存）
    features = payload.get("features")
    if not isinstance(features, list) or not features:
        return _error("請至少勾選一個本次操作的功能")
    if any(not isinstance(key, str) or key not in FEEDBACK_FEATURE_LABELS for key in features):
        return _error("操作的功能選項不正確")
    features = [key for key in FEEDBACK_FEATURE_LABELS if key in set(features)]

    if not isinstance(page_id, str) or page_id not in FEEDBACK_PAGES:  # 先確認是字串：陣列放進 set 比對會丟 TypeError
        return _error("頁面識別碼錯誤")
    if rating not in ("like", "dislike"):
        return _error("請選擇有幫助或沒幫助")
    if not isinstance(comment, str):
        return _error("請填寫意見")
    comment = comment.replace("\x00", "").strip()
    if not comment:
        return _error("請填寫意見")
    if len(comment) > 2000:
        return _error("意見不可超過 2000 字")

    user = request.user if request.user.is_authenticated else None
    record = Feedback.objects.create(user=user, student_id=student_id, name=name, group_no=group_no,
                                     page_id=page_id, rating=rating, comment=comment, features=features)
    # 回傳收據需要的資料：前端顯示成可截圖的「回饋紀錄」，作為互訪佐證
    return JsonResponse({
        "success": True, "message": "感謝你的回饋，意見已儲存！", "id": record.id,
        "created_at": timezone.localtime(record.created_at).strftime("%Y-%m-%d %H:%M"),
        "features": [FEEDBACK_FEATURE_LABELS[key] for key in features],
    })


# =========================================================
# 統計頁（只有管理員能看）：GET /stats/、/stats/feedback.csv、/stats/events.csv
# =========================================================

def _filters(request):
    """網址參數：period（全部／互訪期間／最近 N 天）或 start、end（YYYY-MM-DD，含當天）。"""
    from datetime import date

    def parse(name):
        try:
            return date.fromisoformat(request.GET.get(name, ""))
        except ValueError:
            return None

    period = request.GET.get("period", "all")
    if period not in dict(PERIODS):
        period = "all"
    start, end = parse("start"), parse("end")
    if start and end and start > end:
        start, end = end, start
    if start or end:
        period = "custom"
    return period, start, end


def _query(period, start, end):
    """下載 CSV 的連結要帶著同樣的篩選條件"""
    if period == "custom":
        parts = [f"start={start.isoformat()}" if start else "", f"end={end.isoformat()}" if end else ""]
        return "&".join(p for p in parts if p)
    return f"period={period}"


@staff_member_required
def stats_dashboard(request):
    period, start, end = _filters(request)
    context = build_stats(period, start, end)
    context.update(period=period, periods=PERIODS, start=start, end=end, query=_query(period, start, end),
                   generated_at=timezone.localtime())
    return render(request, "stats.html", context)


class _Echo:
    def write(self, value):
        return value


def _csv_response(filename, header, rows):
    writer = csv.writer(_Echo())

    def generate():
        yield "\ufeff"                      # BOM：讓 Excel 正確顯示中文
        yield writer.writerow(header)
        for row in rows:
            yield writer.writerow(row)

    response = StreamingHttpResponse(generate(), content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _local(dt):
    return timezone.localtime(dt).strftime("%Y-%m-%d %H:%M:%S")


@staff_member_required
def stats_feedback_csv(request):
    _, feedback = filter_events(*_filters(request))
    rows = (
        (f.id, f.group_no or "", f.student_id, f.name, f.features_label, page_label(f.page_id),
         f.get_rating_display(), f.comment, _local(f.created_at), f.status_label, f.handled_note,
         f.get_satisfaction_display() if f.satisfaction else "")
        for f in feedback.order_by("id").iterator()
    )
    return _csv_response("feedback.csv", ["編號", "組別", "學號", "姓名", "操作的功能", "頁面", "評價", "意見", "送出時間",
                                          "處理狀態", "處理說明", "會員滿意度"], rows)


@staff_member_required
def stats_events_csv(request):
    events, _ = filter_events(*_filters(request))
    rows = (
        (e.id, e.session_id, e.seq, e.event_type, e.page_id, e.target_id, _local(e.occurred_at),
         json.dumps(e.data, ensure_ascii=False), e.ui_version, e.test_phase)
        for e in events.order_by("id").iterator()
    )
    return _csv_response("events.csv", ["編號", "訪客(session)", "順序", "事件種類", "頁面", "元件", "發生時間", "附加資料", "介面版本", "測試階段"], rows)


@staff_member_required
def stats_summary_csv(request):
    """統計摘要：簡報要的四項統計＋每日趨勢，一份 CSV 分段列出，可直接貼到 Excel／PPT 做圖。"""
    stats = build_stats(*_filters(request))

    def rows():
        yield ["【1. 各頁面操作次數與 3. 各頁面平均停留時間】"]
        yield ["頁面", "瀏覽次數", "訪客數", "操作次數", "總停留秒數", "平均每次停留秒數"]
        for r in stats["pages"]:
            yield [r["label"], r["views"], r["visitors"], r["ops"], round(r["total_ms"] / 1000, 1), r["avg_seconds"]]
        yield []
        yield ["【2. 各功能使用次數】"]
        yield ["名次", "功能", "種類", "最常在哪頁使用", "使用次數", "使用訪客數"]
        for i, r in enumerate(stats["features"], 1):
            yield [i, r["label"], r["event_label"], r["main_page"], r["count"], r["visitors"]]
        yield []
        yield ["【4. 使用者回饋統計】"]
        fs = stats["feedback_summary"]
        yield ["回饋數", "有幫助", "沒幫助", "有幫助比例(%)", "填寫人數", "組數", "已處理", "處理中", "滿意", "不滿意"]
        yield [fs["total"], fs["like"], fs["dislike"], fs["like_rate"], fs["students"], fs["groups"],
               fs["handled"], fs["pending"], fs["satisfied"], fs["unsatisfied"]]
        yield ["操作的功能", "有幫助", "沒幫助", "合計", "有幫助比例(%)"]
        for r in stats["feedback_features"]:
            yield [r["label"], r["like"], r["dislike"], r["total"], r["like_rate"]]
        yield ["組別", "回饋數", "填寫人數"]
        for r in stats["groups"]:
            yield [r["group"], r["count"], r["students"]]
        yield []
        yield ["【每日趨勢】"]
        yield ["日期", "操作次數", "頁面瀏覽", "訪客數", "回饋數"]
        for r in stats["daily"]:
            yield [r["date"].isoformat(), r["ops"], r["views"], r["visitors"], r["feedback"]]

    generator = rows()
    return _csv_response("summary.csv", next(generator), generator)


# =========================================================
# 會員回覆「處理結果是否滿意」：POST /feedback/<id>/satisfaction/（會員中心的按鈕）
# 只能回覆自己的、已處理的回饋；可以改答案。
# =========================================================
@login_required
@require_POST
def feedback_satisfaction(request, pk):
    item = get_object_or_404(Feedback, pk=pk, user=request.user)
    value = request.POST.get("satisfaction", "")
    if not item.handled_at:
        messages.error(request, f"回饋 #{item.id} 還在處理中，處理完成後才能回覆是否滿意。")
    elif value not in dict(Feedback.SATISFACTION_CHOICES):
        messages.error(request, "請選擇「滿意」或「不滿意」。")
    else:
        item.satisfaction = value
        item.satisfaction_at = timezone.now()
        item.save(update_fields=["satisfaction", "satisfaction_at"])
        messages.success(request, f"已記錄你對回饋 #{item.id} 處理結果的評價：{item.get_satisfaction_display()}。謝謝！")
    return redirect(reverse("member") + "#my-feedback")
