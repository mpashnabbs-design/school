from django.db import migrations, models


def refresh_question_counts(apps, schema_editor):
    Textbook = apps.get_model('ai_engine', 'Textbook')
    ExtractedQuestion = apps.get_model('ai_engine', 'ExtractedQuestion')
    for textbook in Textbook.objects.all():
        count = ExtractedQuestion.objects.filter(textbook_id=textbook.pk).count()
        if textbook.question_count != count:
            textbook.question_count = count
            textbook.save(update_fields=['question_count'])


class Migration(migrations.Migration):

    dependencies = [
        ('ai_engine', '0002_alter_textbook_status_extractedquestion'),
    ]

    operations = [
        migrations.AddField(
            model_name='textbook',
            name='extract_max_questions',
            field=models.PositiveSmallIntegerField(default=15, verbose_name='تعداد سوال درخواستی'),
        ),
        migrations.AddField(
            model_name='textbook',
            name='extract_target_difficulty',
            field=models.PositiveSmallIntegerField(default=2, verbose_name='سختی هدف استخراج'),
        ),
        migrations.RunPython(refresh_question_counts, migrations.RunPython.noop),
    ]
