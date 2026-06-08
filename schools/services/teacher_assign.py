from accounts.models import User, UserRole
from schools.models import ClassRoom, Grade, StudyField, TeacherAssignment


def ensure_teacher_assignment(
    teacher: User,
    *,
    classroom: ClassRoom | None = None,
    study_field: StudyField | None = None,
    grade: Grade | None = None,
) -> TeacherAssignment | None:
    """اتصال معلم به کلاس/رشته/پایه — پل بین معلم و دانش‌آموز."""
    if teacher.role != UserRole.TEACHER:
        return None

    if classroom:
        assignment, _ = TeacherAssignment.objects.get_or_create(
            teacher=teacher,
            classroom=classroom,
            defaults={'grade': classroom.grade},
        )
        return assignment

    if study_field:
        assignment, _ = TeacherAssignment.objects.get_or_create(
            teacher=teacher,
            study_field=study_field,
            defaults={'grade': study_field.grade},
        )
        return assignment

    if grade:
        assignment, _ = TeacherAssignment.objects.get_or_create(
            teacher=teacher,
            grade=grade,
        )
        return assignment

    return None
