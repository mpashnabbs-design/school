from django.core.management.base import BaseCommand

from accounts.parent_auth import sync_all_parents
from accounts.user_auth import sync_all_role_users


class Command(BaseCommand):
    help = 'Fix usernames/passwords for students, teachers, assistants, and parents'

    def handle(self, *args, **options):
        users = sync_all_role_users()
        parents = sync_all_parents()
        self.stdout.write(self.style.SUCCESS(
            f'Synced {users} student/teacher/assistant and {parents} parent account(s).',
        ))
