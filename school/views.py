"""
建議的 Views（給後端同學參考）。context 變數名稱必須與這裡相同，模板才會顯示資料。
假設 App 名稱為 school；若用別的名稱，請改 from .models import 那行即可。
"""
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.history import record_course_view
from tracking.models import Feedback

from .context_processors import exam_categories
from .forms import ContactForm
from .models import (CATEGORY_CHOICES, DEPARTMENT_CHOICES, Course, Enrollment,
                     Favorite, News, Ranking, Teacher)

CATEGORIES = [value for value, _ in CATEGORY_CHOICES]
DEPARTMENTS = [value for value, _ in DEPARTMENT_CHOICES]


def home(request):
    # 考試資訊：研究所、轉學考、公職/國營各一組（每組最新 3 則＋連到該類課程），類別與科系清單也一起給首頁用
    categories = exam_categories()
    for cat in categories:
        cat["news"] = News.objects.filter(category=News.EXAM_NEWS_CATEGORY[cat["category"]])[:3]
    return render(request, "index.html", {
        "latest_news": News.objects.filter(category="最新消息")[:5],
        "exam_groups": categories,
        "featured_courses": Course.objects.filter(is_featured=True).prefetch_related("plans")[:3],
    })


def course_list(request):
    courses = list(Course.objects.prefetch_related("plans", "teachers", "units"))
    # 「科目」篩選的選項：所有課程的包含科目（去重複，依出現次數多到少，同次數照筆畫）
    counts = {}
    for course in courses:
        for subject in course.subject_list:
            counts[subject] = counts.get(subject, 0) + 1
    subjects = sorted(counts, key=lambda s: (-counts[s], s))
    return render(request, "courses.html", {
        "courses": courses,
        "categories": CATEGORIES,
        "departments": DEPARTMENTS,
        "subjects": subjects,
    })


def course_detail(request, pk):
    course = get_object_or_404(
        Course.objects.prefetch_related("plans", "testimonials", "teachers", "milestones"), pk=pk
    )
    is_favorited = (
        request.user.is_authenticated
        and Favorite.objects.filter(user=request.user, course=course).exists()
    )
    record_course_view(request, course)   # 會員的「最近瀏覽」（accounts/history.py）；訪客不記
    return render(request, "course_detail.html", {"course": course, "is_favorited": is_favorited})


@login_required
@require_POST
def toggle_favorite(request, pk):
    course = get_object_or_404(Course, pk=pk)
    favorite, created = Favorite.objects.get_or_create(user=request.user, course=course)
    if created:
        messages.success(request, "已加入收藏，可到會員中心查看")
    else:
        favorite.delete()
        messages.info(request, "已取消收藏")

    # 回到原本的頁面（課程詳情或會員中心）
    back = request.META.get("HTTP_REFERER")
    if back and url_has_allowed_host_and_scheme(back, allowed_hosts={request.get_host()}):
        return redirect(back)
    return redirect("course_detail", pk=pk)


def teacher_list(request):
    return render(request, "teachers.html", {
        # courses__plans：卡片的「開課與費用」「上課時間」從老師開的課程方案帶出來
        "teachers": Teacher.objects.prefetch_related("reviews", "courses__plans"),
        "categories": CATEGORIES,
        "departments": DEPARTMENTS,
    })


def ranking_list(request):
    rankings = Ranking.objects.all()
    years = Ranking.objects.order_by("-year").values_list("year", flat=True).distinct()
    return render(request, "rankings.html", {
        "rankings": rankings,
        "years": years,
        "categories": CATEGORIES,
    })


def contact(request):
    if request.method == "POST":
        form = ContactForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "已收到您的諮詢，我們會在 1–2 個工作天內與您聯絡")
            return redirect("contact")
    else:
        form = ContactForm(initial=contact_initial(request.GET))
    return render(request, "contact.html", {"form": form})


def contact_initial(params):
    """從課程頁「詢問此課程／報名此方案」、師資「立即報名」進來時，自動帶入類別與留言"""
    initial = {"category": params.get("category", "")}
    course, plan = params.get("course"), params.get("plan")
    if course and plan:
        initial["message"] = f"我想報名「{course}」的「{plan}」，請協助安排報名與上課方式。"
    elif course:
        initial["message"] = f"我想詢問「{course}」的上課方式與費用。"
    return initial


@login_required
def learning(request):
    """雲端學習：已選購課程的影片、單元講義，以及收藏課程（上課用）。"""
    enrollments = (
        Enrollment.objects.filter(user=request.user)
        .select_related("course", "last_unit")
        .prefetch_related("course__units")
    )
    favorites = Course.objects.filter(favorited_by__user=request.user)
    return render(request, "learning.html", {"enrollments": enrollments, "favorites": favorites})


@login_required
def member(request):
    """會員中心：個人資料摘要、我的意見回饋、帳號功能（管帳號用）。"""
    # 我的意見回饋：登入狀態下送出的回饋，顯示處理狀態、處理說明，已處理的可回覆是否滿意
    feedbacks = list(Feedback.objects.filter(user=request.user).order_by("-id"))
    return render(request, "member.html", {
        "feedbacks": feedbacks,
        "pending_count": sum(1 for f in feedbacks if not f.handled_at),
        "enrollment_count": Enrollment.objects.filter(user=request.user).count(),
        "favorite_count": Course.objects.filter(favorited_by__user=request.user).count(),
    })


def news_list(request):
    """全部消息公告（使用者回饋：首頁公告點不進去看內容）。?category= 可只看某一類。"""
    categories = [value for value, _ in News.NEWS_CATEGORY_CHOICES]
    current = request.GET.get("category", "")
    news = News.objects.all()
    if current in categories:
        news = news.filter(category=current)
    else:
        current = ""
    return render(request, "news_list.html", {
        "news_items": news, "categories": News.NEWS_CATEGORY_CHOICES, "current": current,
    })


def news_detail(request, pk):
    """單則消息：標題、日期、分類、內容，下方列同分類的其他消息。"""
    item = get_object_or_404(News, pk=pk)
    others = News.objects.filter(category=item.category).exclude(pk=item.pk)[:5]
    return render(request, "news_detail.html", {"item": item, "others": others})
