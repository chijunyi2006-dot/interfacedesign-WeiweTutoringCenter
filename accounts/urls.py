from django.urls import path

from . import views

urlpatterns = [
    path("register/", views.register, name="register"),
    path("account/close/", views.close_account, name="close_account"),
]
