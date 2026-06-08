from django.contrib.auth.models import AbstractUser
from django.db import models


class UserRole(models.TextChoices):
    ADMIN = 'admin', 'مدیر'
    ASSISTANT = 'assistant', 'معاون'
    TEACHER = 'teacher', 'معلم'
    STUDENT = 'student', 'دانش‌آموز'
    PARENT = 'parent', 'والدین'


class User(AbstractUser):
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.STUDENT,
    )
    national_id = models.CharField('کد ملی', max_length=10, blank=True, db_index=True)
    school = models.ForeignKey(
        'schools.School',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='users',
    )
    classroom = models.ForeignKey(
        'schools.ClassRoom',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
    )
    grade = models.ForeignKey(
        'schools.Grade',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
    )
    study_field = models.ForeignKey(
        'schools.StudyField',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='students',
    )
    must_change_password = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        from accounts.user_auth import SYNC_ROLES, apply_role_credentials
        if self.role in SYNC_ROLES and not kwargs.get('update_fields'):
            apply_role_credentials(self)
        super().save(*args, **kwargs)

    class Meta:
        verbose_name = 'کاربر'
        verbose_name_plural = 'کاربران'

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def dashboard_url_name(self):
        if self.is_superuser:
            return 'accounts:dashboard_admin'
        return {
            UserRole.ADMIN: 'accounts:dashboard_admin',
            UserRole.ASSISTANT: 'accounts:dashboard_assistant',
            UserRole.TEACHER: 'accounts:dashboard_teacher',
            UserRole.STUDENT: 'accounts:dashboard_student',
            UserRole.PARENT: 'accounts:dashboard_parent',
        }.get(self.role, 'accounts:dashboard_student')

    def can_import_users(self):
        if self.is_superuser:
            return True
        return self.role in {
            UserRole.ADMIN,
            UserRole.ASSISTANT,
            UserRole.TEACHER,
        }

    @property
    def enrollment_grade(self):
        if self.classroom_id:
            return self.classroom.grade
        return self.grade

    @property
    def enrollment_label(self):
        if self.classroom_id:
            return str(self.classroom)
        if self.study_field_id:
            return str(self.study_field)
        return '—'

    @property
    def children(self):
        return User.objects.filter(
            parent_links__parent=self,
            role=UserRole.STUDENT,
        )


class ParentChild(models.Model):
    parent = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='children_links',
        limit_choices_to={'role': UserRole.PARENT},
    )
    student = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='parent_links',
        limit_choices_to={'role': UserRole.STUDENT},
    )

    class Meta:
        verbose_name = 'ارتباط والد و فرزند'
        verbose_name_plural = 'ارتباط والد و فرزند'
        unique_together = [('parent', 'student')]

    def __str__(self):
        return f'{self.parent} → {self.student}'
