from django.contrib import admin

from games.models import Game, GameAttempt, GameQuestion


class GameQuestionInline(admin.TabularInline):
    model = GameQuestion
    extra = 0
    readonly_fields = ('text', 'answer', 'topic', 'difficulty', 'order')


@admin.register(Game)
class GameAdmin(admin.ModelAdmin):
    list_display = ('title', 'teacher', 'school', 'grade', 'is_published', 'question_count', 'created_at')
    list_filter = ('is_published', 'theme', 'school')
    search_fields = ('title', 'teacher__username')
    inlines = [GameQuestionInline]


@admin.register(GameAttempt)
class GameAttemptAdmin(admin.ModelAdmin):
    list_display = ('game', 'student', 'score', 'correct_count', 'total_questions', 'completed_at')
    list_filter = ('game',)
