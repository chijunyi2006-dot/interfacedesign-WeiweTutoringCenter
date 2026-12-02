from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("account/", views.account_settings, name="account_settings"),
    path("account/history/", views.account_history, name="account_history"),
    path("account/history/clear/", views.clear_course_history, name="clear_course_history"),
    path("account/close/", views.close_account, name="close_account"),
    path("account/forgot/", views.forgot_password, name="forgot_password"),
]
