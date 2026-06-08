from django.core.management.base import BaseCommand
from django.contrib.auth.hashers import make_password

from accounts.credentials import make_staff_credentials
from accounts.models import User, UserRole
from schools.models import School, SchoolType, ensure_school_structure


class Command(BaseCommand):
    help = 'Create demo elementary school with grades and admin user'

    def add_arguments(self, parser):
        parser.add_argument(
            '--type',
            choices=['elementary', 'high_school'],
            default='elementary',
        )

    def handle(self, *args, **options):
        school_type = (
            SchoolType.HIGH_SCHOOL if options['type'] == 'high_school'
            else SchoolType.ELEMENTARY
        )
        label = 'دبیرستان نمونه' if school_type == SchoolType.HIGH_SCHOOL else 'دبستان نمونه'
        school, _ = School.objects.get_or_create(
            name=label,
            defaults={'school_type': school_type},
        )
        school.school_type = school_type
        school.save(update_fields=['school_type'])
        ensure_school_structure(school)

        username, password = make_staff_credentials('مدیر', 'سیستم', '1234567891')
        admin_user, _ = User.objects.get_or_create(
            username=username,
            defaults={
                'first_name': 'مدیر',
                'last_name': 'سیستم',
                'national_id': '1234567891',
                'role': UserRole.ADMIN,
                'school': school,
                'is_staff': True,
                'is_superuser': True,
            },
        )
        admin_user.password = make_password(password)
        admin_user.role = UserRole.ADMIN
        admin_user.school = school
        admin_user.is_staff = True
        admin_user.is_superuser = True
        admin_user.must_change_password = False
        admin_user.save()

        self.stdout.write(self.style.SUCCESS(
            'Demo ready. Password for all demo users = national id (10 digits).',
        ))
