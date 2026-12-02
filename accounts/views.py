"""
會員帳號相關頁面：
  /register/          註冊
  /account/           帳號設定（顯示名稱、帳戶名、Email、更改密碼）
  /account/history/   歷史紀錄（最近瀏覽的課程、登入紀錄、我的意見回饋）
  /account/close/     註銷帳號
  /account/forgot/    忘記密碼：線上申請，管理員在後台重設
登入沿用 Django LoginView，只換成 LoginForm。
"""
from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import ChangePasswordForm, CloseAccountForm, ForgotPasswordForm, ProfileForm, RegisterForm
from .models import AccountClosure, CourseView, LoginRecord, PasswordResetRequest


def register(request):
    if request.user.is_authenticated:
        return redirect("member")
    next_url = request.POST.get("next") or request.GET.get("next") or ""
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
            messages.success(request, f"註冊成功，歡迎 {user.username}！")
            if next_url and url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
                return redirect(next_url)
            return redirect("member")
    else:
        form = RegisterForm()
    return render(request, "register.html", {"form": form, "next": next_url})


@login_required
def close_account(request):
    if request.method == "POST":
        form = CloseAccountForm(request.user, request.POST)
        if form.is_valid():
            user = request.user
            with transaction.atomic():
                user.is_active = False           # 停用：不能再登入，但資料全部保留
                user.save(update_fields=["is_active"])
                AccountClosure.objects.get_or_create(user=user)
            logout(request)
            messages.success(request, "帳號已註銷。感謝你使用雲林偉文雲端學習中心。")
            return redirect("home")
    else:
        form = CloseAccountForm(request.user)
    return render(request, "close_account.html", {"form": form})


@login_required
def account_settings(request):
    """同一頁兩張表單，用隱藏欄位 form=profile／password 分辨送出的是哪一張。"""
    profile_form = ProfileForm(request.user)
    password_form = ChangePasswordForm(request.user)
    if request.method == "POST":
        if request.POST.get("form") == "password":
            password_form = ChangePasswordForm(request.user, request.POST)
            if password_form.is_valid():
                user = password_form.save()
                update_session_auth_hash(request, user)    # 改完密碼不要把自己登出
                messages.success(request, "密碼已更新")
                return redirect("account_settings")
        else:
            profile_form = ProfileForm(request.user, request.POST)
            if profile_form.is_valid():
                profile_form.save()
                messages.success(request, "帳號資料已更新")
                return redirect("account_settings")
    return render(request, "account_settings.html", {"profile_form": profile_form, "password_form": password_form})


@login_required
def account_history(request):
    from tracking.models import Feedback
    from tracking.stats import page_label

    feedbacks = list(Feedback.objects.filter(user=request.user).order_by("-id")[:20])
    for item in feedbacks:
        item.page_label = page_label(item.page_id)
    return render(request, "account_history.html", {
        "course_views": CourseView.objects.filter(user=request.user).select_related("course")[:30],
        "logins": LoginRecord.objects.filter(user=request.user)[:20],
        "feedbacks": feedbacks,
    })


@login_required
@require_POST
def clear_course_history(request):
    deleted, _ = CourseView.objects.filter(user=request.user).delete()
    messages.success(request, "已清除課程瀏覽紀錄" if deleted else "沒有可清除的瀏覽紀錄")
    return redirect("account_history")


def forgot_password(request):
    """不論帳號存不存在都顯示同樣的成功訊息，避免被拿來猜哪些帳戶名有人用。"""
    if request.method == "POST":
        form = ForgotPasswordForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data["username"]
            PasswordResetRequest.objects.create(
                username=username, contact=form.cleaned_data["contact"], note=form.cleaned_data["note"],
                user=User.objects.filter(username__iexact=username).first())
            messages.success(request, "已收到你的申請，櫃台確認身分後會用你留的聯絡方式通知新密碼（約 1 個工作天）。")
            return redirect("login")
    else:
        form = ForgotPasswordForm(initial={"username": request.GET.get("username", "")})
    return render(request, "forgot_password.html", {"form": form})
