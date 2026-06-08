from django.db import models


class ParentComment(models.Model):
    parent = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='comments_sent',
    )
    teacher = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='comments_received',
    )
    student = models.ForeignKey(
        'accounts.User',
        on_delete=models.CASCADE,
        related_name='comments_about',
    )
    classroom = models.ForeignKey(
        'schools.ClassRoom',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='parent_comments',
    )
    study_field = models.ForeignKey(
        'schools.StudyField',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='parent_comments',
    )
    body = models.TextField('متن پیام')
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'پیام والدین'
        verbose_name_plural = 'پیام‌های والدین'
        ordering = ['-created_at']

    def __str__(self):
        return f'پیام {self.parent} به {self.teacher}'
