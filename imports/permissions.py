from dataclasses import dataclass, field

from accounts.access import (
    get_actor_school,
    is_platform_admin,
    teacher_can_access_classroom,
    teacher_can_access_student,
    teacher_can_access_study_field,
)
from accounts.models import User, UserRole
from schools.models import ClassRoom, School, StudyField, TeacherAssignment


@dataclass
class ImportRowResult:
    row_number: int
    success: bool
    message: str
    username: str = ''


@dataclass
class ImportReport:
    total: int = 0
    success_count: int = 0
    error_count: int = 0
    results: list[ImportRowResult] = field(default_factory=list)

    def add(self, result: ImportRowResult):
        self.total += 1
        if result.success:
            self.success_count += 1
        else:
            self.error_count += 1
        self.results.append(result)


def user_can_import(actor: User) -> bool:
    return actor.is_authenticated and actor.can_import_users()


def get_import_capabilities(actor: User) -> dict:
    if not user_can_import(actor):
        return {'allowed': False}

    school = get_actor_school(actor)
    base = {
        'allowed': True,
        'can_import_staff': True,
        'can_import_students': True,
        'can_import_parents': True,
        'school': school,
    }

    if is_platform_admin(actor):
        classrooms = ClassRoom.objects.filter(grade__school=school) if school else ClassRoom.objects.none()
        return {**base, 'scope': 'school', 'classrooms': classrooms}

    if actor.role == UserRole.ASSISTANT:
        return {
            **base,
            'scope': 'school',
            'classrooms': ClassRoom.objects.filter(grade__school=school) if school else ClassRoom.objects.none(),
        }

    if actor.role == UserRole.TEACHER:
        classroom_ids = TeacherAssignment.objects.filter(
            teacher=actor,
        ).values_list('classroom_id', flat=True)
        return {
            **base,
            'scope': 'assigned_classes',
            'can_import_staff': False,
            'classrooms': ClassRoom.objects.filter(id__in=classroom_ids),
        }

    return {'allowed': False}


def resolve_elementary_classroom(actor: User, grade_level: int, section: str) -> ClassRoom | None:
    caps = get_import_capabilities(actor)
    if not caps.get('allowed'):
        return None

    school = get_actor_school(actor)
    if not school:
        return None

    classroom = ClassRoom.objects.filter(
        grade__school=school,
        grade__level=grade_level,
        section=section,
    ).first()

    if not classroom:
        return None

    if actor.role == UserRole.TEACHER and not actor.is_superuser:
        if classroom.id not in caps['classrooms'].values_list('id', flat=True):
            return None

    return classroom


def resolve_study_field(actor: User, grade_level: int, field_name: str) -> StudyField | None:
    if not get_import_capabilities(actor).get('allowed'):
        return None

    school = get_actor_school(actor)
    if not school:
        return None

    return StudyField.objects.filter(
        grade__school=school,
        grade__level=grade_level,
        name=field_name.strip(),
    ).first()


def ensure_school_grades(school: School):
    from schools.models import ensure_school_structure
    ensure_school_structure(school)
