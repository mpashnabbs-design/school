from django.urls import path

from games import api_views, views

app_name = 'games'

urlpatterns = [
    path('', views.game_list, name='list'),
    path('student/', views.student_game_list, name='student_list'),
    path('create/<int:textbook_pk>/', views.game_create, name='create'),
    path('<int:pk>/', views.game_detail, name='detail'),
    path('<int:pk>/delete/', views.game_delete, name='delete'),
    path('<int:pk>/attempts/<int:attempt_pk>/', views.game_attempt_detail, name='attempt_detail'),
    path('<int:pk>/publish/', views.game_publish, name='publish'),
    path('<int:pk>/play/', views.game_play, name='play'),
    path('api/<int:pk>/play/', api_views.GamePlayAPIView.as_view(), name='api_play'),
    path('api/<int:pk>/hint/', api_views.GameHintAPIView.as_view(), name='api_hint'),
    path('api/<int:pk>/submit/', api_views.GameSubmitAPIView.as_view(), name='api_submit'),
]
