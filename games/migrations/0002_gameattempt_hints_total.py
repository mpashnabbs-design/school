from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('games', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='gameattempt',
            name='hints_total',
            field=models.PositiveIntegerField(default=0, verbose_name='تعداد راهنمایی'),
        ),
    ]
