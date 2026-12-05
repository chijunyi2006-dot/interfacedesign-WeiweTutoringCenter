"""操作紀錄（UIEvent）與意見回饋（Feedback）。欄位名稱與前端 tracker.js 送出的 JSON 完全一致。"""
from django.conf import settings
from django.db import models


class UIEvent(models.Model):
    """前端 tracker.js 送來的一筆操作紀錄：誰（session）、何時、在哪頁、動了哪個元件。"""

    event_id = models.CharField("事件識別碼", max_length=64, unique=True)  # unique：同一筆重送不會重複寫入
    session_id = models.CharField("測試階段識別碼", max_length=64, db_index=True)
    seq = models.PositiveIntegerField("事件順序")
    event_type = models.CharField("事件種類", max_length=40, db_index=True)
    page_id = models.CharField("頁面代碼", max_length=100, db_index=True)
    target_id = models.CharField("元件代碼", max_length=200, blank=True, default="")
    occurred_at = models.DateTimeField("操作發生時間")
    ui_version = models.CharField("介面版本", max_length=20, blank=True, default="")
    test_phase = models.CharField("測試階段", max_length=40, blank=True, default="")
    data = models.JSONField("附加資料", default=dict, blank=True)
    created_at = models.DateTimeField("寫入時間", auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = "操作紀錄"
        verbose_name_plural = "操作紀錄"

    def __str__(self):
        return f"#{self.seq} {self.event_type} @ {self.page_id}/{self.target_id}"


# 意見回饋可勾選的「本次操作的功能」（作業二互訪紀錄要寫「實際操作的功能」）。
# 改這份清單時，templates/partials/feedback.html 的勾選框要一起改（tests.py 會檢查兩邊一致）。
FEEDBACK_FEATURES = [
    ("course_search", "課程搜尋與篩選"),
    ("course_detail", "課程詳情與收藏"),
    ("teachers", "師資介紹與比較"),
    ("rankings", "榜單與年度圖表"),
    ("account", "註冊、登入與帳號設定"),
    ("learning", "雲端學習（課程影片、講義）"),
    ("member", "會員中心（我的意見回饋）"),
    ("contact", "聯絡諮詢表單"),
    ("line", "LINE 專人諮詢"),
    ("faq", "常見問題"),
    ("other", "其他"),
]
FEEDBACK_FEATURE_LABELS = dict(FEEDBACK_FEATURES)


class Feedback(models.Model):
    """使用者在頁面下方送出的按讚／倒讚與意見。"""

    RATING_CHOICES = [("like", "有幫助"), ("dislike", "沒幫助")]

    # 學號、姓名、組別：送出時必填（API 會檢查）。舊資料沒有這三欄，所以資料庫允許空白
    student_id = models.CharField("學號", max_length=20, blank=True, default="", db_index=True)
    name = models.CharField("姓名", max_length=30, blank=True, default="")
    group_no = models.PositiveSmallIntegerField("組別", null=True, blank=True, db_index=True)
    # 登入中送出才會記錄是哪個會員（歷史紀錄頁的「我的意見回饋」）；訪客送出為空
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                             related_name="feedbacks", verbose_name="會員帳號")
    page_id = models.CharField("頁面代碼", max_length=100)
    # 本次操作的功能（FEEDBACK_FEATURES 的代碼清單，至少一個；舊資料為空清單）
    features = models.JSONField("操作的功能", default=list, blank=True)
    rating = models.CharField("頁面評價", max_length=10, choices=RATING_CHOICES)
    comment = models.TextField("意見內容", max_length=2000)
    created_at = models.DateTimeField("送出時間", auto_now_add=True)

    # 後台處理：標示已處理（可選填處理說明）→ 會員在會員中心看得到，並可回覆是否滿意
    SATISFACTION_CHOICES = [("satisfied", "滿意"), ("unsatisfied", "不滿意")]
    handled_at = models.DateTimeField("處理時間", null=True, blank=True, db_index=True)
    handled_note = models.TextField("處理說明", max_length=1000, blank=True,
                                    help_text="會顯示給送出回饋的會員看；可以不填，會員只會看到「已處理」")
    satisfaction = models.CharField("會員對處理結果", max_length=12, choices=SATISFACTION_CHOICES, blank=True)
    satisfaction_at = models.DateTimeField("回覆滿意度時間", null=True, blank=True)

    class Meta:
        ordering = ["-id"]
        verbose_name = "意見回饋"
        verbose_name_plural = "意見回饋"

    def __str__(self):
        who = f"{self.group_label} {self.student_id} {self.name}".strip()
        return f"{who} {self.page_id} - {self.get_rating_display()}".strip()

    @property
    def is_handled(self):
        return self.handled_at is not None

    @property
    def status_label(self):
        return "已處理" if self.handled_at else "處理中"

    @property
    def features_label(self):
        return "、".join(FEEDBACK_FEATURE_LABELS.get(key, key) for key in (self.features or []))

    @property
    def group_label(self):
        return f"第 {self.group_no:02d} 組" if self.group_no else ""
