PERSIAN_DIGITS = '۰۱۲۳۴۵۶۷۸۹'
ARABIC_DIGITS = '٠١٢٣٤٥٦٧٨٩'
ASCII_DIGITS = '0123456789'


def to_ascii_digits(value: str) -> str:
    if not value:
        return value
    result = value.strip()
    for index, digit in enumerate(PERSIAN_DIGITS):
        result = result.replace(digit, ASCII_DIGITS[index])
    for index, digit in enumerate(ARABIC_DIGITS):
        result = result.replace(digit, ASCII_DIGITS[index])
    return result


def normalize_national_id(value: str) -> str:
    """کد ملی ۱۰ رقمی — صفر ابتدایی از Excel حفظ می‌شود."""
    value = to_ascii_digits(value).strip()
    if value.isdigit() and len(value) <= 10:
        return value.zfill(10)
    return value
