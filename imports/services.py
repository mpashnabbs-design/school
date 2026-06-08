from __future__ import annotations

import io
from typing import Any

import pandas as pd
from django.contrib.auth.hashers import make_password
from django.db import transaction

from accounts.utils import normalize_national_id, to_ascii_digits
from accounts.credentials import (
    make_parent_credentials,
    make_staff_credentials,
    make_student_credentials,
    make_teacher_credentials,
    validate_national_id,
)
from accounts.access import get_actor_school
from accounts.models import ParentChild, User, UserRole
from imports.permissions import (
    ImportReport,
    ImportRowResult,
    ensure_school_grades,
    get_import_capabilities,
    resolve_elementary_classroom,
    resolve_study_field,
    teacher_can_access_student,
)
from schools.constants import is_elementary_level, is_high_school_level, parse_class_section, parse_grade
from schools.models import SchoolType, TeacherAssignment
from schools.services.teacher_assign import ensure_teacher_assignment

STUDENT_COLUMNS_BASE = {'نام', 'نام خانوادگی', 'کد ملی', 'پایه'}
STAFF_COLUMNS = {'نام', 'نام خانوادگی', 'کد ملی', 'نقش'}
PARENT_COLUMNS = {'کد ملی فرزند', 'نام والد (اختیاری)'}


def _read_excel(file_obj) -> dict[str, pd.DataFrame]:
    content = file_obj.read()
    file_obj.seek(0)
    xls = pd.ExcelFile(io.BytesIO(content))
    return {name.strip(): xls.parse(name) for name in xls.sheet_names}


def _clean_str(value: Any) -> str:
    if pd.isna(value):
        return ''
    if isinstance(value, float) and value.is_integer():
        return to_ascii_digits(str(int(value)))
    return to_ascii_digits(str(value).strip())


def _clean_national_id(value: Any) -> str:
    return normalize_national_id(_clean_str(value))


def _upsert_user(
    *,
    username: str,
    password: str,
    role: str,
    first_name: str,
    last_name: str,
    national_id: str = '',
    school=None,
    classroom=None,
    grade=None,
    study_field=None,
) -> User:
    user, _ = User.objects.get_or_create(
        username=username,
        defaults={
            'first_name': first_name,
            'last_name': last_name,
            'national_id': national_id,
            'role': role,
            'school': school,
            'classroom': classroom,
            'grade': grade,
            'study_field': study_field,
            'must_change_password': False,
        },
    )
    user.password = make_password(password)
    user.first_name = first_name
    user.last_name = last_name
    user.national_id = national_id
    user.role = role
    user.school = school
    user.classroom = classroom
    user.grade = grade
    user.study_field = study_field
    user.must_change_password = False
    user.save()
    return user


def _link_parent_to_student(student: User, parent_name: str = '') -> User:
    from accounts.parent_auth import sync_parent_credentials

    grade = student.enrollment_grade
    if not grade or not student.national_id:
        raise ValueError('Student needs national_id and grade/classroom.')

    username, password = make_parent_credentials(student.national_id, grade.level)
    link = ParentChild.objects.filter(student=student).select_related('parent').first()

    if link:
        parent = link.parent
        if parent_name:
            parent.first_name = parent_name
        parent.save(update_fields=['first_name'])
        return sync_parent_credentials(parent) or parent

    parent, _ = User.objects.get_or_create(
        username=username,
        defaults={
            'first_name': parent_name or 'والد',
            'last_name': student.last_name,
            'role': UserRole.PARENT,
            'school': None,
            'must_change_password': False,
        },
    )
    parent.password = make_password(password)
    parent.role = UserRole.PARENT
    parent.school = None
    parent.first_name = parent_name or parent.first_name or 'والد'
    parent.last_name = student.last_name
    parent.must_change_password = False
    parent.save()
    ParentChild.objects.get_or_create(parent=parent, student=student)
    return parent


class ExcelImportService:
    def __init__(self, actor: User):
        self.actor = actor
        self.school = get_actor_school(actor)
        self.caps = get_import_capabilities(actor)
        if not self.caps.get('allowed'):
            raise PermissionError('شما مجوز import ندارید.')
        if not self.school:
            raise ValueError('مدرسه‌ای وجود ندارد. از Admin یک مدرسه بسازید.')

    @transaction.atomic
    def import_file(self, file_obj) -> ImportReport:
        ensure_school_grades(self.school)
        sheets = _read_excel(file_obj)
        report = ImportReport()

        if 'دانش‌آموزان' in sheets and self.caps['can_import_students']:
            report = self._merge_reports(report, self._import_students(sheets['دانش‌آموزان']))

        if 'پرسنل' in sheets and self.caps['can_import_staff']:
            report = self._merge_reports(report, self._import_staff(sheets['پرسنل']))

        if 'والدین' in sheets and self.caps['can_import_parents']:
            report = self._merge_reports(report, self._import_parents(sheets['والدین']))

        if report.total == 0 and len(sheets) == 1:
            report = self._merge_reports(report, self._import_students(next(iter(sheets.values()))))

        return report

    def _merge_reports(self, base: ImportReport, extra: ImportReport) -> ImportReport:
        base.total += extra.total
        base.success_count += extra.success_count
        base.error_count += extra.error_count
        base.results.extend(extra.results)
        return base

    def _import_students(self, df: pd.DataFrame) -> ImportReport:
        report = ImportReport()
        columns = {str(c).strip() for c in df.columns}
        if not STUDENT_COLUMNS_BASE.issubset(columns):
            report.add(ImportRowResult(0, False, 'ستون‌های شیت دانش‌آموزان ناقص است.'))
            return report

        is_high_school = self.school.school_type == SchoolType.HIGH_SCHOOL
        if is_high_school and 'رشته' not in columns:
            report.add(ImportRowResult(0, False, 'برای دبیرستان ستون «رشته» الزامی است.'))
            return report
        if not is_high_school and 'کلاس' not in columns:
            report.add(ImportRowResult(0, False, 'برای دبستان ستون «کلاس» الزامی است.'))
            return report

        for idx, row in df.iterrows():
            row_number = int(idx) + 2
            first_name = _clean_str(row['نام'])
            last_name = _clean_str(row['نام خانوادگی'])
            national_id = _clean_national_id(row['کد ملی'])
            grade_level = parse_grade(row['پایه'])

            if not all([first_name, last_name, national_id]) or grade_level is None:
                report.add(ImportRowResult(row_number, False, 'فیلدهای الزامی خالی یا پایه نامعتبر است.'))
                continue

            if not validate_national_id(national_id):
                report.add(ImportRowResult(row_number, False, 'کد ملی نامعتبر است.'))
                continue

            classroom = None
            grade = None
            study_field = None

            if is_elementary_level(grade_level):
                if self.school.school_type != SchoolType.ELEMENTARY:
                    report.add(ImportRowResult(row_number, False, 'این مدرسه دبستان نیست.'))
                    continue
                section = parse_class_section(_clean_str(row['کلاس']), grade_level)
                if not section:
                    report.add(ImportRowResult(row_number, False, 'کلاس نامعتبر است (الف/ب).'))
                    continue
                classroom = resolve_elementary_classroom(self.actor, grade_level, section)
                if not classroom:
                    report.add(ImportRowResult(
                        row_number, False,
                        'کلاس یافت نشد یا خارج از محدوده دسترسی شماست.',
                    ))
                    continue
            elif is_high_school_level(grade_level):
                if self.school.school_type != SchoolType.HIGH_SCHOOL:
                    report.add(ImportRowResult(row_number, False, 'این مدرسه دبیرستان نیست.'))
                    continue
                field_name = _clean_str(row['رشته'])
                study_field = resolve_study_field(self.actor, grade_level, field_name)
                if not study_field:
                    report.add(ImportRowResult(row_number, False, 'رشته یافت نشد (ریاضی فیزیک / علوم تجربی).'))
                    continue
                grade = study_field.grade
            else:
                report.add(ImportRowResult(row_number, False, 'پایه نامعتبر است.'))
                continue

            username, password = make_student_credentials(first_name, last_name, national_id)
            user = _upsert_user(
                username=username,
                password=password,
                role=UserRole.STUDENT,
                first_name=first_name,
                last_name=last_name,
                national_id=national_id,
                school=self.school,
                classroom=classroom,
                grade=grade,
                study_field=study_field,
            )
            if self.actor.role == UserRole.TEACHER:
                ensure_teacher_assignment(
                    self.actor,
                    classroom=classroom,
                    study_field=study_field,
                    grade=grade,
                )
            parent = _link_parent_to_student(user)
            report.add(ImportRowResult(
                row_number, True,
                f'دانش‌آموز ثبت شد. ورود: {username} | رمز: {password}',
                username,
            ))

        return report

    def _import_staff(self, df: pd.DataFrame) -> ImportReport:
        report = ImportReport()
        columns = {str(c).strip() for c in df.columns}
        if not STAFF_COLUMNS.issubset(columns):
            report.add(ImportRowResult(0, False, 'ستون‌های شیت پرسنل ناقص است.'))
            return report

        role_map = {
            'مدیر': UserRole.ADMIN,
            'admin': UserRole.ADMIN,
            'معاون': UserRole.ASSISTANT,
            'assistant': UserRole.ASSISTANT,
            'معلم': UserRole.TEACHER,
            'teacher': UserRole.TEACHER,
        }

        for idx, row in df.iterrows():
            row_number = int(idx) + 2
            first_name = _clean_str(row['نام'])
            last_name = _clean_str(row['نام خانوادگی'])
            national_id = _clean_national_id(row['کد ملی'])
            role_label = _clean_str(row['نقش']).lower()

            if not all([first_name, last_name, national_id, role_label]):
                report.add(ImportRowResult(row_number, False, 'فیلدهای الزامی خالی است.'))
                continue

            role = role_map.get(role_label)
            if not role:
                report.add(ImportRowResult(row_number, False, 'نقش نامعتبر است.'))
                continue

            if self.actor.role == UserRole.TEACHER and not self.actor.is_superuser:
                report.add(ImportRowResult(row_number, False, 'معلم مجاز به import پرسنل نیست.'))
                continue

            if not validate_national_id(national_id):
                report.add(ImportRowResult(row_number, False, 'کد ملی نامعتبر است.'))
                continue

            if role in {UserRole.TEACHER, UserRole.ASSISTANT}:
                username, password = make_teacher_credentials(national_id)
            else:
                username, password = make_staff_credentials(first_name, last_name, national_id)
            staff_user = _upsert_user(
                username=username,
                password=password,
                role=role,
                first_name=first_name,
                last_name=last_name,
                national_id=national_id,
                school=self.school,
            )
            if role == UserRole.TEACHER and 'پایه' in columns:
                grade_level = parse_grade(row.get('پایه'))
                if grade_level and is_elementary_level(grade_level) and 'کلاس' in columns:
                    section = parse_class_section(_clean_str(row.get('کلاس', '')), grade_level)
                    if section:
                        classroom = resolve_elementary_classroom(self.actor, grade_level, section)
                        if classroom:
                            ensure_teacher_assignment(staff_user, classroom=classroom)
                elif grade_level and is_high_school_level(grade_level) and 'رشته' in columns:
                    field_name = _clean_str(row.get('رشته', ''))
                    study_field = resolve_study_field(self.actor, grade_level, field_name)
                    if study_field:
                        ensure_teacher_assignment(staff_user, study_field=study_field)
            report.add(ImportRowResult(
                row_number, True,
                f'پرسنل ثبت شد. ورود: {username} | رمز: {password}',
                username,
            ))

        return report

    def _import_parents(self, df: pd.DataFrame) -> ImportReport:
        report = ImportReport()
        columns = {str(c).strip() for c in df.columns}
        if not PARENT_COLUMNS.issubset(columns):
            report.add(ImportRowResult(0, False, 'ستون‌های شیت والدین ناقص است.'))
            return report

        for idx, row in df.iterrows():
            row_number = int(idx) + 2
            child_national_id = _clean_national_id(row['کد ملی فرزند'])
            parent_name = _clean_str(row.get('نام والد (اختیاری)', ''))

            if not child_national_id:
                report.add(ImportRowResult(row_number, False, 'کد ملی فرزند خالی است.'))
                continue

            student = User.objects.filter(
                role=UserRole.STUDENT,
                national_id=child_national_id,
                school=self.school,
            ).first()

            if not student:
                report.add(ImportRowResult(row_number, False, 'دانش‌آموز با این کد ملی یافت نشد.'))
                continue

            if not teacher_can_access_student(self.actor, student):
                report.add(ImportRowResult(row_number, False, 'دسترسی به این دانش‌آموز ندارید.'))
                continue

            parent = _link_parent_to_student(student, parent_name)
            report.add(ImportRowResult(
                row_number, True,
                f'والد متصل شد. ورود: {parent.username}',
                parent.username,
            ))

        return report
