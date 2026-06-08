from django.contrib.auth.backends import ModelBackend
from django.db.models import Q

from accounts.models import User, UserRole
from accounts.national_id import is_national_id_format
from accounts.user_auth import SYNC_ROLES, apply_role_credentials
from accounts.utils import normalize_national_id, to_ascii_digits


class SchoolAiAuthBackend(ModelBackend):
    """ورود با کد ملی — در صورت نیاز credentials خودکار اصلاح می‌شود."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None

        username = to_ascii_digits(username).strip()
        password = to_ascii_digits(password).strip()

        lookup_keys = {username, password}
        for value in (username, password):
            if value.isdigit() and len(value) <= 10:
                lookup_keys.add(normalize_national_id(value))

        users = User.objects.filter(
            Q(username__in=lookup_keys) | Q(national_id__in=lookup_keys),
        ).distinct()

        for user in users:
            if self._check_login(user, password, username):
                return user

            if user.role in SYNC_ROLES:
                apply_role_credentials(user)
                user.save(update_fields=['username', 'national_id', 'password', 'must_change_password'])
                user.refresh_from_db()
                if self._check_login(user, password, username):
                    return user

        return None

    def _check_login(self, user: User, password: str, username: str) -> bool:
        if user.check_password(password):
            return True
        if user.national_id:
            normalized = normalize_national_id(user.national_id)
            if user.check_password(normalized):
                return True
        if user.role == UserRole.PARENT and user.check_password(user.username):
            return password == user.username or password == username
        return False

    def get_user(self, user_id):
        try:
            return User.objects.get(pk=user_id)
        except User.DoesNotExist:
            return None
