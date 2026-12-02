"""
會員相關資料：註銷紀錄、課程瀏覽紀錄、登入紀錄、忘記密碼申請。

【註銷紀錄】

註銷 ≠ 刪除：使用者按「註銷帳號」只會把 User.is_active 改成 False（不能再登入），
並在這裡記下註銷時間；帳號、收藏、選課等資料都還在。
要不要真的刪除，由管理員在後台「已註銷帳號」決定。
"""
from django.conf import settings
from django.contrib.auth.models import User
from django.db import models


class AccountClosure(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                                related_name="closure", verbose_name="帳號")
    closed_at = models.DateTimeField("註銷時間", auto_now_add=True)

    class Meta:
        verbose_name = "註銷紀錄"
        verbose_name_plural = "註銷紀錄"

    def __str__(self):
        return f"{self.user.username}（{self.closed_at:%Y-%m-%d} 註銷）"


class ClosedAccount(User):
    """後台用的「已註銷帳號」清單（同一張 auth_user 表，只是另外列出 is_active=False 且有註銷紀錄的帳號）。"""

    class Meta:
        proxy = True
        verbose_name = "已註銷帳號"
        verbose_name_plural = "已註銷帳號"


class CourseView(models.Model):
    """會員看過的課程（歷史紀錄頁的「最近瀏覽」）。同一門課只留一筆，更新最後瀏覽時間與次數。"""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="course_views", verbose_name="會員")
    course = models.ForeignKey("school.Course", on_delete=models.CASCADE, related_name="viewed_by", verbose_name="課程")
    view_count = models.PositiveIntegerField("瀏覽次數", default=1)
    last_viewed_at = models.DateTimeField("最後瀏覽時間", db_index=True)

    class Meta:
        verbose_name = "課程瀏覽紀錄"
        verbose_name_plural = "課程瀏覽紀錄"
        ordering = ["-last_viewed_at"]
        constraints = [models.UniqueConstraint(fields=["user", "course"], name="unique_course_view_per_user")]

    def __str__(self):
        return f"{self.user.username} → {self.course.title}"


class LoginRecord(models.Model):
    """登入紀錄（歷史紀錄頁顯示）。只記時間與裝置類型，不記 IP。"""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
                             related_name="login_records", verbose_name="會員")
    logged_in_at = models.DateTimeField("登入時間", auto_now_add=True, db_index=True)
    device = models.CharField("裝置", max_length=60, blank=True)

    class Meta:
        verbose_name = "登入紀錄"
        verbose_name_plural = "登入紀錄"
        ordering = ["-logged_in_at"]

    def __str__(self):
        return f"{self.user.username} {self.logged_in_at:%Y-%m-%d %H:%M}"


class PasswordResetRequest(models.Model):
    """忘記密碼：網站沒有寄信功能，所以改成「線上申請 → 管理員在後台重設 → 通知學員」。"""

    username = models.CharField("帳戶名", max_length=150)
    contact = models.CharField("聯絡方式", max_length=60, help_text="電話或 LINE ID，方便櫃台通知新密碼")
    note = models.CharField("補充說明", max_length=200, blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="reset_requests", verbose_name="對應帳號")
    created_at = models.DateTimeField("申請時間", auto_now_add=True)
    handled_at = models.DateTimeField("處理時間", null=True, blank=True)

    class Meta:
        verbose_name = "忘記密碼申請"
        verbose_name_plural = "忘記密碼申請"
        ordering = ["handled_at", "-created_at"]

    def __str__(self):
        return f"{self.username}（{self.created_at:%m-%d %H:%M}）"
