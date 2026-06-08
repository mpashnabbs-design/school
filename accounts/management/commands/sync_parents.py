from django.core.management.base import BaseCommand

from accounts.parent_auth import sync_all_parents


class Command(BaseCommand):
    help = 'Fix parent usernames/passwords from linked students'

    def handle(self, *args, **options):
        count = sync_all_parents()
        self.stdout.write(self.style.SUCCESS(f'Synced {count} parent account(s).'))
