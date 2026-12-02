"""python manage.py test tracking：驗證兩個 API 的成功與失敗情況。"""
import json

from django.test import Client, TestCase, override_settings
from django.utils import timezone

from .models import Feedback, UIEvent


def valid_event(**changes):
    event = {
        "event_id": "evt-1", "session_id": "sess-1", "seq": 1, "event_type": "nav_click",
        "page_id": "home", "target_id": "nav_teachers", "occurred_at": "2026-11-16T05:20:31.000Z",
        "ui_version": "v1", "test_phase": "week11", "data": {"result_count": 4},
    }
    event.update(changes)
    return event


class EventApiTests(TestCase):
    def post(self, payload, client=None):
        client = client or Client()
        body = payload if isinstance(payload, str) else json.dumps(payload)
        return client.post("/api/events/", body, content_type="application/json")

    def test_saves_valid_event(self):
        response = self.post(valid_event())
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["success"])
        record = UIEvent.objects.get(id=response.json()["id"])
        self.assertEqual((record.event_type, record.page_id, record.data["result_count"]), ("nav_click", "home", 4))

    def test_duplicate_event_id_is_saved_once(self):
        self.post(valid_event())
        response = self.post(valid_event())
        self.assertEqual(response.status_code, 200)
        self.assertEqual(UIEvent.objects.count(), 1)

    def test_missing_required_field_is_400(self):
        event = valid_event()
        del event["page_id"]
        response = self.post(event)
        self.assertEqual(response.status_code, 400)
        self.assertEqual(UIEvent.objects.count(), 0)

    def test_bad_json_and_non_object_are_400(self):
        self.assertEqual(self.post("{壞掉的 json").status_code, 400)
        self.assertEqual(self.post("[1, 2]").status_code, 400)

    def test_bad_time_seq_and_data_are_400(self):
        self.assertEqual(self.post(valid_event(occurred_at="昨天")).status_code, 400)
        self.assertEqual(self.post(valid_event(occurred_at="2026-11-16T05:20:31")).status_code, 400)  # 沒有時區
        self.assertEqual(self.post(valid_event(seq="abc")).status_code, 400)
        self.assertEqual(self.post(valid_event(data=[1])).status_code, 400)

    def test_optional_fields_default_to_empty(self):
        event = valid_event()
        for name in ("target_id", "ui_version", "test_phase", "data"):
            del event[name]
        response = self.post(event)
        self.assertEqual(response.status_code, 200)
        record = UIEvent.objects.get()
        self.assertEqual((record.target_id, record.ui_version, record.data), ("", "", {}))

    def test_get_is_405_and_missing_csrf_is_403(self):
        self.assertEqual(Client().get("/api/events/").status_code, 405)
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(self.post(valid_event(), strict).status_code, 403)


    def test_data_keeps_only_whitelisted_fields(self):
        data = {"result_count": 4, "phone": "0912345678", "selected_value": "研" * 100, "nested": {"a": 1}}
        response = self.post(valid_event(data=data))
        self.assertEqual(response.status_code, 200)
        record = UIEvent.objects.get()
        self.assertEqual(set(record.data), {"result_count", "selected_value"})
        self.assertEqual(len(record.data["selected_value"]), 60)

    def test_seq_must_be_real_integer_in_range(self):
        for bad in (True, 2.7, -1, 2_147_483_648, "1.5"):
            self.assertEqual(self.post(valid_event(event_id=f"e{bad}", seq=bad)).status_code, 400, bad)
        self.assertEqual(self.post(valid_event(seq="3")).status_code, 200)
        self.assertEqual(UIEvent.objects.get().seq, 3)

    def test_impossible_date_and_blank_required_are_400(self):
        self.assertEqual(self.post(valid_event(occurred_at="2026-13-40T05:20:31Z")).status_code, 400)
        self.assertEqual(self.post(valid_event(session_id="   ")).status_code, 400)

    def test_nul_characters_are_removed(self):
        response = self.post(valid_event(target_id="nav\x00_x", data={"reason": "a\x00b"}))
        self.assertEqual(response.status_code, 200)
        record = UIEvent.objects.get()
        self.assertEqual((record.target_id, record.data["reason"]), ("nav_x", "ab"))

    def test_oversized_body_is_413(self):
        response = self.post(valid_event(target_id="x" * 11_000))
        self.assertEqual(response.status_code, 413)


WHO = {"student_id": "b11317050", "name": " 王小明 ", "group_no": 1, "features": ["course_search"]}


class FeedbackApiTests(TestCase):
    def post(self, payload, client=None):
        client = client or Client()
        return client.post("/api/feedback/", json.dumps(payload), content_type="application/json")

    def test_saves_feedback(self):
        response = self.post({**WHO, "page_id": "courses", "rating": "dislike", "comment": " 找不到費用 "})
        self.assertEqual(response.status_code, 200)
        record = Feedback.objects.get(id=response.json()["id"])
        self.assertEqual((record.page_id, record.rating, record.comment), ("courses", "dislike", "找不到費用"))
        # 學號轉大寫、姓名去空白、組別存成數字
        self.assertEqual((record.student_id, record.name, record.group_no), ("B11317050", "王小明", 1))
        self.assertEqual(record.group_label, "第 01 組")

    def test_student_id_format_message(self):
        response = self.post({**WHO, "student_id": "111317050", "page_id": "home", "rating": "like", "comment": "好用"})
        self.assertEqual(response.status_code, 400)
        self.assertIn("學號格式不符", response.json()["message"])
        ok = self.post({**WHO, "student_id": "m11317050", "page_id": "home", "rating": "like", "comment": "好用"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(Feedback.objects.get().student_id, "M11317050")

    def test_features_required_and_whitelisted(self):
        base = {**WHO, "page_id": "home", "rating": "like", "comment": "好用"}
        for bad in ([], None, "course_search", ["hack"], ["course_search", 3], [["faq"]]):
            response = self.post({**base, "features": bad})
            self.assertEqual(response.status_code, 400, bad)
        self.assertIn("至少勾選一個", self.post({**base, "features": []}).json()["message"])
        payload = dict(base); payload.pop("features")
        self.assertEqual(self.post(payload).status_code, 400)
        ok = self.post({**base, "features": ["faq", "course_search", "faq"]})
        self.assertEqual(ok.status_code, 200)
        record = Feedback.objects.get()
        self.assertEqual(record.features, ["course_search", "faq"])        # 去重、依清單順序
        self.assertEqual(record.features_label, "課程搜尋與篩選、常見問題")
        body = ok.json()
        self.assertEqual(body["features"], ["課程搜尋與篩選", "常見問題"])
        self.assertRegex(body["created_at"], r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$")

    def test_template_checkboxes_match_backend_list(self):
        import re
        from .models import FEEDBACK_FEATURES
        html = open("templates/partials/feedback.html", encoding="utf-8").read()
        values = re.findall(r'name="features" value="([^"]+)">([^<]+)</label>', html)
        self.assertEqual(values, FEEDBACK_FEATURES)

    def test_group_accepts_numeric_string(self):
        response = self.post({**WHO, "group_no": "07", "page_id": "home", "rating": "like", "comment": "好用"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(Feedback.objects.get().group_no, 7)

    def test_student_fields_are_required_and_validated(self):
        base = {**WHO, "page_id": "home", "rating": "like", "comment": "好用"}
        bad = ({"student_id": ""}, {"student_id": "   "}, {"student_id": "B1"}, {"student_id": "B113-1705"},
               {"student_id": 11317050}, {"student_id": "111317050"}, {"student_id": "B1131705"},
               {"student_id": "B113170500"}, {"student_id": "１11317050"}, {"name": ""}, {"name": "  "}, {"name": "字" * 31}, {"name": ["王"]},
               {"group_no": None}, {"group_no": 0}, {"group_no": 100}, {"group_no": 1.5}, {"group_no": True},
               {"group_no": "一"})
        for change in bad:
            self.assertEqual(self.post({**base, **change}).status_code, 400, change)
        for key in ("student_id", "name", "group_no"):
            payload = dict(base); payload.pop(key)
            self.assertEqual(self.post(payload).status_code, 400, key)
        self.assertEqual(Feedback.objects.count(), 0)

    def test_rejects_bad_input(self):
        base = {**WHO, "page_id": "home", "rating": "like", "comment": "好用"}
        for change in ({"page_id": "hacker"}, {"rating": "meh"}, {"comment": "   "}, {"comment": "字" * 2001}, {"comment": 5},
                       {"page_id": ["home"]}, {"page_id": {"a": 1}}, {"rating": ["like"]}):
            self.assertEqual(self.post({**base, **change}).status_code, 400, change)
        self.assertEqual(Feedback.objects.count(), 0)

    def test_missing_csrf_is_403(self):
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(self.post({**WHO, "page_id": "home", "rating": "like", "comment": "好用"}, strict).status_code, 403)


# 測試時 DEBUG=False，正式設定的 CompressedManifest 需要先 collectstatic；測試改用一般的靜態檔儲存
@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class StatsTests(TestCase):
    """統計頁：權限、各頁停留時間、功能排行、CSV。"""

    def add(self, n, event_type, page_id, target_id="page", session="s1", **data):
        UIEvent.objects.create(event_id=f"e{UIEvent.objects.count()}-{n}", session_id=session, seq=n,
                               event_type=event_type, page_id=page_id, target_id=target_id,
                               occurred_at=timezone.now(), data=data)

    def setUp(self):
        from django.contrib.auth.models import User
        self.staff = User.objects.create_user("admin", password="pw-12345!", is_staff=True)
        self.normal = User.objects.create_user("student", password="pw-12345!")
        # 首頁：2 次瀏覽（2 位訪客），停留 10 秒＋20 秒＋超長的一段（應被限制在 30 分鐘）
        self.add(1, "page_view", "home", session="s1")
        self.add(2, "page_duration", "home", session="s1", visible_ms=10_000, reason="pagehide")
        self.add(3, "page_view", "home", session="s2")
        self.add(4, "page_duration", "home", session="s2", visible_ms=20_000, reason="hidden")
        self.add(5, "page_duration", "home", session="s2", visible_ms=99_999_999, reason="pagehide")
        # 師資頁：1 次瀏覽、停留 5 秒
        self.add(6, "page_view", "teachers", session="s1")
        self.add(7, "page_duration", "teachers", session="s1", visible_ms=5_000)
        # 功能：導覽列點師資 3 次（2 位訪客）、搜尋 1 次（0 筆結果）、篩選 1 次
        for i, s in enumerate(["s1", "s1", "s2"]):
            self.add(10 + i, "nav_click", "home", "nav_teachers", session=s)
        self.add(20, "search", "teachers", "teacherKeyword", keyword_length=3, result_count=0)
        self.add(21, "filter_change", "courses", "filter_category", filter_name="category", selected_value="研究所")
        Feedback.objects.create(student_id="B11317050", name="王小明", group_no=1, page_id="home", rating="like", comment="讚",
                                features=["course_search", "faq"])
        Feedback.objects.create(page_id="home", rating="dislike", comment="舊資料沒有學號")

    def test_only_staff_can_open(self):
        for url in ("/stats/", "/stats/feedback.csv", "/stats/events.csv", "/stats/summary.csv"):
            self.assertEqual(self.client.get(url).status_code, 302, url)          # 未登入 → 導到登入頁
            self.client.force_login(self.normal)
            self.assertEqual(self.client.get(url).status_code, 302, url)          # 一般會員也不行
            self.client.logout()

    def test_numbers(self):
        from .stats import MAX_SEGMENT_MS, build_stats
        stats = build_stats()
        pages = {row["page_id"]: row for row in stats["pages"]}
        self.assertEqual((pages["home"]["views"], pages["home"]["visitors"]), (2, 2))
        self.assertEqual(pages["home"]["total_ms"], 10_000 + 20_000 + MAX_SEGMENT_MS)
        self.assertEqual(pages["teachers"]["avg_text"], "5 秒")
        top = stats["features"][0]
        self.assertEqual((top["target_id"], top["count"], top["visitors"], top["label"]),
                         ("nav_teachers", 3, 2, "導覽列／頁尾：師資介紹"))
        self.assertEqual((stats["search"]["total"], stats["search"]["zero"]), (1, 1))
        self.assertEqual(stats["filters"][0], {"filter": "類別", "value": "研究所", "count": 1})
        self.assertEqual(stats["summary"]["visitors"], 2)
        self.assertEqual(stats["summary"]["feedback"], 2)
        groups = {row["group"]: row["count"] for row in stats["groups"]}
        self.assertEqual(groups["第 01 組"], 1)

    def test_slide_statistics(self):
        """作業二簡報第 7 頁的四項統計＋折線圖資料"""
        from .stats import build_stats
        stats = build_stats()
        pages = {row["page_id"]: row for row in stats["pages"]}
        # 1. 各頁面操作次數：首頁 3 次導覽、師資頁 1 次搜尋、課程頁 1 次篩選（進入頁面與停留不算）
        self.assertEqual((pages["home"]["ops"], pages["teachers"]["ops"], pages["courses"]["ops"]), (3, 1, 1))
        chart = stats["charts"]["page_ops"]
        self.assertEqual((chart["labels"][0], sorted(chart["values"])), ("首頁", [1, 1, 3]))
        # 4. 使用者回饋統計
        fs = stats["feedback_summary"]
        self.assertEqual((fs["total"], fs["like"], fs["dislike"], fs["like_rate"], fs["students"], fs["groups"]), (2, 1, 1, 50, 1, 1))
        by_feature = {row["label"]: row for row in stats["feedback_features"]}
        self.assertEqual(set(by_feature), {"課程搜尋與篩選", "常見問題"})
        self.assertEqual(by_feature["常見問題"]["like"], 1)
        # 每日趨勢：今天 5 次操作、3 次瀏覽、2 位訪客、2 則回饋
        today = stats["daily"][-1]
        self.assertEqual((today["ops"], today["views"], today["visitors"], today["feedback"]), (5, 3, 2, 2))
        self.assertEqual(stats["charts"]["daily"]["values"][-1], 5)
        # 從資料庫讀回的最新紀錄：含點擊與停留
        details = [e["detail"] for e in stats["recent_events"]]
        self.assertEqual(len(stats["recent_events"]), UIEvent.objects.count())
        self.assertIn("前景停留 10 秒", details)
        self.assertIn("師資搜尋框", details)

    def test_date_filters(self):
        from datetime import timedelta
        from .stats import build_stats, filter_events
        old = timezone.now() - timedelta(days=40)
        UIEvent.objects.filter(seq=1).update(occurred_at=old)
        self.assertEqual(build_stats("30")["summary"]["events"], UIEvent.objects.count() - 1)
        today = timezone.localdate()
        events, feedback = filter_events("custom", today, today)
        self.assertEqual((events.count(), feedback.count()), (UIEvent.objects.count() - 1, 2))
        events, _ = filter_events("custom", old.date(), old.date())
        self.assertEqual(events.count(), 1)
        self.client.force_login(self.staff)
        page = self.client.get("/stats/", {"start": today.isoformat(), "end": today.isoformat()})
        self.assertContains(page, "目前顯示：")
        self.assertContains(page, f"start={today.isoformat()}&amp;end={today.isoformat()}")
        self.assertEqual(self.client.get("/stats/", {"start": "not-a-date"}).status_code, 200)
        self.assertEqual(self.client.get("/stats/", {"period": "visit"}).status_code, 200)

    def test_summary_csv(self):
        self.client.force_login(self.staff)
        text = b"".join(self.client.get("/stats/summary.csv").streaming_content).decode("utf-8")
        for heading in ("【1. 各頁面操作次數與 3. 各頁面平均停留時間】", "【2. 各功能使用次數】", "【4. 使用者回饋統計】", "【每日趨勢】"):
            self.assertIn(heading, text)
        self.assertIn("首頁,2,2,3,", text)                       # 首頁：瀏覽 2、訪客 2、操作 3
        self.assertIn("2,1,1,50,1,1", text)                      # 回饋摘要

    def test_page_renders_for_staff(self):
        self.client.force_login(self.staff)
        for period in ("all", "1", "7", "30", "bogus"):
            response = self.client.get("/stats/", {"period": period})
            self.assertEqual(response.status_code, 200, period)
        html = response.content.decode()
        for heading in ("各頁面操作次數", "各功能使用次數", "各頁面平均停留時間", "使用者回饋統計", "每日操作趨勢", "最新操作紀錄（從資料庫讀回）"):
            self.assertIn(heading, html)
        self.assertIn("導覽列／頁尾：師資介紹", html)
        self.assertIn("B11317050", html)
        self.assertNotIn("js/tracker.js", html)       # 統計頁本身不載入 tracker，不記錄
        self.assertNotIn('id="trackerBar"', html)
        self.assertIn("<td class=\"nowrap\">首頁</td>", html)  # 回饋列表的頁面顯示中文名稱

    def test_csv_downloads(self):
        self.client.force_login(self.staff)
        feedback_csv = b"".join(self.client.get("/stats/feedback.csv").streaming_content).decode("utf-8")
        self.assertTrue(feedback_csv.startswith("﻿編號,組別,學號,姓名"))
        self.assertIn("B11317050,王小明,課程搜尋與篩選、常見問題,首頁,有幫助,讚", feedback_csv)
        events_csv = b"".join(self.client.get("/stats/events.csv").streaming_content).decode("utf-8")
        self.assertEqual(events_csv.count("\r\n"), 1 + UIEvent.objects.count())

    def test_empty_database(self):
        UIEvent.objects.all().delete()
        Feedback.objects.all().delete()
        self.client.force_login(self.staff)
        response = self.client.get("/stats/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("這段期間還沒有資料", response.content.decode())


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class FaqPageTests(TestCase):
    def test_faq_page_and_first_question(self):
        import re
        html = self.client.get("/faq/").content.decode()
        questions = re.findall(r"<summary>(.*?)</summary>", html)
        self.assertGreaterEqual(len(questions), 20)
        self.assertIn("回饋", questions[0])                  # 第一題：意見回饋在哪裡填
        self.assertIn("首頁最下方", html)
        self.assertIn('href="/#feedback"', html)

    def test_nav_has_faq_and_home_has_feedback_anchor(self):
        home = self.client.get("/").content.decode()
        self.assertIn('href="/faq/"', home)
        self.assertIn('id="feedback"', home)

    def test_faq_labels_in_stats(self):
        from .stats import target_label
        self.assertEqual(target_label("button_click", "faq_q-feedback"), "常見問題：回饋表單在哪填")


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class FeedbackHandlingTests(TestCase):
    """後台標示已處理（可填說明或跳過）→ 會員中心看到狀態與結果 → 會員回覆滿意度。"""

    def setUp(self):
        from django.contrib.auth.models import User
        self.admin = User.objects.create_superuser("admin", "a@x.tw", "pw-12345!")
        self.user = User.objects.create_user("wang01", password="abc123")
        self.other = User.objects.create_user("lee02", password="abc123")
        base = {"student_id": "B11317000", "name": "王小明", "group_no": 1, "page_id": "home", "rating": "like",
                "features": ["faq"]}
        self.mine = Feedback.objects.create(user=self.user, comment="篩選很好用", **base)
        self.mine2 = Feedback.objects.create(user=self.user, comment="希望加價格排序", **base)
        self.theirs = Feedback.objects.create(user=self.other, comment="別人的回饋", **base)

    def admin_action(self, action, ids, **extra):
        self.client.force_login(self.admin)
        return self.client.post("/admin/tracking/feedback/", {"action": action, "_selected_action": ids, **extra})

    def test_action_shows_note_page_then_marks_with_note(self):
        page = self.admin_action("mark_handled", [self.mine.id])
        self.assertContains(page, "處理說明（選填")
        self.assertContains(page, "跳過說明，直接標示已處理")
        self.mine.refresh_from_db()
        self.assertIsNone(self.mine.handled_at)                 # 只顯示確認頁，還沒改
        self.admin_action("mark_handled", [self.mine.id], confirm="with_note", handled_note="已加上清除篩選按鈕")
        self.mine.refresh_from_db()
        self.assertIsNotNone(self.mine.handled_at)
        self.assertEqual(self.mine.handled_note, "已加上清除篩選按鈕")

    def test_skip_note(self):
        self.admin_action("mark_handled", [self.mine.id, self.mine2.id], confirm="skip", handled_note="不該被存")
        for item in (self.mine, self.mine2):
            item.refresh_from_db()
            self.assertIsNotNone(item.handled_at)
            self.assertEqual(item.handled_note, "")

    def test_change_page_checkbox_and_unmark(self):
        self.client.force_login(self.admin)
        url = f"/admin/tracking/feedback/{self.mine.id}/change/"
        self.assertContains(self.client.get(url), "已處理")
        self.client.post(url, {"mark_handled": "on", "handled_note": "  已回覆  "})
        self.mine.refresh_from_db()
        self.assertEqual((self.mine.is_handled, self.mine.handled_note), (True, "已回覆"))
        Feedback.objects.filter(id=self.mine.id).update(satisfaction="satisfied")
        self.client.post(url, {"handled_note": "已回覆"})          # 取消勾選 → 回到處理中，滿意度清掉
        self.mine.refresh_from_db()
        self.assertEqual((self.mine.is_handled, self.mine.satisfaction), (False, ""))
        # 清單動作：改回處理中
        self.admin_action("mark_handled", [self.mine.id], confirm="skip")
        self.admin_action("mark_unhandled", [self.mine.id])
        self.mine.refresh_from_db()
        self.assertFalse(self.mine.is_handled)

    def test_delete_still_available(self):
        self.admin_action("delete_selected", [self.theirs.id], post="yes")
        self.assertFalse(Feedback.objects.filter(id=self.theirs.id).exists())

    def test_member_sees_own_feedback_and_status(self):
        Feedback.objects.filter(id=self.mine.id).update(handled_at=timezone.now(), handled_note="已加上價格排序")
        self.client.force_login(self.user)
        html = self.client.get("/member/").content.decode()
        self.assertIn(f"回饋編號 #{self.mine.id}", html)
        self.assertIn(f"回饋編號 #{self.mine2.id}", html)
        self.assertNotIn("別人的回饋", html)
        self.assertIn("已加上價格排序", html)
        self.assertIn("處理中", html)
        self.assertIn("你對處理結果滿意嗎", html)

    def test_handled_without_note_shows_default_text(self):
        Feedback.objects.filter(id=self.mine.id).update(handled_at=timezone.now())
        self.client.force_login(self.user)
        self.assertContains(self.client.get("/member/"), "處理結果</b>")

    def test_satisfaction_rules(self):
        url = lambda item: f"/feedback/{item.id}/satisfaction/"
        self.client.force_login(self.user)
        self.client.post(url(self.mine), {"satisfaction": "satisfied"})       # 還在處理中：不能回覆
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.satisfaction, "")
        Feedback.objects.filter(id=self.mine.id).update(handled_at=timezone.now())
        response = self.client.post(url(self.mine), {"satisfaction": "unsatisfied"})
        self.assertRedirects(response, "/member/#my-feedback", fetch_redirect_response=False)
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.satisfaction, "unsatisfied")
        self.client.post(url(self.mine), {"satisfaction": "satisfied"})       # 可以改答案
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.satisfaction, "satisfied")
        self.client.post(url(self.mine), {"satisfaction": "hack"})
        self.mine.refresh_from_db()
        self.assertEqual(self.mine.satisfaction, "satisfied")
        Feedback.objects.filter(id=self.theirs.id).update(handled_at=timezone.now())
        self.assertEqual(self.client.post(url(self.theirs), {"satisfaction": "satisfied"}).status_code, 404)   # 別人的
        self.assertEqual(self.client.get(url(self.mine)).status_code, 405)                                   # 只收 POST
        self.client.logout()
        self.assertIn("/login/", self.client.post(url(self.mine), {"satisfaction": "satisfied"})["Location"])

    def test_stats_counts(self):
        from .stats import build_stats
        Feedback.objects.filter(id=self.mine.id).update(handled_at=timezone.now(), satisfaction="satisfied")
        Feedback.objects.filter(id=self.mine2.id).update(handled_at=timezone.now(), satisfaction="unsatisfied")
        fs = build_stats()["feedback_summary"]
        self.assertEqual((fs["handled"], fs["pending"], fs["satisfied"], fs["unsatisfied"], fs["satisfaction_rate"]),
                         (2, 1, 1, 1, 50))
