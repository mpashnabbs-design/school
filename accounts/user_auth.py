from accounts.models import User, UserRole
from accounts.national_id import is_national_id_format
from accounts.utils import normalize_national_id

SYNC_ROLES = {UserRole.STUDENT, UserRole.TEACHER, UserRole.ASSISTANT}


def apply_role_credentials(user: User) -> bool:
    """username و password = کد ملی."""
    if user.role not in SYNC_ROLES:
        return False

    national_id = normalize_national_id(user.national_id or '')
    if not is_national_id_format(national_id):
        return False

    if User.objects.filter(username=national_id).exclude(pk=user.pk).exists():
        return False

    user.national_id = national_id
    user.username = national_id
    user.set_password(national_id)
    user.must_change_password = False
    return True


def sync_role_credentials(user: User) -> bool:
    if not apply_role_credentials(user):
        return False
    user.save(update_fields=['username', 'national_id', 'password', 'must_change_password'])
    return True


def sync_all_role_users() -> int:
    count = 0
    for user in User.objects.filter(role__in=SYNC_ROLES):
        if sync_role_credentials(user):
            count += 1
    return count
