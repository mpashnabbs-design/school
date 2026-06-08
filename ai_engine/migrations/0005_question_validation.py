from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('ai_engine', '0004_textbook_archive'),
    ]

    operations = [
        migrations.AddField(
            model_name='extractedquestion',
            name='ai_verified',
            field=models.BooleanField(default=False, verbose_name='تأیید AI دوم'),
        ),
        migrations.AddField(
            model_name='extractedquestion',
            name='validation_note',
            field=models.CharField(blank=True, max_length=500, verbose_name='یادداشت اعتبارسنج'),
        ),
        migrations.AddField(
            model_name='textbook',
            name='extracted_questions_rejected',
            field=models.JSONField(
                blank=True,
                default=list,
                help_text='سوال‌هایی که AI اعتبارسنج رد کرد',
                verbose_name='سوالات ردشده AI',
            ),
        ),
    ]
