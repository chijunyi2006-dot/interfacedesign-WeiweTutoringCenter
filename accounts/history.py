"""寫入歷史紀錄：課程瀏覽（school/views.py 的 course_detail 呼叫）、登入（Django 登入訊號自動觸發）。"""
from django.contrib.auth.signals import user_logged_in
from django.db.models import F
from django.dispatch import receiver
from django.utils import timezone

from .models import CourseView, LoginRecord

KEEP_LOGIN_RECORDS = 50   # 每位會員最多保留最近 50 筆登入紀錄


def record_course_view(request, course):
    """登入中的會員打開課程頁時呼叫；訪客不記。同一門課只留一筆，次數 +1。"""
    if not request.user.is_authenticated:
        return
    now = timezone.now()
    updated = CourseView.objects.filter(user=request.user, course=course).update(
        view_count=F("view_count") + 1, last_viewed_at=now)
    if not updated:
        CourseView.objects.get_or_create(user=request.user, course=course, defaults={"last_viewed_at": now})


def describe_device(user_agent):
    """從 User-Agent 粗略判斷「作業系統 · 瀏覽器」，例如「Windows · Chrome」。不存完整字串。"""
    ua = user_agent or ""
    if "iPhone" in ua or "iPad" in ua:
        system = "iPhone／iPad"
    elif "Android" in ua:
        system = "Android"
    elif "Windows" in ua:
        system = "Windows"
    elif "Mac OS X" in ua or "Macintosh" in ua:
        system = "Mac"
    elif "Linux" in ua:
        system = "Linux"
    else:
        system = "其他裝置"
    if "Edg/" in ua:
        browser = "Edge"
    elif "OPR/" in ua or "Opera" in ua:
        browser = "Opera"
    elif "Line/" in ua:
        browser = "LINE 內建瀏覽器"
    elif "Chrome/" in ua or "CriOS/" in ua:
        browser = "Chrome"
    elif "Firefox/" in ua or "FxiOS/" in ua:
        browser = "Firefox"
    elif "Safari/" in ua:
        browser = "Safari"
    else:
        browser = "其他瀏覽器"
    return f"{system} · {browser}"


@receiver(user_logged_in)
def record_login(sender, request, user, **kwargs):
    device = describe_device(request.META.get("HTTP_USER_AGENT", "") if request else "")
    LoginRecord.objects.create(user=user, device=device)
    old_ids = list(LoginRecord.objects.filter(user=user).values_list("id", flat=True)[KEEP_LOGIN_RECORDS:])
    if old_ids:
        LoginRecord.objects.filter(id__in=old_ids).delete()
