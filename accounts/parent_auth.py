from django.contrib.auth.hashers import make_password

from accounts.credentials import make_parent_credentials
from accounts.models import ParentChild, User, UserRole


def sync_parent_credentials(parent: User) -> User | None:
    if parent.role != UserRole.PARENT:
        return None

    link = (
        ParentChild.objects
        .filter(parent=parent)
        .select_related(
            'student',
            'student__classroom__grade',
            'student__grade',
        )
        .first()
    )
    if not link:
        return None

    student = link.student
    grade = student.enrollment_grade
    if not student.national_id or not grade:
        return None

    username, password = make_parent_credentials(student.national_id, grade.level)
    parent.username = username
    parent.password = make_password(password)
    parent.role = UserRole.PARENT
    parent.school = None
    parent.must_change_password = False
    if not parent.last_name and student.last_name:
        parent.last_name = student.last_name
    parent.save()
    return parent


def sync_all_parents() -> int:
    count = 0
    for parent in User.objects.filter(role=UserRole.PARENT):
        if sync_parent_credentials(parent):
            count += 1
    return count
