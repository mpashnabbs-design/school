from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver

from schools.constants import (
    DEFAULT_CLASS_SECTIONS,
    GRADE_TITLES,
    HIGH_SCHOOL_FIELDS,
    HIGH_SCHOOL_LEVELS,
    ELEMENTARY_LEVELS,
    grade_title,
    is_elementary_level,
)


class SchoolType(models.TextChoices):
    ELEMENTARY = 'elementary', 'دبستان'
    HIGH_SCHOOL = 'high_school', 'دبیرستان'


class School(models.Model):
    name = models.CharField('نام مدرسه', max_length=200)
    school_type = models.CharField(
        'نوع مدرسه',
        max_length=20,
        choices=SchoolType.choices,
        default=SchoolType.ELEMENTARY,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'مدرسه'
        verbose_name_plural = 'مدارس'

    def __str__(self):
        return f'{self.name} ({self.get_school_type_display()})'


class Grade(models.Model):
    school = models.ForeignKey(School, on_delete=models.CASCADE, related_name='grades')
    level = models.PositiveSmallIntegerField('پایه')
    title = models.CharField('عنوان پایه', max_length=20, blank=True)

    class Meta:
        verbose_name = 'پایه'
        verbose_name_plural = 'پایه‌ها'
        unique_together = [('school', 'level')]
        ordering = ['level']

    def save(self, *args, **kwargs):
        if not self.title:
            self.title = grade_title(self.level)
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    @property
    def number(self):
        return self.level


class ClassRoom(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE, related_name='classrooms')
    section = models.CharField('کلاس', max_length=20)

    class Meta:
        verbose_name = 'کلاس'
        verbose_name_plural = 'کلاس‌ها'
        unique_together = [('grade', 'section')]
        ordering = ['grade__level', 'section']

    def __str__(self):
        return f'{self.grade.title} {self.section}'

    @property
    def name(self):
        return self.section

    @property
    def school(self):
        return self.grade.school


class StudyField(models.Model):
    grade = models.ForeignKey(Grade, on_delete=models.CASCADE, related_name='study_fields')
    name = models.CharField('رشته', max_length=50)

    class Meta:
        verbose_name = 'رشته'
        verbose_name_plural = 'رشته‌ها'
        unique_together = [('grade', 'name')]
        ordering = ['grade__level', 'name']

    def __str__(self):
        return f'{self.grade.title} — {self.name}'

    @property
    def school(self):
        return self.grade.school


@receiver(post_save, sender=Grade)
def create_grade_defaults(sender, instance, created, **kwargs):
    if not created:
        return
    if is_elementary_level(instance.level):
        for section in DEFAULT_CLASS_SECTIONS:
            ClassRoom.objects.get_or_create(grade=instance, section=section)
    elif instance.level in HIGH_SCHOOL_LEVELS:
        for field_name in HIGH_SCHOOL_FIELDS:
            StudyField.objects.get_or_create(grade=instance, name=field_name)


class TeacherAssignment(models.Model):
    teacher = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='teaching_assignments',
    )
    classroom = models.ForeignKey(
        ClassRoom,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='teacher_assignments',
    )
    grade = models.ForeignKey(
        Grade,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='teacher_assignments',
    )
    study_field = models.ForeignKey(
        StudyField,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='teacher_assignments',
    )

    class Meta:
        verbose_name = 'انتساب معلم'
        verbose_name_plural = 'انتساب معلمان'

    def __str__(self):
        if self.classroom_id:
            return f'{self.teacher} → {self.classroom}'
        return f'{self.teacher} → {self.study_field}'


def ensure_school_structure(school: School):
    if school.school_type == SchoolType.ELEMENTARY:
        levels = ELEMENTARY_LEVELS
    else:
        levels = HIGH_SCHOOL_LEVELS

    for level in levels:
        Grade.objects.get_or_create(
            school=school,
            level=level,
            defaults={'title': GRADE_TITLES[level]},
        )
