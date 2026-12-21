"""首頁考試資訊與類別、導覽列：python manage.py test school"""
from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase, override_settings

from .models import Course, News, Teacher


def course(category, department, title):
    return Course.objects.create(category=category, department=department, title=title, subjects="x",
                                 teaching_mode="實體", price_note="x", syllabus="x")


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class HomeAndNavTests(TestCase):
    def setUp(self):
        Course.objects.all().delete()          # 清掉資料遷移 0003 加的課程，只用這裡的測試資料
        course("研究所", "資訊工程類", "資工所")
        course("研究所", "材料化工類", "材料所")
        course("轉學考", "商管類", "轉學考商管")
        course("公職/國營", "機械類", "國營機械")
        Teacher.objects.create(name="王老師", subject="DS", category="研究所", department="資訊工程類", tagline="x",
                               education="x", highlights="x")
        News.objects.create(category="研究所考試資訊", title="115 研究所簡章公告", date=date(2026, 11, 1))
        News.objects.create(category="轉學考考試資訊", title="轉學考報名開始", date=date(2026, 11, 2))
        News.objects.create(category="公職國營考試資訊", title="台電新進僱員甄試", date=date(2026, 11, 3))

    def test_dropdown_lists_every_category_and_department(self):
        html = self.client.get("/").content.decode()
        menu = html[html.index('class="dropdown-menu"'):html.index("全部課程方案")]
        for text in ("研究所", "資訊工程所", "材料化工所", "轉學考", "商管類", "公職／國營", "國營事業－機械類"):
            self.assertIn(text, menu)
        # 研究所有老師資料的所 → 師資頁；沒有的 → 課程頁
        self.assertIn('href="/teachers/?category=%E7%A0%94%E7%A9%B6%E6%89%80&amp;department=%E8%B3%87', menu)
        self.assertIn('href="/courses/?category=%E7%A0%94%E7%A9%B6%E6%89%80&amp;department=%E6%9D%90', menu)

    def test_home_exam_info_for_all_three_categories(self):
        html = self.client.get("/").content.decode()
        for text in ("依考試類別找課程", "考試資訊", "115 研究所簡章公告", "轉學考報名開始", "台電新進僱員甄試",
                     "看轉學考課程（1）", "看公職／國營課程（1）"):
            self.assertIn(text, html)

    def test_empty_category_message(self):
        Course.objects.filter(category="轉學考").delete()
        News.objects.filter(category="轉學考考試資訊").delete()
        html = self.client.get("/").content.decode()
        self.assertIn("目前沒有轉學考考試資訊", html)
        self.assertIn("課程建置中", html)

    def test_learning_and_member_are_separate_pages(self):
        """雲端學習（上課）和會員中心（帳號、回饋）是兩個不同頁面，導覽列各一個入口。"""
        user = User.objects.create_user("wang01", password="abc123", first_name="小明")
        self.client.force_login(user)
        html = self.client.get("/learning/").content.decode()
        nav = html[html.index('id="siteNav"'):html.index("</nav>", html.index('id="siteNav"'))]
        self.assertEqual(nav.count('href="/learning/"'), 1)                 # 雲端學習
        self.assertIn('class="nav-link nav-member" href="/member/"', nav)   # 使用者名稱 → 會員中心
        self.assertEqual(nav.count('href="/member/"'), 1)
        self.assertIn("我的收藏課程", html)
        self.assertNotIn("我的意見回饋", html)
        member = self.client.get("/member/").content.decode()
        self.assertIn("我的意見回饋", member)
        self.assertIn("帳號功能", member)
        self.assertNotIn("課程單元與下載區", member)

    def test_learning_requires_login(self):
        self.assertRedirects(self.client.get("/learning/"), "/login/?next=/learning/", fetch_redirect_response=False)


class MoreCoursesMigrationTests(TestCase):
    """資料遷移 0003：每個類別×科系都有課程，且每門課都有費用方案與單元。"""

    def test_courses_cover_every_category_and_department(self):
        from importlib import import_module
        data = import_module("school.migrations.0003_more_courses")
        titles = [c[2] for c in data.COURSES]
        self.assertEqual(len(titles), len(set(titles)))                      # 名稱不重複
        added = Course.objects.filter(title__in=titles)
        self.assertEqual(added.count(), len(titles))
        combos = set(added.values_list("category", "department"))
        self.assertEqual(len(combos), 14)                                     # 研究所 5＋轉學考 4＋公職 5
        for c in added:
            self.assertTrue(c.plans.exists(), c.title)
            self.assertTrue(c.units.exists(), c.title)
            for plan in c.plans.all():
                self.assertLessEqual(plan.price_min, plan.price_max)
                self.assertIn(plan.name.replace("班", "")[:2], c.teaching_mode)   # 方案對應授課方式

    def test_course_pages_render(self):
        with self.settings(STORAGES={
            "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
            "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
        }):
            self.assertContains(self.client.get("/courses/"), "國營事業聯招 機械類 全修班")
            c = Course.objects.get(title="資工所 單科衝刺｜資料結構與演算法")
            page = self.client.get(f"/courses/{c.id}/")
            self.assertContains(page, "圖論：BFS／DFS、最短路徑、最小生成樹")
            self.assertContains(page, "雲端隨選班")
            self.assertContains(page, "NT$ 14,000 ～ NT$ 22,000")         # 價格有千分位


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class FeedbackImprovementTests(TestCase):
    """12/05 使用者回饋改進：上課時間、費用顯示、科目篩選、課程比較、師資卡片開課資訊。"""

    def setUp(self):
        Course.objects.all().delete()
        self.ds = Course.objects.create(category="研究所", department="資訊工程類", title="資工所 資料結構班",
                                        subjects="資料結構、演算法", teaching_mode="實體面授／雲端隨選",
                                        price_note="x", syllabus="x", is_featured=True)
        self.ds.plans.create(name="實體面授班", schedule="x", feature="x", price_min=20000, price_max=30000,
                             class_time="週六 09:00–12:00")
        self.ds.plans.create(name="雲端隨選班", schedule="x", feature="x", price_min=15000, price_max=22500,
                             class_time="隨時觀看（期限內不限次數）")
        self.math = Course.objects.create(category="研究所", department="電機電子類", title="電機所 工數班",
                                          subjects="工程數學（微分方程、線性代數）、電路學", teaching_mode="實體面授",
                                          price_note="x", syllabus="x")
        self.teacher = Teacher.objects.create(name="王大明", subject="資料結構", category="研究所",
                                              department="資訊工程類", rating=4.8, success_count=30,
                                              tagline="圖解觀念", education="x", highlights="x")
        self.ds.teachers.add(self.teacher)

    def test_split_subjects_keeps_parenthesis_together(self):
        self.assertEqual(self.math.subject_list, ["工程數學", "電路學"])
        self.assertEqual(self.ds.subject_list, ["資料結構", "演算法"])

    def test_migration_filled_sample_class_times(self):
        from school.models import CoursePlan
        # 資料遷移 0003 的課程方案都在 0004 填了示意上課時間（這個測試類別的 setUp 刪掉的不算）
        self.assertFalse(CoursePlan.objects.filter(class_time="").exclude(course__in=[self.ds, self.math]).exists())

    def test_course_list_has_subject_filter_price_time_and_compare(self):
        html = self.client.get("/courses/").content.decode()
        self.assertIn('data-filter="subject" data-match="list"', html)
        self.assertIn('<option value="工程數學">工程數學</option>', html)
        self.assertIn('data-subject="|資料結構|演算法|"', html)
        self.assertIn("NT$ 15,000 起", html)                       # 最低方案價
        self.assertIn("實體面授班：週六 09:00–12:00", html)         # 上課時間
        self.assertIn('data-compare-dialog="courseCompareDialog"', html)
        self.assertIn('data-compare-min-num="15000"', html)
        self.assertIn("data-filter-chips", html)

    def test_home_card_shows_price(self):
        self.assertContains(self.client.get("/"), "NT$ 15,000 起")

    def test_teacher_card_shows_course_price_and_time_on_one_rating_line(self):
        html = self.client.get("/teachers/").content.decode()
        self.assertIn("開課：資工所 資料結構班", html)
        self.assertIn("上課時間：週六 09:00–12:00／隨時觀看", html)  # 括號說明拿掉、去重複
        self.assertIn('data-compare-price="NT$ 15,000 起"', html)
        self.assertIn('class="rating-line"', html)
        self.assertIn('data-compare-same="compareSubject"', html)

    def test_course_detail_shows_class_time(self):
        self.assertContains(self.client.get(f"/courses/{self.ds.id}/"), "<b>上課時間：</b>週六 09:00–12:00", html=False)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class NavHomeLinkTests(TestCase):
    """使用者回饋：註冊、查完課程後不會想到點 Logo 回首頁 → 導覽列第一項放「首頁」。"""

    def test_nav_has_home_link_first(self):
        for path in ("/", "/courses/", "/register/"):
            html = self.client.get(path).content.decode()
            nav = html[html.index('id="siteNav"'):]
            first_link = nav[nav.index('<a class="nav-link"'):]
            self.assertTrue(first_link.startswith('<a class="nav-link" href="/">'), path)
            self.assertIn("首頁</a>", first_link[:400])


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class HomeGuideTests(TestCase):
    """使用者回饋 #26：剛進來資訊太多、沒有說明 → 首頁三步驟引導＋各區塊一句說明。"""

    def test_home_has_steps_and_section_descriptions(self):
        html = self.client.get("/").content.decode()
        self.assertIn('class="hero-steps"', html)
        self.assertIn("選你的身分或考試類別", html)
        self.assertGreaterEqual(html.count('class="section-desc'), 4)


@override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})
class NewsPageTests(TestCase):
    """使用者回饋：首頁公告點不進去看訊息 → 每則消息有內容頁，另有全部消息列表。"""

    def setUp(self):
        from datetime import date
        from school.models import News
        self.n1 = News.objects.create(category="最新消息", title="寒假班開始報名", date=date(2026, 12, 20),
                                      content="第一行說明\n第二行說明")
        self.n2 = News.objects.create(category="研究所考試資訊", title="研究所考試日期公告", date=date(2026, 12, 18))

    def test_home_items_link_to_detail(self):
        html = self.client.get("/").content.decode()
        self.assertIn(f'href="/news/{self.n1.id}/"', html)
        self.assertIn(f'href="/news/{self.n2.id}/"', html)
        self.assertIn('href="/news/"', html)

    def test_detail_shows_content_and_fallback(self):
        html = self.client.get(f"/news/{self.n1.id}/").content.decode()
        self.assertIn("寒假班開始報名", html)
        self.assertIn("第一行說明<br>第二行說明", html)
        empty = self.client.get(f"/news/{self.n2.id}/").content.decode()
        self.assertIn("這則公告沒有更多說明", empty)
        self.assertEqual(self.client.get("/news/9999/").status_code, 404)

    def test_list_filters_by_category(self):
        html = self.client.get("/news/?category=研究所考試資訊").content.decode()
        self.assertIn("研究所考試日期公告", html)
        self.assertNotIn("寒假班開始報名", html)
