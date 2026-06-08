from accounts.access import get_teacher_students
from accounts.models import User, UserRole
from schools.models import TeacherAssignment


def get_teacher_portal_context(user: User) -> dict:
    if user.role != UserRole.TEACHER:
        return {
            'teacher_assignments': [],
            'teacher_students': User.objects.none(),
            'teacher_has_assignments': True,
        }

    assignments = TeacherAssignment.objects.filter(
        teacher=user,
    ).select_related('classroom', 'classroom__grade', 'study_field', 'study_field__grade', 'grade')

    students = get_teacher_students(user)
    return {
        'teacher_assignments': assignments,
        'teacher_students': students,
        'teacher_student_count': students.count(),
        'teacher_has_assignments': assignments.exists(),
    }
