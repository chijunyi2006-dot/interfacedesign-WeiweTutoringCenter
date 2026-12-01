"""註冊、登入、註銷、後台的自動測試：python manage.py test accounts"""
from django.contrib.auth.models import User
from django.test import TestCase, override_settings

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
        self.assertContains(wrong, "帳號或密碼錯誤")                # 密碼錯就不透露帳號狀態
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
