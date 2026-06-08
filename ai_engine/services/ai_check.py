import os
import sys

from django.conf import settings

from ai_engine.services.llm import AIClientError, get_ai_client


def is_puter_browser_mode() -> bool:
    if getattr(settings, 'AI_PROVIDER', '').lower() != 'puter':
        return False
    flag = os.getenv('AI_PUTER_BROWSER', 'true').lower()
    if flag in {'0', 'false', 'no', 'off'}:
        return False
    return not bool(getattr(settings, 'AI_API_KEY', ''))


def is_ai_configured() -> bool:
    if is_puter_browser_mode():
        return True
    return get_ai_client().enabled


def require_ai_configured() -> None:
    if is_puter_browser_mode():
        return
    if not get_ai_client().enabled:
        raise AIClientError(
            'AI_API_KEY تنظیم نشده — برای Puter مرورگر AI_PUTER_BROWSER=true کافی است؛ '
            'برای سرور توکن puter.com/dashboard را بگذارید.'
        )


def celery_worker_available() -> bool:
    try:
        from config.celery import app

        inspector = app.control.inspect(timeout=1.0)
        return bool(inspector and inspector.ping())
    except Exception:
        return False


def should_use_celery_extraction() -> bool:
    """Windows: پیش‌فرض thread (Celery فقط با CELERY_USE_FOR_EXTRACTION=True)."""
    explicit = os.getenv('CELERY_USE_FOR_EXTRACTION', '').strip().lower()
    if explicit in {'1', 'true', 'yes', 'on'}:
        return celery_worker_available()
    if explicit in {'0', 'false', 'no', 'off'}:
        return False
    if sys.platform == 'win32':
        return False
    return celery_worker_available()


def prefer_sync_extraction() -> bool:
    return getattr(settings, 'TEXTBOOK_EXTRACT_SYNC', False)
