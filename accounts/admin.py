"""
後台「已註銷帳號」：列出使用者自己註銷的帳號（資料都還在）。
管理員可以：
  - 勾選後用「刪除所選的已註銷帳號」永久刪除（連同收藏、選課等資料，無法復原）
  - 勾選後用「恢復所選帳號」讓他們可以再登入
"""
from django.contrib import admin, messages

from .models import AccountClosure, ClosedAccount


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
