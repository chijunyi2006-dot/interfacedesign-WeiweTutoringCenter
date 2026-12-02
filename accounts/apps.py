from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "會員帳號"

    def ready(self):
        from . import history  # noqa: F401  — 載入時註冊「登入就寫一筆登入紀錄」的訊號
