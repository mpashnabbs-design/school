from imports.permissions import user_can_import


def import_access(request):
    user = request.user
    return {
        'can_import_users': user.is_authenticated and user_can_import(user),
    }