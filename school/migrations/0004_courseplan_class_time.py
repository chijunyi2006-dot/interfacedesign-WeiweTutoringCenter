"""
費用方案新增「上課時間」欄位，並為現有方案填入示意時間（使用者回饋：師資卡片與比較表要看得到上課時間）。
示意時間依方案名稱判斷：實體／直播 → 週六上午或週日下午；雲端 → 隨時觀看。實際時段請在後台「費用方案」修改。
只會填「上課時間是空白」的方案，不會蓋掉已經在後台改過的值。
"""
from django.db import migrations, models

SAMPLE_TIMES = (
    ("實體", "週六 09:00–12:00、週日 13:30–16:30"),
    ("直播", "週六 09:00–12:00、週日 13:30–16:30（與實體班同步）"),
    ("雲端", "隨時觀看（期限內不限次數）"),
)


def fill_sample_times(apps, schema_editor):
    CoursePlan = apps.get_model("school", "CoursePlan")
    for plan in CoursePlan.objects.filter(class_time=""):
        for keyword, time_text in SAMPLE_TIMES:
            if keyword in plan.name:
                plan.class_time = time_text
                plan.save(update_fields=["class_time"])
                break


class Migration(migrations.Migration):

    dependencies = [
        ("school", "0003_more_courses"),
    ]

    operations = [
        migrations.AddField(
            model_name="courseplan",
            name="class_time",
            field=models.CharField(blank=True, help_text="例如：週六 09:00–12:00；雲端班可填「隨時觀看」",
                                   max_length=100, verbose_name="上課時間"),
        ),
        migrations.RunPython(fill_sample_times, migrations.RunPython.noop),
    ]
