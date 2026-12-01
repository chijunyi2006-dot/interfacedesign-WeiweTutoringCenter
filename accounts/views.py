"""註冊（/register/）與註銷帳號（/account/close/）。登入沿用 Django LoginView，只換成 LoginForm。"""
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import CloseAccountForm, RegisterForm
from .models import AccountClosure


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
