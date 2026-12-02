from django.urls import path

from . import views

urlpatterns = [
    path("api/events/", views.receive_event, name="receive_event"),
    path("api/feedback/", views.receive_feedback, name="receive_feedback"),
    # 統計頁：只有管理員（is_staff）能看，未登入會被導到後台登入頁
    # 會員中心：回覆回饋處理結果是否滿意
    path("feedback/<int:pk>/satisfaction/", views.feedback_satisfaction, name="feedback_satisfaction"),
    path("stats/", views.stats_dashboard, name="stats_dashboard"),
    path("stats/feedback.csv", views.stats_feedback_csv, name="stats_feedback_csv"),
    path("stats/events.csv", views.stats_events_csv, name="stats_events_csv"),
    path("stats/summary.csv", views.stats_summary_csv, name="stats_summary_csv"),
]
