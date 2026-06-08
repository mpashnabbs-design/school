from django.db import models

from accounts.models import User


def game_question_figure_upload_to(instance, filename: str) -> str:
    from pathlib import Path
    import uuid

    ext = Path(filename).suffix.lower() or '.png'
    unique = uuid.uuid4().hex[:10]
    return f'games/figures/{instance.game_id}/{unique}{ext}'


class GameTheme(models.TextChoices):
    QUIZ = 'quiz', 'کوییز رنگی'
    MARKET = 'market', 'بازار ریاضی'
    SPACE = 'space', 'ماموریت فضایی'


class Game(models.Model):
    title = models.CharField('عنوان بازی', max_length=200)
    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='games',
        verbose_name='معلم',
    )
    school = models.ForeignKey(
        'schools.School',
        on_delete=models.CASCADE,
        related_name='games',
        verbose_name='مدرسه',
    )
    textbook = models.ForeignKey(
        'ai_engine.Textbook',
        on_delete=models.CASCADE,
        related_name='games',
        verbose_name='کتاب درسی',
    )
    grade = models.ForeignKey(
        'schools.Grade',
        on_delete=models.CASCADE,
        related_name='games',
        verbose_name='پایه',
    )
    classroom = models.ForeignKey(
        'schools.ClassRoom',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='games',
        verbose_name='کلاس',
    )
    study_field = models.ForeignKey(
        'schools.StudyField',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='games',
        verbose_name='رشته',
    )
    theme = models.CharField(
        'تم',
        max_length=20,
        choices=GameTheme.choices,
        default=GameTheme.QUIZ,
    )
    is_published = models.BooleanField('منتشر شده', default=False)
    question_count = models.PositiveIntegerField('تعداد سوال', default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'بازی'
        verbose_name_plural = 'بازی‌ها'
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def target_label(self) -> str:
        if self.classroom_id:
            return str(self.classroom)
        if self.study_field_id:
            return str(self.study_field)
        return self.grade.title


class GameQuestion(models.Model):
    """اسnapshot سوال تأییدشده — جواب فقط سمت سرور."""
    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name='game_questions',
        verbose_name='بازی',
    )
    extracted_question = models.ForeignKey(
        'ai_engine.ExtractedQuestion',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='game_usages',
        verbose_name='سوال منبع',
    )
    order = models.PositiveIntegerField('ترتیب', default=0)
    text = models.TextField('متن سوال')
    answer = models.CharField('پاسخ', max_length=500)
    figure_image = models.ImageField(
        'شکل سوال',
        upload_to=game_question_figure_upload_to,
        blank=True,
        null=True,
    )
    difficulty = models.PositiveSmallIntegerField('سختی', default=1)
    topic = models.CharField('موضوع', max_length=50, default='ریاضی')

    class Meta:
        verbose_name = 'سوال بازی'
        verbose_name_plural = 'سوالات بازی'
        ordering = ['order', 'id']

    def __str__(self):
        return self.text[:60]


class GameAttempt(models.Model):
    game = models.ForeignKey(
        Game,
        on_delete=models.CASCADE,
        related_name='attempts',
        verbose_name='بازی',
    )
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='game_attempts',
        verbose_name='دانش‌آموز',
    )
    score = models.PositiveIntegerField('امتیاز', default=0)
    total_questions = models.PositiveIntegerField('تعداد سوال', default=0)
    correct_count = models.PositiveIntegerField('پاسخ درست', default=0)
    hints_total = models.PositiveIntegerField('تعداد راهنمایی', default=0)
    answers_json = models.JSONField('پاسخ‌ها', default=list, blank=True)
    completed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'تلاش بازی'
        verbose_name_plural = 'تلاش‌های بازی'
        ordering = ['-completed_at']

    def __str__(self):
        return f'{self.student} — {self.game.title}'
