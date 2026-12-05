"""後台：查看操作紀錄（唯讀）與意見回饋（可標示已處理、填寫處理說明、刪除）。"""
from django import forms
from django.contrib import admin, messages
from django.contrib.admin import helpers
from django.template.response import TemplateResponse
from django.utils import timezone
from django.utils.html import format_html

from .models import Feedback, UIEvent


@admin.register(UIEvent)
class UIEventAdmin(admin.ModelAdmin):
    list_display = ("id", "session_id", "seq", "event_type", "page_id", "target_id", "occurred_at", "ui_version", "test_phase")
    list_filter = ("event_type", "page_id", "ui_version", "test_phase")
    search_fields = ("session_id", "target_id", "event_id")
    ordering = ("-id",)
    readonly_fields = [field.name for field in UIEvent._meta.fields]

    def has_add_permission(self, request):
        return False


class FeedbackAdminForm(forms.ModelForm):
    """單筆編輯頁：勾「已處理」＋填處理說明（可留空）。"""

    mark_handled = forms.BooleanField(label="已處理", required=False,
                                      help_text="勾選後，送出回饋的會員會在會員中心看到「已處理」與下面的處理說明")

    class Meta:
        model = Feedback
        fields = ("handled_note",)
        widgets = {"handled_note": forms.Textarea(attrs={"rows": 4, "cols": 60,
                                                         "placeholder": "例如：已在課程頁加上價格排序，感謝建議！（可以不填）"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["mark_handled"].initial = bool(self.instance and self.instance.handled_at)

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.handled_note = (obj.handled_note or "").strip()
        if self.cleaned_data.get("mark_handled"):
            if not obj.handled_at:
                obj.handled_at = timezone.now()
        elif obj.handled_at:                  # 取消已處理：回到「處理中」，會員之前回覆的滿意度一起清掉
            obj.handled_at = None
            obj.satisfaction = ""
            obj.satisfaction_at = None
        if commit:
            obj.save()
        return obj


@admin.register(Feedback)
class FeedbackAdmin(admin.ModelAdmin):
    """
    意見回饋：可刪除，也可標示「已處理」並填寫處理說明（可不填）。
    標示後，登入狀態送出回饋的會員會在「會員中心 → 我的意見回饋」看到處理狀態，並可回覆是否滿意。
    """

    form = FeedbackAdminForm
    # 意見放在前面、填寫人資料合併成一欄，窄螢幕不用捲到最右邊才看得到意見
    list_display = ("id", "submitter", "short_comment", "features_label", "rating", "created_short", "status",
                    "satisfaction_display")
    list_filter = (("handled_at", admin.EmptyFieldListFilter), "satisfaction", "group_no", "rating")
    search_fields = ("student_id", "name", "comment", "user__username", "handled_note")
    readonly_fields = ("id", "student_id", "name", "group_no", "user", "page_id", "features_label", "rating", "comment",
                       "created_at", "handled_at", "satisfaction", "satisfaction_at")
    fieldsets = (
        ("回饋內容", {"fields": ("id", "created_at", "user", "group_no", "student_id", "name", "features_label",
                                 "rating", "comment")}),
        ("處理（會員看得到）", {"fields": ("mark_handled", "handled_note", "handled_at", "satisfaction", "satisfaction_at")}),
    )
    actions = ["mark_handled", "mark_unhandled", "delete_selected"]

    class Media:
        css = {"all": ("css/admin_feedback.css",)}   # 清單欄寬：意見欄夠寬、短欄位不換行

    @admin.display(description="填寫人", ordering="group_no")
    def submitter(self, obj):
        """第 N 組 / 學號 姓名 / 會員帳號（或未登入），分三行顯示"""
        member = obj.user.username if obj.user_id else "未登入"
        return format_html('第 {} 組<br>{} {}<br><span class="fb-member">{}</span>',
                           obj.group_no, obj.student_id, obj.name, member)

    @admin.display(description="操作的功能")
    def features_label(self, obj):
        return obj.features_label or "—"

    @admin.display(description="意見")
    def short_comment(self, obj):
        """最多顯示 80 字，滑鼠移上去看全文；點進單筆可看完整內容"""
        text = obj.comment if len(obj.comment) <= 80 else obj.comment[:80] + "…"
        return format_html('<span title="{}">{}</span>', obj.comment, text)

    @admin.display(description="送出時間", ordering="created_at")
    def created_short(self, obj):
        return timezone.localtime(obj.created_at).strftime("%m-%d %H:%M")

    @admin.display(description="狀態", ordering="handled_at")
    def status(self, obj):
        return f"已處理（{timezone.localtime(obj.handled_at):%m-%d}）" if obj.handled_at else "處理中"

    @admin.display(description="會員滿意度", ordering="satisfaction")
    def satisfaction_display(self, obj):
        if not obj.handled_at:
            return "—"
        return obj.get_satisfaction_display() or "尚未回覆"

    @admin.action(description="標示為已處理（可填處理說明，也可跳過）")
    def mark_handled(self, request, queryset):
        """先顯示確認頁：可填一段處理說明套用到所選回饋，或按「跳過」直接標示已處理。"""
        if request.POST.get("confirm"):
            note = request.POST.get("handled_note", "").strip()[:1000]
            now = timezone.now()
            updated = 0
            for item in queryset:
                if not item.handled_at:
                    item.handled_at = now
                if note and request.POST.get("confirm") == "with_note":
                    item.handled_note = note
                item.save(update_fields=["handled_at", "handled_note"])
                updated += 1
            self.message_user(request, f"已將 {updated} 則回饋標示為已處理" + ("，並寫入處理說明" if note and request.POST.get("confirm") == "with_note" else ""),
                              messages.SUCCESS)
            return None
        return TemplateResponse(request, "admin/tracking/feedback/mark_handled.html", {
            **self.admin_site.each_context(request),
            "title": "標示為已處理",
            "opts": self.model._meta,
            "queryset": queryset,
            "action_checkbox_name": helpers.ACTION_CHECKBOX_NAME,
            "select_across": request.POST.get("select_across", "0"),
        })

    @admin.action(description="改回處理中（會清除會員的滿意度回覆）")
    def mark_unhandled(self, request, queryset):
        count = queryset.exclude(handled_at=None).update(handled_at=None, satisfaction="", satisfaction_at=None)
        self.message_user(request, f"已將 {count} 則回饋改回處理中", messages.SUCCESS)

    def has_add_permission(self, request):
        return False
