from django.urls import path

from communications import views

app_name = 'communications'

urlpatterns = [
    path('comment/', views.send_comment, name='send_comment'),
]
