def is_national_id_format(value: str) -> bool:
    """بررسی ظاهری کد ملی — بدون الگوریتم چک‌رقمی (برای login/sync)."""
    from accounts.utils import normalize_national_id
    value = normalize_national_id(value)
    return bool(value) and value.isdigit() and len(value) == 10 and len(set(value)) > 1
