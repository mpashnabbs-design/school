from django.db.models.signals import post_save
from django.dispatch import receiver

from accounts.models import ParentChild, User
from accounts.parent_auth import sync_parent_credentials
from accounts.user_auth import SYNC_ROLES, sync_role_credentials

_CREDENTIAL_FIELDS = frozenset({'username', 'national_id', 'password', 'must_change_password'})


@receiver(post_save, sender=ParentChild)
def sync_parent_on_link(sender, instance, **kwargs):
    sync_parent_credentials(instance.parent)


@receiver(post_save, sender=User)
def sync_user_credentials_on_save(sender, instance, update_fields=None, **kwargs):
    if update_fields is not None:
        if set(update_fields) <= _CREDENTIAL_FIELDS:
            return
        if set(update_fields) <= {'last_login'}:
            return
        if not (set(update_fields) & {'national_id', 'role'}):
            return
    if instance.role in SYNC_ROLES:
        sync_role_credentials(instance)
