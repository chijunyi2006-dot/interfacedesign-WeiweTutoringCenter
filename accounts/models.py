"""
會員註銷紀錄。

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
