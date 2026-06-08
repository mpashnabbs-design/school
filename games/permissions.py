from django.db.models import Q

from accounts.access import get_actor_school, is_platform_admin
from accounts.models import User, UserRole

from games.models import Game


def user_can_manage_games(user: User) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.role in {UserRole.ADMIN, UserRole.ASSISTANT, UserRole.TEACHER}


def get_teacher_game_queryset(user: User):
    if not user_can_manage_games(user):
        return Game.objects.none()
    if user.is_superuser:
        return Game.objects.select_related(
            'teacher', 'school', 'grade', 'classroom', 'study_field', 'textbook',
        )
    school = get_actor_school(user)
    if not school:
        return Game.objects.none()
    qs = Game.objects.filter(school=school).select_related(
        'teacher', 'school', 'grade', 'classroom', 'study_field', 'textbook',
    )
    if is_platform_admin(user) or user.role == UserRole.ASSISTANT:
        return qs
    if user.role == UserRole.TEACHER:
        return qs.filter(teacher=user)
    return Game.objects.none()


def user_can_access_game(user: User, game: Game) -> bool:
    if user.role == UserRole.STUDENT:
        return get_student_game_queryset(user).filter(pk=game.pk).exists()
    return get_teacher_game_queryset(user).filter(pk=game.pk).exists()


def get_student_game_queryset(user: User):
    """قانون ۱: دانش‌آموز فقط بازی‌های منتشرشده متناسب با کلاس/پایه خود."""
    if not user.is_authenticated or user.role != UserRole.STUDENT:
        return Game.objects.none()
    if not user.school_id:
        return Game.objects.none()

    qs = Game.objects.filter(
        is_published=True,
        school_id=user.school_id,
    ).select_related('teacher', 'grade', 'classroom', 'study_field')

    if user.classroom_id:
        return qs.filter(
            Q(classroom=user.classroom)
            | Q(classroom__isnull=True, study_field__isnull=True, grade=user.grade)
        )
    if user.study_field_id:
        return qs.filter(
            Q(study_field=user.study_field)
            | Q(study_field__isnull=True, classroom__isnull=True, grade=user.grade)
        )
    if user.grade_id:
        return qs.filter(
            classroom__isnull=True,
            study_field__isnull=True,
            grade=user.grade,
        )
    return Game.objects.none()
