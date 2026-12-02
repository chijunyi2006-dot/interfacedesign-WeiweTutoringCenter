"""
全站共用的「考試類別 → 科系」清單（導覽列「主要課程」下拉選單、首頁「依考試類別找課程」都用它）。
直接從資料庫的課程整理出來：後台新增某類別／科系的課程後，選單就會自動出現，不會漏掉分類。
"""
from django.db.models import Count
from django.urls import reverse
from django.utils.functional import SimpleLazyObject
from django.utils.http import urlencode

from .models import CATEGORY_CHOICES, DEPARTMENT_CHOICES, Course, Teacher

# 選單上的顯示名稱（沒列到的就用科系原名）
SHORT_NAMES = {
    "研究所": {"資訊工程類": "資訊工程所", "電機電子類": "電機所", "機械類": "機械所", "商管類": "商研所", "材料化工類": "材料化工所"},
    "公職/國營": {"資訊工程類": "國營事業－資訊類", "電機電子類": "國營事業－電機類", "機械類": "國營事業－機械類",
                 "商管類": "國營事業－商管類", "材料化工類": "國營事業－化工類"},
}


def exam_categories():
    """[{category, label, count, url, departments: [{department, label, count, url}]}]，依 CATEGORY_CHOICES 的順序。"""
    rows = Course.objects.values("category", "department").annotate(count=Count("id"))
    by_category = {}
    for row in rows:
        by_category.setdefault(row["category"], []).append(row)
    # 研究所的各所連到「該所的考科與師資」（作業一 Flow 2）；沒有老師資料的科系就連到課程
    teacher_depts = set(Teacher.objects.filter(category="研究所").values_list("department", flat=True))
    course_url = reverse("course_list")
    teacher_url = reverse("teacher_list")
    result = []
    for category, label in CATEGORY_CHOICES:
        order = [key for key, _ in DEPARTMENT_CHOICES]          # 固定依科系清單順序，選單才不會因課程數變動而跳來跳去
        depts = sorted(by_category.get(category, []),
                       key=lambda r: order.index(r["department"]) if r["department"] in order else len(order))
        departments = []
        for row in depts:
            dept = row["department"]
            base = teacher_url if category == "研究所" and dept in teacher_depts else course_url
            departments.append({
                "department": dept, "label": SHORT_NAMES.get(category, {}).get(dept, dept), "count": row["count"],
                "url": base + "?" + urlencode({"category": category, "department": dept}),
            })
        result.append({
            "category": category, "label": label.replace("/", "／"), "count": sum(d["count"] for d in departments),
            "url": course_url + "?" + urlencode({"category": category}), "departments": departments,
        })
    return result


def nav_categories(request):
    # 延遲計算：只有真的用到選單的頁面才查資料庫（後台等頁面不會多跑查詢）
    return {"nav_categories": SimpleLazyObject(exam_categories)}
