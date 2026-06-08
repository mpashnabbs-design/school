from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import ai_engine.models


class Migration(migrations.Migration):

    dependencies = [
        ('ai_engine', '0003_textbook_extract_settings_and_question_count'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='textbook',
            name='is_archive',
            field=models.BooleanField(
                default=False,
                help_text='PDF یک‌بار در آرشیو — همه معلمان می‌توانند استفاده کنند.',
                verbose_name='آرشیو مدرسه',
            ),
        ),
        migrations.AddField(
            model_name='textbook',
            name='archive_source',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name='teacher_copies',
                to='ai_engine.textbook',
                verbose_name='منبع آرشیو',
            ),
        ),
        migrations.AlterField(
            model_name='textbook',
            name='pdf_file',
            field=models.FileField(
                blank=True,
                upload_to=ai_engine.models.textbook_upload_to,
                verbose_name='فایل PDF',
            ),
        ),
    ]
