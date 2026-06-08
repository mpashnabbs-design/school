import uuid
from pathlib import Path

from django.db import models

from accounts.models import User


class TextbookStatus(models.TextChoices):
    UPLOADED = 'uploaded', 'آپلود شده'
    EXTRACTING = 'extracting', 'در حال استخراج'
    PENDING_REVIEW = 'pending_review', 'در انتظار تأیید معلم'
    APPROVED = 'approved', 'تأیید شده'
    READY = 'ready', 'آماده'  # legacy — معادل pending_review
    FAILED = 'failed', 'خطا'


class QuestionStatus(models.TextChoices):
    PENDING = 'pending', 'در انتظار'
    APPROVED = 'approved', 'تأیید شده'
    REJECTED = 'rejected', 'رد شده'


def textbook_upload_to(instance, filename: str) -> str:
    stem = Path(filename).stem[:80] or 'book'
    suffix = Path(filename).suffix.lower() or '.pdf'
    unique = uuid.uuid4().hex[:12]
    if getattr(instance, 'is_archive', False):
        return f'textbooks/archive/{instance.school_id}/{stem}_{unique}{suffix}'
    teacher_id = instance.teacher_id or 'shared'
    return f'textbooks/{instance.school_id}/{teacher_id}/{stem}_{unique}{suffix}'


def question_figure_upload_to(instance, filename: str) -> str:
    ext = Path(filename).suffix.lower() or '.png'
    unique = uuid.uuid4().hex[:10]
    tb_id = instance.textbook_id or 'unknown'
    return f'questions/figures/{tb_id}/{unique}{ext}'


class Textbook(models.Model):
    title = models.CharField('عنوان', max_length=200)
    teacher = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='textbooks',
        verbose_name='معلم',
    )
    school = models.ForeignKey(
        'schools.School',
        on_delete=models.CASCADE,
        related_name='textbooks',
        verbose_name='مدرسه',
    )
    grade = models.ForeignKey(
        'schools.Grade',
        on_delete=models.CASCADE,
        related_name='textbooks',
        verbose_name='پایه',
    )
    classroom = models.ForeignKey(
        'schools.ClassRoom',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='textbooks',
        verbose_name='کلاس',
    )
    study_field = models.ForeignKey(
        'schools.StudyField',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='textbooks',
        verbose_name='رشته',
    )
    pdf_file = models.FileField('فایل PDF', upload_to=textbook_upload_to, blank=True)
    is_archive = models.BooleanField(
        'آرشیو مدرسه',
        default=False,
        help_text='PDF یک‌بار در آرشیو — همه معلمان می‌توانند استفاده کنند.',
    )
    archive_source = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='teacher_copies',
        verbose_name='منبع آرشیو',
    )
    status = models.CharField(
        'وضعیت',
        max_length=20,
        choices=TextbookStatus.choices,
        default=TextbookStatus.UPLOADED,
    )
    extracted_text = models.TextField('متن استخراج‌شده', blank=True)
    extracted_questions = models.JSONField('سوالات AI', default=list, blank=True)
    extracted_questions_rejected = models.JSONField(
        'سوالات ردشده AI',
        default=list,
        blank=True,
        help_text='سوال‌هایی که AI اعتبارسنج رد کرد',
    )
    question_count = models.PositiveIntegerField('تعداد سوال', default=0)
    extract_max_questions = models.PositiveSmallIntegerField(
        'تعداد سوال درخواستی',
        default=15,
    )
    extract_target_difficulty = models.PositiveSmallIntegerField(
        'سختی هدف استخراج',
        default=2,
    )
    celery_task_id = models.CharField(max_length=50, blank=True)
    error_message = models.TextField('پیام خطا', blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'کتاب درسی'
        verbose_name_plural = 'کتاب‌های درسی'
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def content_source(self) -> 'Textbook':
        """رکورد اصلی PDF و سوالات — آرشیو یا خود کتاب."""
        return self.archive_source or self

    @property
    def is_teacher_copy(self) -> bool:
        return bool(self.archive_source_id)

    @property
    def resolved_pdf(self):
        source = self.content_source
        if not source.pdf_file:
            raise FileNotFoundError('فایل PDF برای این کتاب موجود نیست.')
        return source.pdf_file

    @property
    def display_label(self) -> str:
        if self.is_archive:
            return f'{self.title} (آرشیو)'
        if self.is_teacher_copy:
            return f'{self.title} ← آرشیو'
        return self.title

    @property
    def can_extract(self) -> bool:
        source = self.content_source
        if source.status == TextbookStatus.EXTRACTING and source.is_extract_stale:
            return True
        return source.status in {
            TextbookStatus.UPLOADED,
            TextbookStatus.PENDING_REVIEW,
            TextbookStatus.APPROVED,
            TextbookStatus.READY,
            TextbookStatus.FAILED,
        }

    @property
    def is_extract_stale(self) -> bool:
        """استخراج بیش از ۱۰ دقیقة — معمولاً worker یا AI قطع بوده."""
        source = self.content_source
        if source.status != TextbookStatus.EXTRACTING:
            return False
        from django.utils import timezone
        return (timezone.now() - source.updated_at).total_seconds() > 600

    @property
    def total_question_count(self) -> int:
        return self.content_source.questions.count()

    @property
    def approved_question_count(self) -> int:
        return self.content_source.questions.filter(status=QuestionStatus.APPROVED).count()

    @property
    def pending_question_count(self) -> int:
        return self.content_source.questions.filter(status=QuestionStatus.PENDING).count()

    @property
    def rejected_question_count(self) -> int:
        return self.content_source.questions.filter(status=QuestionStatus.REJECTED).count()

    def question_stats(self) -> dict[str, int]:
        from django.db.models import Count, Q

        row = self.content_source.questions.aggregate(
            total=Count('id'),
            approved=Count('id', filter=Q(status=QuestionStatus.APPROVED)),
            pending=Count('id', filter=Q(status=QuestionStatus.PENDING)),
            rejected=Count('id', filter=Q(status=QuestionStatus.REJECTED)),
        )
        return {
            'total': row['total'] or 0,
            'approved': row['approved'] or 0,
            'pending': row['pending'] or 0,
            'rejected': row['rejected'] or 0,
        }

    @property
    def can_finalize(self) -> bool:
        source = self.content_source
        return (
            source.status in {TextbookStatus.PENDING_REVIEW, TextbookStatus.READY}
            and source.approved_question_count > 0
        )

    @property
    def can_create_game(self) -> bool:
        """حداقل یک سوال تأییدشده — آماده ساخت بازی."""
        source = self.content_source
        return (
            source.approved_question_count > 0
            and source.status in {
                TextbookStatus.PENDING_REVIEW,
                TextbookStatus.READY,
                TextbookStatus.APPROVED,
            }
        )

    @property
    def is_reviewable(self) -> bool:
        source = self.content_source
        return source.status in {
            TextbookStatus.PENDING_REVIEW,
            TextbookStatus.READY,
            TextbookStatus.APPROVED,
        }

    @property
    def target_label(self) -> str:
        if self.classroom_id:
            return str(self.classroom)
        if self.study_field_id:
            return str(self.study_field)
        return self.grade.title


class ExtractedQuestion(models.Model):
    textbook = models.ForeignKey(
        Textbook,
        on_delete=models.CASCADE,
        related_name='questions',
        verbose_name='کتاب',
    )
    order = models.PositiveIntegerField('ترتیب', default=0)
    text = models.TextField('متن سوال')
    answer = models.CharField('پاسخ', max_length=500)
    figure_image = models.ImageField(
        'شکل سوال',
        upload_to=question_figure_upload_to,
        blank=True,
        null=True,
    )
    difficulty = models.PositiveSmallIntegerField('سختی', default=1)
    topic = models.CharField('موضوع', max_length=50, default='جمع')
    ai_verified = models.BooleanField('تأیید AI دوم', default=False)
    validation_note = models.CharField('یادداشت اعتبارسنج', max_length=500, blank=True)
    status = models.CharField(
        'وضعیت',
        max_length=20,
        choices=QuestionStatus.choices,
        default=QuestionStatus.PENDING,
    )
    reviewed_at = models.DateTimeField('زمان بررسی', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'سوال استخراج‌شده'
        verbose_name_plural = 'سوالات استخراج‌شده'
        ordering = ['order', 'id']

    def __str__(self):
        return self.text[:60]
