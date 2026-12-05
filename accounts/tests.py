"""註冊、登入、註銷、後台的自動測試：python manage.py test accounts"""
from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from django.utils import timezone

from .models import AccountClosure, ClosedAccount

# 測試時 DEBUG=False，正式設定的 CompressedManifest 需要先 collectstatic；測試改用一般的靜態檔儲存
PLAIN_STATIC = override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})


@PLAIN_STATIC
class RegisterTests(TestCase):
    def register(self, username="wang01", p1="abc123", p2=None, **extra):
        return self.client.post("/register/", {"username": username, "password1": p1,
                                               "password2": p1 if p2 is None else p2, **extra})

    def test_page_opens(self):
        response = self.client.get("/register/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'id="registerForm"')

    def test_register_logs_in_and_goes_to_member(self):
        response = self.register()
        self.assertRedirects(response, "/member/")
        user = User.objects.get(username="wang01")
        self.assertTrue(user.check_password("abc123"))
        self.assertTrue(user.is_active)
        self.assertEqual(int(self.client.session["_auth_user_id"]), user.id)

    def test_shortest_valid_values(self):
        self.assertRedirects(self.register(username="ab", p1="123456"), "/member/")

    def test_username_rules(self):
        for bad in ("a", "王小明", "ab_c", "ab c", "ab-c", "a.b", "", "x" * 31):
            response = self.register(username=bad)
            self.assertEqual(response.status_code, 200, bad)
            self.assertFalse(User.objects.filter(username=bad).exists(), bad)
        self.assertContains(self.register(username="ab_c"), "帳戶名格式不符")

    def test_password_rules(self):
        self.assertContains(self.register(p1="12345"), "密碼至少需要 6 碼")
        self.assertContains(self.register(p1="abc123", p2="abc124"), "兩次輸入的密碼不一樣")
        self.assertEqual(User.objects.count(), 0)

    def test_duplicate_username_case_insensitive(self):
        User.objects.create_user("Wang01", password="abc123")
        self.assertContains(self.register(username="wang01"), "這個帳戶名已經被使用")

    def test_safe_next_redirect(self):
        self.assertRedirects(self.register(next="/courses/"), "/courses/", fetch_redirect_response=False)
        self.client.logout()
        response = self.register(username="other1", next="https://evil.example.com/")
        self.assertRedirects(response, "/member/")

    def test_logged_in_user_is_sent_to_member(self):
        self.client.force_login(User.objects.create_user("wang01", password="abc123"))
        self.assertRedirects(self.client.get("/register/"), "/member/")


@PLAIN_STATIC
class CloseAccountTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("wang01", password="abc123")
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()
        response = self.client.get("/account/close/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_wrong_password_or_no_confirm(self):
        self.assertContains(self.client.post("/account/close/", {"password": "wrong!", "confirm": "on"}), "密碼不正確")
        self.assertContains(self.client.post("/account/close/", {"password": "abc123"}), "請勾選確認")
        self.user.refresh_from_db()
        self.assertTrue(self.user.is_active)

    def test_close_keeps_data_and_blocks_login(self):
        response = self.client.post("/account/close/", {"password": "abc123", "confirm": "on"})
        self.assertRedirects(response, "/")
        self.user.refresh_from_db()
        self.assertFalse(self.user.is_active)                       # 停用
        self.assertTrue(User.objects.filter(id=self.user.id).exists())  # 資料還在
        self.assertTrue(AccountClosure.objects.filter(user=self.user).exists())
        self.assertNotIn("_auth_user_id", self.client.session)      # 已登出

        login = self.client.post("/login/", {"username": "wang01", "password": "abc123"})
        self.assertContains(login, "此帳號已註銷")
        wrong = self.client.post("/login/", {"username": "wang01", "password": "nope00"})
        self.assertContains(wrong, "密碼錯誤")                       # 密碼錯就不透露是否已註銷
        self.assertNotContains(wrong, "已註銷")
        self.assertContains(self.client.post("/register/", {"username": "wang01", "password1": "abc123",
                                                            "password2": "abc123"}), "這個帳戶名已經被使用")


@PLAIN_STATIC
class AdminClosedAccountTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser("admin", "a@x.tw", "pw-12345!")
        self.closed = User.objects.create_user("gone01", password="abc123", is_active=False)
        AccountClosure.objects.create(user=self.closed)
        self.disabled_by_staff = User.objects.create_user("paused", password="abc123", is_active=False)  # 不是自己註銷的
        User.objects.create_user("alive1", password="abc123")
        self.client.force_login(self.admin)

    def test_list_shows_only_self_closed_accounts(self):
        self.assertEqual(list(ClosedAccount.objects.filter(is_active=False, closure__isnull=False)
                              .values_list("username", flat=True)), ["gone01"])
        response = self.client.get("/admin/accounts/closedaccount/")
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        self.assertIn("gone01", html)
        self.assertNotIn("alive1", html)
        self.assertNotIn("paused", html)

    def test_restore_action(self):
        self.client.post("/admin/accounts/closedaccount/", {"action": "restore_accounts", "_selected_action": [self.closed.id]})
        self.closed.refresh_from_db()
        self.assertTrue(self.closed.is_active)
        self.assertFalse(AccountClosure.objects.exists())

    def test_delete_action_removes_user(self):
        self.client.post("/admin/accounts/closedaccount/", {"action": "delete_selected", "_selected_action": [self.closed.id], "post": "yes"})
        self.assertFalse(User.objects.filter(username="gone01").exists())
        self.assertTrue(User.objects.filter(username="alive1").exists())


@PLAIN_STATIC
class AccountSettingsTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("wang01", password="abc123")
        self.other = User.objects.create_user("lee02", password="abc123")
        self.client.force_login(self.user)

    def post_profile(self, **data):
        return self.client.post("/account/", {"form": "profile", "display_name": "", "username": "wang01", "email": "", **data})

    def test_requires_login(self):
        self.client.logout()
        for url in ("/account/", "/account/history/"):
            self.assertIn("/login/", self.client.get(url)["Location"])

    def test_change_display_name_username_email(self):
        response = self.post_profile(display_name=" 小明 ", username="wang99", email="w@example.com")
        self.assertRedirects(response, "/account/")
        self.user.refresh_from_db()
        self.assertEqual((self.user.first_name, self.user.username, self.user.email), ("小明", "wang99", "w@example.com"))
        self.assertContains(self.client.get("/member/"), "歡迎回來，小明")

    def test_keep_same_username_is_allowed(self):
        self.assertRedirects(self.post_profile(display_name="小明"), "/account/")

    def test_profile_validation(self):
        self.assertContains(self.post_profile(username="王"), "帳戶名格式不符")
        self.assertContains(self.post_profile(username="LEE02"), "這個帳戶名已經被使用")
        self.assertContains(self.post_profile(email="not-an-email"), "Email 格式不符")
        self.assertContains(self.post_profile(display_name="字" * 31), "顯示名稱最多 30 字")
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "wang01")

    def test_change_password_keeps_login(self):
        response = self.client.post("/account/", {"form": "password", "old_password": "abc123",
                                                  "new_password1": "xyz789", "new_password2": "xyz789"})
        self.assertRedirects(response, "/account/")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("xyz789"))
        self.assertEqual(self.client.get("/member/").status_code, 200)     # 還在登入狀態

    def test_change_password_validation(self):
        bad = [({"old_password": "wrong1"}, "目前的密碼不正確"), ({"new_password1": "12345", "new_password2": "12345"}, "密碼至少需要 6 碼"),
               ({"new_password2": "xyz780"}, "兩次輸入的新密碼不一樣")]
        for change, message in bad:
            data = {"form": "password", "old_password": "abc123", "new_password1": "xyz789", "new_password2": "xyz789", **change}
            self.assertContains(self.client.post("/account/", data), message)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("abc123"))


@PLAIN_STATIC
class HistoryTests(TestCase):
    def setUp(self):
        from school.models import Course
        self.user = User.objects.create_user("wang01", password="abc123")
        self.course = Course.objects.create(category="研究所", department="資訊工程類", title="資工所", subjects="DS",
                                            teaching_mode="實體", price_note="x", syllabus="SQL")

    def test_course_views_are_recorded_for_members_only(self):
        from .models import CourseView
        self.client.get(f"/courses/{self.course.id}/")                  # 訪客：不記
        self.assertEqual(CourseView.objects.count(), 0)
        self.client.force_login(self.user)
        self.client.get(f"/courses/{self.course.id}/")
        self.client.get(f"/courses/{self.course.id}/")
        view = CourseView.objects.get()
        self.assertEqual((view.user, view.course, view.view_count), (self.user, self.course, 2))
        page = self.client.get("/account/history/")
        self.assertContains(page, "資工所")
        self.assertContains(page, "看過 2 次")

    def test_clear_course_history(self):
        from .models import CourseView
        self.client.force_login(self.user)
        self.client.get(f"/courses/{self.course.id}/")
        self.assertEqual(self.client.get("/account/history/clear/").status_code, 405)   # 只收 POST
        self.assertRedirects(self.client.post("/account/history/clear/"), "/account/history/")
        self.assertEqual(CourseView.objects.count(), 0)

    def test_login_is_recorded_with_device(self):
        from .models import LoginRecord
        ua = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
        self.client.post("/login/", {"username": "wang01", "password": "abc123"}, HTTP_USER_AGENT=ua)
        record = LoginRecord.objects.get()
        self.assertEqual((record.user, record.device), (self.user, "Windows · Chrome"))
        self.assertContains(self.client.get("/account/history/"), "Windows · Chrome")

    def test_feedback_links_to_member(self):
        import json
        from tracking.models import Feedback
        payload = {"student_id": "B11317000", "name": "王小明", "group_no": 1, "page_id": "home", "rating": "like",
                   "comment": "好用", "features": ["faq"]}
        self.client.post("/api/feedback/", json.dumps(payload), content_type="application/json")   # 訪客
        self.client.force_login(self.user)
        self.client.post("/api/feedback/", json.dumps({**payload, "comment": "登入後送的"}), content_type="application/json")
        self.assertEqual(list(Feedback.objects.order_by("id").values_list("user", flat=True)), [None, self.user.id])
        page = self.client.get("/account/history/").content.decode()
        self.assertIn("登入後送的", page)
        self.assertNotIn("好用", page)

    def test_history_is_private(self):
        from .models import CourseView
        other = User.objects.create_user("lee02", password="abc123")
        CourseView.objects.create(user=other, course=self.course, last_viewed_at=timezone.now())
        self.client.force_login(self.user)
        self.assertNotContains(self.client.get("/account/history/"), "看過 1 次")


@PLAIN_STATIC
class ForgotPasswordTests(TestCase):
    def test_request_is_saved_and_same_message_for_unknown_user(self):
        from .models import PasswordResetRequest
        user = User.objects.create_user("wang01", password="abc123")
        for name in ("WANG01", "nobody"):
            response = self.client.post("/account/forgot/", {"username": name, "contact": "0912-000-000"}, follow=True)
            self.assertContains(response, "已收到你的申請")
        requests = list(PasswordResetRequest.objects.order_by("id"))
        self.assertEqual([r.user for r in requests], [user, None])

    def test_required_fields(self):
        response = self.client.post("/account/forgot/", {"username": "", "contact": ""})
        self.assertContains(response, "請填寫帳戶名")
        self.assertContains(response, "請留下聯絡方式")

    def test_admin_can_mark_handled(self):
        from .models import PasswordResetRequest
        User.objects.create_superuser("admin", "a@x.tw", "pw-12345!")
        req = PasswordResetRequest.objects.create(username="x1", contact="0912")
        self.client.login(username="admin", password="pw-12345!")
        self.assertContains(self.client.get("/admin/accounts/passwordresetrequest/"), "待處理")
        self.client.post("/admin/accounts/passwordresetrequest/", {"action": "mark_handled", "_selected_action": [req.id]})
        req.refresh_from_db()
        self.assertIsNotNone(req.handled_at)


@PLAIN_STATIC
class LoginErrorMessageTests(TestCase):
    """登入失敗分開提示：尚未註冊／密碼錯誤，各附下一步連結。"""

    def setUp(self):
        User.objects.create_user("wang01", password="abc123")

    def test_unknown_username_says_not_registered(self):
        response = self.client.post("/login/", {"username": "nobody9", "password": "abc123"})
        self.assertContains(response, "此帳戶名尚未註冊")
        self.assertContains(response, '<a href="/register/">前往註冊</a>', html=True)

    def test_wrong_password_says_password_wrong(self):
        response = self.client.post("/login/", {"username": "wang01", "password": "wrong1"})
        self.assertContains(response, "密碼錯誤")
        self.assertNotContains(response, "尚未註冊")
        self.assertContains(response, "忘記密碼？")

    def test_correct_login_still_works(self):
        response = self.client.post("/login/", {"username": "wang01", "password": "abc123"})
        self.assertEqual(response.status_code, 302)
