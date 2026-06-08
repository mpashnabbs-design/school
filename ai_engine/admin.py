from django.contrib import admin
from unfold.admin import ModelAdmin, TabularInline

from ai_engine.models import ExtractedQuestion, Textbook


class ExtractedQuestionInline(TabularInline):
    model = ExtractedQuestion
    extra = 0
    fields = ('order', 'text', 'answer', 'difficulty', 'topic', 'status')
    readonly_fields = ('reviewed_at',)


@admin.register(Textbook)
class TextbookAdmin(ModelAdmin):
    list_display = (
        'title',
        'teacher',
        'grade',
        'is_archive',
        'status',
        'question_count',
        'created_at',
    )
    list_filter = ('status', 'school', 'grade', 'is_archive')
    search_fields = ('title', 'teacher__username', 'teacher__first_name')
    inlines = [ExtractedQuestionInline]
    readonly_fields = (
        'extracted_text',
        'extracted_questions',
        'question_count',
        'celery_task_id',
        'error_message',
        'created_at',
        'updated_at',
    )


@admin.register(ExtractedQuestion)
class ExtractedQuestionAdmin(ModelAdmin):
    list_display = ('text_short', 'textbook', 'answer', 'status', 'difficulty')
    list_filter = ('status', 'topic')
    search_fields = ('text', 'answer')

    @admin.display(description='سوال')
    def text_short(self, obj):
        return obj.text[:50]
