from __future__ import annotations

from django.core.files.base import ContentFile
from django.db import transaction

from accounts.models import User
from ai_engine.models import QuestionStatus, Textbook, TextbookStatus
from games.models import Game, GameQuestion


class GameBuildError(Exception):
    pass


@transaction.atomic
def create_game_from_textbook(
    textbook: Textbook,
    *,
    teacher: User,
    title: str,
    theme: str,
    publish: bool = False,
) -> Game:
    """قانون ۳: فقط سوالات تأییدشده از PDF کتاب."""
    source = textbook.content_source
    approved = list(
        source.questions.filter(status=QuestionStatus.APPROVED).order_by('order', 'id')
    )
    if not approved:
        raise GameBuildError('حداقل یک سوال تأییدشده لازم است.')

    if source.status in {TextbookStatus.PENDING_REVIEW, TextbookStatus.READY}:
        source.status = TextbookStatus.APPROVED
        source.save(update_fields=['status', 'updated_at'])
        Textbook.objects.filter(archive_source=source).update(
            status=TextbookStatus.APPROVED,
        )
    elif source.status != TextbookStatus.APPROVED:
        raise GameBuildError('کتاب هنوز آماده ساخت بازی نیست.')

    game = Game.objects.create(
        title=title.strip() or f'بازی {source.title}',
        teacher=teacher,
        school=textbook.school,
        textbook=source,
        grade=textbook.grade,
        classroom=textbook.classroom,
        study_field=textbook.study_field,
        theme=theme,
        is_published=publish,
        question_count=len(approved),
    )
    GameQuestion.objects.bulk_create([
        GameQuestion(
            game=game,
            extracted_question=q,
            order=i,
            text=q.text,
            answer=q.answer,
            difficulty=q.difficulty,
            topic=q.topic,
        )
        for i, q in enumerate(approved)
    ])
    for gq, q in zip(game.game_questions.order_by('order', 'id'), approved):
        if not q.figure_image:
            continue
        try:
            with q.figure_image.open('rb') as fh:
                gq.figure_image.save(
                    f'q{q.pk}.png',
                    ContentFile(fh.read()),
                    save=True,
                )
        except Exception:
            pass
    return game


def notify_students_game_published(game: Game) -> int:
    """اعلان WebSocket به دانش‌آموزان هدف — فاز ۵ hook."""
    from accounts.models import UserRole
    from communications.notify import push_notification
    from games.permissions import get_student_game_queryset

    count = 0
    students = User.objects.filter(
        role=UserRole.STUDENT,
        school_id=game.school_id,
        is_active=True,
    )
    for student in students:
        if not get_student_game_queryset(student).filter(pk=game.pk).exists():
            continue
        try:
            push_notification(
                student.id,
                {
                    'level': 'info',
                    'message': f'بازی جدید: {game.title}',
                },
            )
            count += 1
        except Exception:
            pass
    return count
