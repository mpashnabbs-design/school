from django.contrib.auth import views as auth_views
from django.urls import path

from accounts import views

app_name = 'accounts'

urlpatterns = [
    path('login/', views.RoleLoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='accounts:login'), name='logout'),
    path('admin-dashboard/', views.dashboard_admin, name='dashboard_admin'),
    path('assistant-dashboard/', views.dashboard_assistant, name='dashboard_assistant'),
    path('teacher-dashboard/', views.dashboard_teacher, name='dashboard_teacher'),
    path('student-dashboard/', views.dashboard_student, name='dashboard_student'),
    path('parent-dashboard/', views.dashboard_parent, name='dashboard_parent'),
]
