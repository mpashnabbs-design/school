from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer


def push_notification(user_id: int, payload: dict):
    """ارسال اعلان real-time به کاربر (بدون رفرش)."""
    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        f'user_{user_id}',
        {'type': 'notify', 'payload': payload},
    )
