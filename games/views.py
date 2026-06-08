from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Avg, Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.decorators import role_required
from accounts.models import UserRole
from ai_engine.models import TextbookStatus
from ai_engine.permissions import user_can_access_textbook
from ai_engine.views import _get_textbook_or_404
from games.forms import GameCreateForm
from games.models import Game, GameAttempt
from games.permissions import (
    get_student_game_queryset,
    get_teacher_game_queryset,
)
from games.services.game_builder import GameBuildError, create_game_from_textbook, notify_students_game_published


@login_required
@role_required(UserRole.TEACHER, UserRole.ADMIN, UserRole.ASSISTANT)
def game_list(request):
    games = get_teacher_game_queryset(request.user)
    return render(request, 'games/game_list.html', {'games': games})


@login_required
@role_required(UserRole.TEACHER, UserRole.ADMIN, UserRole.ASSISTANT)
def game_create(request, textbook_pk):
    textbook = _get_textbook_or_404(request, textbook_pk)
    if not user_can_access_textbook(request.user, textbook):
        raise Http404
    source = textbook.content_source
    if not source.approved_question_count:
        messages.warning(request, 'حداقل یک سوال تأییدشده لازم است.')
        return redirect('ai_engine:textbook_detail', pk=textbook.pk)
    if source.status not in {
        TextbookStatus.PENDING_REVIEW,
        TextbookStatus.READY,
        TextbookStatus.APPROVED,
    }:
        messages.warning(request, 'کتاب هنوز آماده ساخت بازی نیست.')
        return redirect('ai_engine:textbook_detail', pk=textbook.pk)

    initial = {'title': f'بازی {textbook.title}'}
    if request.method == 'POST':
        form = GameCreateForm(request.POST)
        if form.is_valid():
            try:
                game = create_game_from_textbook(
                    textbook,
                    teacher=request.user,
                    title=form.cleaned_data['title'],
                    theme=form.cleaned_data['theme'],
                    publish=form.cleaned_data['publish'],
                )
            except GameBuildError as exc:
                messages.error(request, str(exc))
                return redirect('ai_engine:textbook_detail', pk=textbook.pk)
            if game.is_published:
                notified = notify_students_game_published(game)
                messages.success(
                    request,
                    f'بازی «{game.title}» ساخته و منتشر شد — {game.question_count} سوال، '
                    f'اعلان به {notified} دانش‌آموز.',
                )
            else:
                messages.success(
                    request,
                    f'بازی «{game.title}» ساخته شد — {game.question_count} سوال (پیش‌نویس).',
                )
            return redirect('games:detail', pk=game.pk)
    else:
        form = GameCreateForm(initial=initial)

    return render(request, 'games/game_create.html', {
        'form': form,
        'textbook': textbook,
        'source': source,
        'approved_count': source.approved_question_count,
    })


@login_required
@role_required(UserRole.TEACHER, UserRole.ADMIN, UserRole.ASSISTANT)
def game_detail(request, pk):
    game = get_object_or_404(
        get_teacher_game_queryset(request.user).prefetch_related('game_questions'),
        pk=pk,
    )
    attempts = game.attempts.select_related('student').order_by('-completed_at')
    stats = attempts.aggregate(
        total=Count('id'),
        avg_score=Avg('score'),
        avg_hints=Avg('hints_total'),
    )
    return render(request, 'games/game_detail.html', {
        'game': game,
        'attempts': attempts[:50],
        'stats': stats,
    })


@login_required
@role_required(UserRole.TEACHER, UserRole.ADMIN, UserRole.ASSISTANT)
def game_attempt_detail(request, pk, attempt_pk):
    game = get_object_or_404(get_teacher_game_queryset(request.user), pk=pk)
    attempt = get_object_or_404(
        GameAttempt.objects.select_related('student', 'game'),
        pk=attempt_pk,
        game=game,
    )
    return render(request, 'games/game_attempt_detail.html', {
        'game': game,
        'attempt': attempt,
        'rows': attempt.answers_json or [],
    })


@login_required
@require_POST
@role_required(UserRole.TEACHER, UserRole.ADMIN, UserRole.ASSISTANT)
def game_delete(request, pk):
    game = get_object_or_404(get_teacher_game_queryset(request.user), pk=pk)
    title = game.title
    game.delete()
    messages.success(request, f'بازی «{title}» حذف شد.')
    return redirect('games:list')


@login_required
@require_POST
@role_required(UserRole.TEACHER, UserRole.ADMIN, UserRole.ASSISTANT)
def game_publish(request, pk):
    game = get_object_or_404(get_teacher_game_queryset(request.user), pk=pk)
    if not game.is_published:
        game.is_published = True
        game.save(update_fields=['is_published', 'updated_at'])
        notified = notify_students_game_published(game)
        messages.success(request, f'بازی منتشر شد — اعلان به {notified} دانش‌آموز.')
    return redirect('games:detail', pk=pk)


@login_required
@role_required(UserRole.STUDENT)
def game_play(request, pk):
    game = get_object_or_404(get_student_game_queryset(request.user), pk=pk)
    return render(request, 'games/game_play.html', {'game': game})


@login_required
@role_required(UserRole.STUDENT)
def student_game_list(request):
    games = get_student_game_queryset(request.user)
    return render(request, 'games/student_game_list.html', {'games': games})
