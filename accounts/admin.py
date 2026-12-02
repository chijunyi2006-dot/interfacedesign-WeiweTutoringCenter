"""
後台：已註銷帳號、忘記密碼申請、登入紀錄、課程瀏覽紀錄。

「已註銷帳號」：列出使用者自己註銷的帳號（資料都還在）。
管理員可以：
  - 勾選後用「刪除所選的已註銷帳號」永久刪除（連同收藏、選課等資料，無法復原）
  - 勾選後用「恢復所選帳號」讓他們可以再登入
"""
from django.contrib import admin, messages
from django.urls import reverse
from django.utils import timezone
from django.utils.html import format_html

from .models import AccountClosure, ClosedAccount, CourseView, LoginRecord, PasswordResetRequest


@admin.register(ClosedAccount)
class ClosedAccountAdmin(admin.ModelAdmin):
    list_display = ("username", "first_name", "email", "date_joined", "last_login", "closed_at")
    search_fields = ("username", "first_name", "last_name", "email")
    ordering = ("-closure__closed_at",)
    actions = ["restore_accounts", "delete_selected"]
    readonly_fields = ("username", "first_name", "last_name", "email", "date_joined", "last_login", "closed_at")
    fields = readonly_fields

    def get_queryset(self, request):
        return super().get_queryset(request).filter(is_active=False, closure__isnull=False).select_related("closure")

    @admin.display(description="註銷時間", ordering="closure__closed_at")
    def closed_at(self, obj):
        return obj.closure.closed_at

    @admin.action(description="恢復所選帳號（可以再登入）")
    def restore_accounts(self, request, queryset):
        users = list(queryset)
        for user in users:
            user.is_active = True
            user.save(update_fields=["is_active"])
        AccountClosure.objects.filter(user__in=users).delete()
        self.message_user(request, f"已恢復 {len(users)} 個帳號", messages.SUCCESS)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False   # 只能看、恢復或刪除，不能改帳號內容


@admin.register(PasswordResetRequest)
class PasswordResetRequestAdmin(admin.ModelAdmin):
    """忘記密碼申請：確認身分後，點「對應帳號」到該帳號頁面按「重設密碼」，再回來勾選「標記為已處理」。"""

    list_display = ("username", "contact", "note", "user_link", "created_at", "status")
    list_filter = (("handled_at", admin.EmptyFieldListFilter),)
    search_fields = ("username", "contact")
    readonly_fields = ("username", "contact", "note", "user", "created_at", "handled_at")
    actions = ["mark_handled"]

    @admin.display(description="對應帳號")
    def user_link(self, obj):
        if not obj.user_id:
            return "（查無此帳戶名）"
        url = reverse("admin:auth_user_password_change", args=[obj.user_id])
        return format_html('<a href="{}">重設 {} 的密碼</a>', url, obj.user.username)

    @admin.display(description="狀態", boolean=False)
    def status(self, obj):
        return f"已處理（{timezone.localtime(obj.handled_at):%m-%d %H:%M}）" if obj.handled_at else "待處理"

    @admin.action(description="標記為已處理")
    def mark_handled(self, request, queryset):
        count = queryset.filter(handled_at__isnull=True).update(handled_at=timezone.now())
        self.message_user(request, f"已標記 {count} 筆為已處理", messages.SUCCESS)

    def has_add_permission(self, request):
        return False


@admin.register(LoginRecord)
class LoginRecordAdmin(admin.ModelAdmin):
    list_display = ("user", "logged_in_at", "device")
    list_filter = ("device",)
    search_fields = ("user__username",)
    readonly_fields = ("user", "logged_in_at", "device")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(CourseView)
class CourseViewAdmin(admin.ModelAdmin):
    list_display = ("user", "course", "view_count", "last_viewed_at")
    search_fields = ("user__username", "course__title")
    readonly_fields = ("user", "course", "view_count", "last_viewed_at")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
