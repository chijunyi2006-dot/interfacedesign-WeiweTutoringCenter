"""
URL configuration for myproject_core project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from django.contrib.auth import views as auth_views
from school import views  # 從 school app 引入 views
from accounts.forms import LoginForm

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', views.home, name='home'),
    path('courses/', views.course_list, name='course_list'),
    path('courses/<int:pk>/', views.course_detail, name='course_detail'),
    path('news/', views.news_list, name='news_list'),  # 全部消息公告
    path('news/<int:pk>/', views.news_detail, name='news_detail'),  # 單則消息內容
    path('courses/<int:pk>/favorite/', views.toggle_favorite, name='toggle_favorite'),
    path('teachers/', views.teacher_list, name='teacher_list'),
    path('ranking/', views.ranking_list, name='ranking_list'),  # 確保對應樣板中的名稱
    path('contact/', views.contact, name='contact'),
    path('faq/', TemplateView.as_view(template_name='faq.html'), name='faq'),  # 常見問題（純內容頁）
    path('learning/', views.learning, name='learning'),  # 雲端學習：課程影片、講義、收藏
    path('member/', views.member, name='member'),  # 會員中心：個人資料、意見回饋、帳號功能

    # 登入：換成 accounts.forms.LoginForm，已註銷的帳號會顯示「此帳號已註銷」
    path('login/', auth_views.LoginView.as_view(template_name='login.html', authentication_form=LoginForm), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    path('', include('tracking.urls')),  # Week11：/api/events/、/api/feedback/
    path('', include('accounts.urls')),  # 註冊 /register/、註銷 /account/close/
]
