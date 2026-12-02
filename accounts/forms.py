"""註冊、登入、註銷、帳號設定、更改密碼、忘記密碼的表單（錯誤訊息都是中文，欄位名稱與 templates 一致）。"""
import re

from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.models import User

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9]{2,30}$")
PASSWORD_MIN = 6
PASSWORD_MAX = 128


def check_username(username, exclude_user=None):
    """帳戶名規則（註冊與帳號設定共用）：英文字母與數字、至少 2 碼、不分大小寫不可重複。"""
    if not USERNAME_PATTERN.match(username):
        raise forms.ValidationError("帳戶名格式不符：只能使用英文字母與數字，至少 2 碼")
    taken = User.objects.filter(username__iexact=username)   # 已註銷（但尚未刪除）的帳號名稱也不能再用
    if exclude_user is not None:
        taken = taken.exclude(pk=exclude_user.pk)
    if taken.exists():
        raise forms.ValidationError("這個帳戶名已經被使用，請換一個")
    return username


def check_new_password(password):
    if len(password) < PASSWORD_MIN:
        raise forms.ValidationError(f"密碼至少需要 {PASSWORD_MIN} 碼")
    if len(password) > PASSWORD_MAX:
        raise forms.ValidationError(f"密碼最多 {PASSWORD_MAX} 碼")
    return password


class RegisterForm(forms.Form):
    """帳戶名：只能英文字母與數字、至少 2 碼；密碼：至少 6 碼。"""

    username = forms.CharField(label="帳戶名", max_length=30, strip=True,
                               error_messages={"required": "請填寫帳戶名", "max_length": "帳戶名最多 30 碼"})
    password1 = forms.CharField(label="密碼", strip=False, widget=forms.PasswordInput,
                                error_messages={"required": "請填寫密碼"})
    password2 = forms.CharField(label="確認密碼", strip=False, widget=forms.PasswordInput,
                                error_messages={"required": "請再輸入一次密碼"})

    def clean_username(self):
        return check_username(self.cleaned_data["username"])

    def clean_password1(self):
        return check_new_password(self.cleaned_data["password1"])

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("password1"), cleaned.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "兩次輸入的密碼不一樣")
        return cleaned

    def save(self):
        return User.objects.create_user(self.cleaned_data["username"], password=self.cleaned_data["password1"])


class LoginForm(AuthenticationForm):
    """登入表單：帳密正確但帳號已註銷時，顯示「已註銷」而不是「帳號或密碼錯誤」。"""

    error_messages = {
        "invalid_login": "帳號或密碼錯誤，請再試一次。",
        "inactive": "此帳號已註銷，無法登入。如需恢復請聯絡櫃台。",
    }

    def clean(self):
        try:
            return super().clean()
        except forms.ValidationError:
            username = self.cleaned_data.get("username")
            password = self.cleaned_data.get("password")
            user = User.objects.filter(username=username, is_active=False).first() if username else None
            if user and password and user.check_password(password):
                raise forms.ValidationError(self.error_messages["inactive"], code="inactive")
            raise


class CloseAccountForm(forms.Form):
    password = forms.CharField(label="目前的密碼", strip=False, widget=forms.PasswordInput,
                               error_messages={"required": "請輸入密碼以確認是本人操作"})
    confirm = forms.BooleanField(label="我了解註銷後將無法再登入這個帳號",
                                 error_messages={"required": "請勾選確認"})

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_password(self):
        password = self.cleaned_data["password"]
        if not self.user.check_password(password):
            raise forms.ValidationError("密碼不正確")
        return password


class ProfileForm(forms.Form):
    """帳號設定：顯示名稱（會員中心「歡迎回來，○○」）、帳戶名（登入用）、Email（選填）。"""

    display_name = forms.CharField(label="顯示名稱", max_length=30, required=False, strip=True,
                                   error_messages={"max_length": "顯示名稱最多 30 字"})
    username = forms.CharField(label="帳戶名", max_length=30, strip=True,
                               error_messages={"required": "請填寫帳戶名", "max_length": "帳戶名最多 30 碼"})
    email = forms.EmailField(label="Email", required=False, max_length=254,
                             error_messages={"invalid": "Email 格式不符"})

    def __init__(self, user, *args, **kwargs):
        self.user = user
        kwargs.setdefault("initial", {"display_name": user.first_name, "username": user.username, "email": user.email})
        super().__init__(*args, **kwargs)

    def clean_username(self):
        return check_username(self.cleaned_data["username"], exclude_user=self.user)

    def save(self):
        self.user.first_name = self.cleaned_data["display_name"]
        self.user.username = self.cleaned_data["username"]
        self.user.email = self.cleaned_data["email"]
        self.user.save(update_fields=["first_name", "username", "email"])
        return self.user


class ChangePasswordForm(forms.Form):
    old_password = forms.CharField(label="目前的密碼", strip=False, widget=forms.PasswordInput,
                                   error_messages={"required": "請輸入目前的密碼"})
    new_password1 = forms.CharField(label="新密碼", strip=False, widget=forms.PasswordInput,
                                    error_messages={"required": "請輸入新密碼"})
    new_password2 = forms.CharField(label="確認新密碼", strip=False, widget=forms.PasswordInput,
                                    error_messages={"required": "請再輸入一次新密碼"})

    def __init__(self, user, *args, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_old_password(self):
        password = self.cleaned_data["old_password"]
        if not self.user.check_password(password):
            raise forms.ValidationError("目前的密碼不正確")
        return password

    def clean_new_password1(self):
        return check_new_password(self.cleaned_data["new_password1"])

    def clean(self):
        cleaned = super().clean()
        p1, p2 = cleaned.get("new_password1"), cleaned.get("new_password2")
        if p1 and p2 and p1 != p2:
            self.add_error("new_password2", "兩次輸入的新密碼不一樣")
        return cleaned

    def save(self):
        self.user.set_password(self.cleaned_data["new_password1"])
        self.user.save(update_fields=["password"])
        return self.user


class ForgotPasswordForm(forms.Form):
    username = forms.CharField(label="帳戶名", max_length=150, strip=True,
                               error_messages={"required": "請填寫帳戶名"})
    contact = forms.CharField(label="聯絡電話或 LINE ID", max_length=60, strip=True,
                              error_messages={"required": "請留下聯絡方式，櫃台才能通知你新密碼"})
    note = forms.CharField(label="補充說明（選填）", max_length=200, required=False, strip=True,
                           widget=forms.Textarea(attrs={"rows": 3}))
