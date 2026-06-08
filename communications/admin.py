from django.contrib import admin
from unfold.admin import ModelAdmin

from communications.models import ParentComment


@admin.register(ParentComment)
class ParentCommentAdmin(ModelAdmin):
    list_display = ('parent', 'teacher', 'student', 'is_read', 'created_at')
    list_filter = ('is_read', 'classroom')
