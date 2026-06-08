from django.db import migrations, models

import games.models


class Migration(migrations.Migration):

    dependencies = [
        ('games', '0002_gameattempt_hints_total'),
    ]

    operations = [
        migrations.AddField(
            model_name='gamequestion',
            name='figure_image',
            field=models.ImageField(
                blank=True,
                null=True,
                upload_to=games.models.game_question_figure_upload_to,
                verbose_name='شکل سوال',
            ),
        ),
    ]
