from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.urls import reverse, resolve, Resolver404

from accounts.access import user_has_role
from accounts.teacher_context import get_teacher_portal_context
from accounts.decorators import role_required
from accounts.forms import NationalIDLoginForm
from accounts.models import UserRole

DASHBOARD_ROLE_MAP = {
    'dashboard_admin': (UserRole.ADMIN,),
    'dashboard_assistant': (UserRole.ASSISTANT,),
    'dashboard_teacher': (UserRole.TEACHER,),
    'dashboard_student': (UserRole.STUDENT,),
    'dashboard_parent': (UserRole.PARENT,),
}


class RoleLoginView(auth_views.LoginView):
    template_name = 'accounts/login.html'
    form_class = NationalIDLoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        next_url = self.get_redirect_url()
        if next_url and self._user_can_access(next_url):
            return next_url
        return reverse(self.request.user.dashboard_url_name)

    def _user_can_access(self, url: str) -> bool:
        try:
            match = resolve(url)
        except Resolver404:
            return False
        required_roles = DASHBOARD_ROLE_MAP.get(match.url_name)
        if not required_roles:
            return True
        return user_has_role(self.request.user, *required_roles)


@login_required
@role_required(UserRole.ADMIN)
def dashboard_admin(request):
    return render(request, 'accounts/dashboard_admin.html')


@login_required
@role_required(UserRole.ASSISTANT)
def dashboard_assistant(request):
    return render(request, 'accounts/dashboard_assistant.html', {
        'can_import': request.user.can_import_users(),
    })


@login_required
@role_required(UserRole.TEACHER)
def dashboard_teacher(request):
    ctx = get_teacher_portal_context(request.user)
    return render(request, 'accounts/dashboard_teacher.html', {
        'can_import': request.user.can_import_users(),
        **ctx,
    })


@login_required
@role_required(UserRole.STUDENT)
def dashboard_student(request):
    from games.permissions import get_student_game_queryset
    games = get_student_game_queryset(request.user)[:6]
    return render(request, 'accounts/dashboard_student.html', {'games': games})


@login_required
@role_required(UserRole.PARENT)
def dashboard_parent(request):
    return render(request, 'accounts/dashboard_parent.html')


def home(request):
    if request.user.is_authenticated:
        return redirect(reverse(request.user.dashboard_url_name))
    return redirect('accounts:login')
