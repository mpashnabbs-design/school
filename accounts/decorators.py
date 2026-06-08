from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse

from accounts.access import user_has_role


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                login_url = reverse('accounts:login')
                return redirect(f'{login_url}?next={request.path}')
            if not user_has_role(request.user, *roles):
                messages.error(request, 'به این بخش دسترسی ندارید.')
                return redirect(reverse(request.user.dashboard_url_name))
            return view_func(request, *args, **kwargs)
        return wrapper
    return decorator
