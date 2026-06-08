from django.db.models import Q

from accounts.models import User, UserRole
from schools.models import ClassRoom, School, TeacherAssignment


def is_platform_admin(user: User) -> bool:
    return user.is_authenticated and (user.is_superuser or user.role == UserRole.ADMIN)


def user_has_role(user: User, *roles) -> bool:
    if not user.is_authenticated:
        return False
    if user.is_superuser and UserRole.ADMIN in roles:
        return True
    return user.role in roles


def get_actor_school(user: User) -> School | None:
    if user.school_id:
        return user.school
    if user.is_superuser:
        return School.objects.order_by('id').first()
    return None


def teacher_can_access_classroom(actor: User, classroom: ClassRoom) -> bool:
    """قانون ۱: معلم فقط کلاس‌های assigned خودش."""
    if actor.is_superuser:
        return True
    school = get_actor_school(actor)
    if actor.role in {UserRole.ADMIN, UserRole.ASSISTANT}:
        return bool(school and school.id == classroom.grade.school_id)
    if actor.role == UserRole.TEACHER:
        return TeacherAssignment.objects.filter(
            teacher=actor,
            classroom=classroom,
        ).exists()
    return False


def teacher_can_access_study_field(actor: User, study_field) -> bool:
    if actor.is_superuser:
        return True
    school = get_actor_school(actor)
    if actor.role in {UserRole.ADMIN, UserRole.ASSISTANT}:
        return bool(school and school.id == study_field.grade.school_id)
    if actor.role == UserRole.TEACHER:
        return TeacherAssignment.objects.filter(
            teacher=actor,
            study_field=study_field,
        ).exists()
    return False


def teacher_can_access_student(actor: User, student: User) -> bool:
    """قانون ۱: معلم فقط دانش‌آموزان کلاس/رشته assigned خودش."""
    if actor.is_superuser:
        return True
    school = get_actor_school(actor)
    if actor.role in {UserRole.ADMIN, UserRole.ASSISTANT}:
        return bool(school and school.id == student.school_id)
    if actor.role != UserRole.TEACHER or student.role != UserRole.STUDENT:
        return False
    if student.classroom_id:
        return teacher_can_access_classroom(actor, student.classroom)
    if student.study_field_id:
        return teacher_can_access_study_field(actor, student.study_field)
    if student.grade_id:
        return TeacherAssignment.objects.filter(
            teacher=actor,
            grade=student.grade,
        ).exists()
    return False


def get_teacher_students(actor: User):
    """QuerySet دانش‌آموزان تحت نظر معلم."""
    if not actor.is_authenticated or actor.role != UserRole.TEACHER:
        return User.objects.none()

    school = get_actor_school(actor)
    if not school:
        return User.objects.none()

    assignments = TeacherAssignment.objects.filter(teacher=actor)
    classroom_ids = assignments.filter(classroom__isnull=False).values_list('classroom_id', flat=True)
    field_ids = assignments.filter(study_field__isnull=False).values_list('study_field_id', flat=True)
    grade_ids = assignments.filter(grade__isnull=False).values_list('grade_id', flat=True)

    return User.objects.filter(
        role=UserRole.STUDENT,
        school=school,
    ).filter(
        Q(classroom_id__in=classroom_ids)
        | Q(study_field_id__in=field_ids)
        | Q(grade_id__in=grade_ids)
    ).distinct()
