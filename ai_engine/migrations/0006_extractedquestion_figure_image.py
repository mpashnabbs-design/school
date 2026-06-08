from django.db import migrations, models

import ai_engine.models


class Migration(migrations.Migration):

    dependencies = [
        ('ai_engine', '0005_question_validation'),
    ]

    operations = [
        migrations.AddField(
            model_name='extractedquestion',
            name='figure_image',
            field=models.ImageField(
                blank=True,
                null=True,
                upload_to=ai_engine.models.question_figure_upload_to,
                verbose_name='شکل سوال',
            ),
        ),
    ]
