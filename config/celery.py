import os

from celery import Celery

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

# Redis قدیمی Windows — RESP2 برای broker Celery/kombu
REDIS_PROTOCOL = int(os.getenv('REDIS_PROTOCOL', '2'))


def _patch_kombu_redis_protocol():
    from kombu.transport import redis as kombu_redis

    if getattr(kombu_redis.Channel._connparams, '_schoolai_patched', False):
        return

    original = kombu_redis.Channel._connparams

    def _connparams_with_protocol(self, asynchronous=False):
        params = original(self, asynchronous)
        params['protocol'] = REDIS_PROTOCOL
        return params

    _connparams_with_protocol._schoolai_patched = True
    kombu_redis.Channel._connparams = _connparams_with_protocol


_patch_kombu_redis_protocol()

app = Celery('school_ai')
app.config_from_object('django.conf:settings', namespace='CELERY')

# Windows — billiard prefork/spawn: OSError WinError 6
if os.name == 'nt':
    app.conf.worker_pool = os.getenv('CELERY_WORKER_POOL', 'solo')
    app.conf.worker_concurrency = int(os.getenv('CELERY_WORKER_CONCURRENCY', '1'))

app.autodiscover_tasks()
