ELEMENTARY_LEVELS = range(1, 7)
HIGH_SCHOOL_LEVELS = range(7, 10)

GRADE_TITLES = {
    1: 'اول',
    2: 'دوم',
    3: 'سوم',
    4: 'چهارم',
    5: 'پنجم',
    6: 'ششم',
    7: 'هفتم',
    8: 'هشتم',
    9: 'نهم',
}

TITLE_TO_LEVEL = {title: level for level, title in GRADE_TITLES.items()}
TITLE_TO_LEVEL.update({str(level): level for level in GRADE_TITLES})

DEFAULT_CLASS_SECTIONS = ('ب', 'الف')

HIGH_SCHOOL_FIELDS = ('ریاضی فیزیک', 'علوم تجربی')


def grade_title(level: int) -> str:
    return GRADE_TITLES[level]


def parse_grade(value) -> int | None:
    if value is None or value == '':
        return None
    text = str(value).strip()
    if text in TITLE_TO_LEVEL:
        return TITLE_TO_LEVEL[text]
    try:
        level = int(float(text))
    except (TypeError, ValueError):
        return None
    if level in GRADE_TITLES:
        return level
    return None


def parse_class_section(value: str, grade_level: int | None = None) -> str | None:
    if not value:
        return None
    text = str(value).strip()
    for section in DEFAULT_CLASS_SECTIONS:
        if text == section or text.endswith(section):
            return section
    return text


def is_elementary_level(level: int) -> bool:
    return level in ELEMENTARY_LEVELS


def is_high_school_level(level: int) -> bool:
    return level in HIGH_SCHOOL_LEVELS
