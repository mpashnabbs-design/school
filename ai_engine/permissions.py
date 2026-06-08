from django.db.models import Q

from accounts.access import get_actor_school, is_platform_admin
from accounts.models import User, UserRole
from schools.models import ClassRoom, Grade, StudyField, TeacherAssignment

from ai_engine.models import ExtractedQuestion, Textbook


def user_can_manage_textbooks(user: User) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.role in {UserRole.ADMIN, UserRole.ASSISTANT, UserRole.TEACHER}


def get_teacher_grade_ids(user: User) -> set[int]:
    grade_ids: set[int] = set()
    for assignment in TeacherAssignment.objects.filter(teacher=user).select_related(
        'classroom__grade',
        'grade',
        'study_field__grade',
    ):
        if assignment.classroom_id:
            grade_ids.add(assignment.classroom.grade_id)
        elif assignment.grade_id:
            grade_ids.add(assignment.grade_id)
        elif assignment.study_field_id:
            grade_ids.add(assignment.study_field.grade_id)
    return grade_ids


def get_allowed_grades(user: User):
    school = get_actor_school(user)
    if not school:
        return Grade.objects.none()

    if is_platform_admin(user) or user.role == UserRole.ASSISTANT:
        return Grade.objects.filter(school=school).order_by('level')

    if user.role == UserRole.TEACHER:
        grade_ids = get_teacher_grade_ids(user)
        return Grade.objects.filter(id__in=grade_ids, school=school).order_by('level')

    return Grade.objects.none()


def get_allowed_classrooms(user: User, grade: Grade | None = None):
    school = get_actor_school(user)
    if not school:
        return ClassRoom.objects.none()

    qs = ClassRoom.objects.filter(grade__school=school)
    if grade:
        qs = qs.filter(grade=grade)

    if is_platform_admin(user) or user.role == UserRole.ASSISTANT:
        return qs.order_by('grade__level', 'section')

    if user.role == UserRole.TEACHER:
        classroom_ids = TeacherAssignment.objects.filter(
            teacher=user,
            classroom__isnull=False,
        ).values_list('classroom_id', flat=True)
        return qs.filter(id__in=classroom_ids).order_by('grade__level', 'section')

    return ClassRoom.objects.none()


def get_allowed_study_fields(user: User, grade: Grade | None = None):
    school = get_actor_school(user)
    if not school:
        return StudyField.objects.none()

    qs = StudyField.objects.filter(grade__school=school)
    if grade:
        qs = qs.filter(grade=grade)

    if is_platform_admin(user) or user.role == UserRole.ASSISTANT:
        return qs.order_by('grade__level', 'name')

    if user.role == UserRole.TEACHER:
        field_ids = TeacherAssignment.objects.filter(
            teacher=user,
            study_field__isnull=False,
        ).values_list('study_field_id', flat=True)
        return qs.filter(id__in=field_ids).order_by('grade__level', 'name')

    return StudyField.objects.none()


def user_can_manage_archive(user: User) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return user.role in {UserRole.ADMIN, UserRole.ASSISTANT}


def user_can_access_textbook(user: User, textbook: Textbook) -> bool:
    if not user_can_manage_textbooks(user):
        return False
    if user.is_superuser:
        return True
    school = get_actor_school(user)
    if not school or textbook.school_id != school.id:
        return False
    if is_platform_admin(user) or user.role == UserRole.ASSISTANT:
        return True
    if textbook.is_archive:
        return user.role == UserRole.TEACHER
    if user.role == UserRole.TEACHER:
        return textbook.teacher_id == user.id
    return False


def get_school_archive_queryset(user: User):
    if not user_can_manage_textbooks(user):
        return Textbook.objects.none()
    school = get_actor_school(user)
    if not school and not user.is_superuser:
        return Textbook.objects.none()
    qs = Textbook.objects.filter(is_archive=True).select_related(
        'teacher', 'school', 'grade', 'classroom', 'study_field',
    )
    if not user.is_superuser:
        qs = qs.filter(school=school)
    return qs.order_by('-created_at')


def get_textbook_queryset(user: User):
    """کتاب‌های شخصی معلم — نه رکوردهای آرشیو."""
    if not user_can_manage_textbooks(user):
        return Textbook.objects.none()
    if user.is_superuser:
        return Textbook.objects.filter(is_archive=False).select_related(
            'teacher', 'school', 'grade', 'classroom', 'study_field', 'archive_source',
        )
    school = get_actor_school(user)
    if not school:
        return Textbook.objects.none()
    qs = Textbook.objects.filter(school=school, is_archive=False).select_related(
        'teacher', 'school', 'grade', 'classroom', 'study_field', 'archive_source',
    )
    if user.role == UserRole.TEACHER:
        qs = qs.filter(teacher=user)
    return qs


def get_question_queryset(user: User):
    """سوالات کتاب‌های معلم + سوالات آرشیو منبع."""
    teacher_books = get_textbook_queryset(user)
    archive_ids = teacher_books.filter(
        archive_source_id__isnull=False,
    ).values_list('archive_source_id', flat=True)
    own_ids = teacher_books.filter(
        archive_source_id__isnull=True,
    ).values_list('pk', flat=True)
    return ExtractedQuestion.objects.filter(
        Q(textbook_id__in=own_ids) | Q(textbook_id__in=archive_ids),
    ).select_related(
        'textbook',
        'textbook__grade',
        'textbook__classroom',
        'textbook__study_field',
        'textbook__teacher',
        'textbook__archive_source',
    )


def user_can_access_question(user: User, question: ExtractedQuestion) -> bool:
    return get_question_queryset(user).filter(pk=question.pk).exists()
