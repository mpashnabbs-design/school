from django.urls import path

from imports import views

app_name = 'imports'

urlpatterns = [
    path('users/', views.import_users, name='import_users'),
]
