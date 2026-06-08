import re
import unicodedata

from accounts.utils import normalize_national_id, to_ascii_digits


def normalize_token(value: str) -> str:
    value = value.strip().lower()
    value = unicodedata.normalize('NFKC', value)
    value = re.sub(r'\s+', '_', value)
    value = re.sub(r'[^a-z0-9_\u0600-\u06ff]', '', value)
    return value


def validate_national_id(national_id: str) -> bool:
    national_id = normalize_national_id(national_id)
    if not national_id or not national_id.isdigit() or len(national_id) != 10:
        return False
    if len(set(national_id)) == 1:
        return False
    check = int(national_id[9])
    total = sum(int(national_id[i]) * (10 - i) for i in range(9)) % 11
    if total < 2:
        return check == total
    return check == 11 - total


def make_staff_credentials(first_name: str, last_name: str, national_id: str) -> tuple[str, str]:
    """فقط برای مدیر (import)."""
    national_id = normalize_national_id(national_id)
    username = normalize_token(f'{first_name}_{last_name}_{national_id}')
    return username, national_id


def make_teacher_credentials(national_id: str) -> tuple[str, str]:
    national_id = normalize_national_id(national_id)
    return national_id, national_id


def make_student_credentials(first_name: str, last_name: str, national_id: str) -> tuple[str, str]:
    national_id = normalize_national_id(national_id)
    return national_id, national_id


def make_parent_credentials(child_national_id: str, grade_level: int) -> tuple[str, str]:
    child_national_id = normalize_national_id(child_national_id)
    username = f'{child_national_id}{grade_level}'
    return username, username
