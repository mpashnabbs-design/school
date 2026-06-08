from __future__ import annotations

from django.db import transaction

from accounts.models import User
from ai_engine.models import Textbook, TextbookStatus
from schools.models import ClassRoom, Grade, StudyField


@transaction.atomic
def adopt_textbook_from_archive(
    archive: Textbook,
    *,
    teacher: User,
    classroom: ClassRoom | None = None,
    study_field: StudyField | None = None,
) -> Textbook:
    """معلم کتاب آرشیو را به کتاب‌های خود اضافه می‌کند — بدون آپلود مجدد PDF."""
    if not archive.is_archive:
        raise ValueError('فقط رکوردهای آرشیو قابل انتخاب هستند.')

    existing = Textbook.objects.filter(
        teacher=teacher,
        archive_source=archive,
        is_archive=False,
    ).first()
    if existing:
        return existing

    copy = Textbook.objects.create(
        title=archive.title,
        teacher=teacher,
        school=archive.school,
        grade=archive.grade,
        classroom=classroom,
        study_field=study_field,
        archive_source=archive,
        is_archive=False,
        status=archive.status,
        question_count=archive.question_count,
        extract_max_questions=archive.extract_max_questions,
        extract_target_difficulty=archive.extract_target_difficulty,
    )
    return copy
