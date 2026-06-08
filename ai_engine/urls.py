from django.urls import path

from ai_engine import views

app_name = 'ai_engine'

urlpatterns = [
    path('', views.textbook_list, name='textbook_list'),
    path('archive/', views.textbook_archive, name='textbook_archive'),
    path('archive/<int:pk>/adopt/', views.textbook_adopt, name='textbook_adopt'),
    path('questions/', views.question_bank, name='question_bank'),
    path('questions/extract/', views.question_bank_extract, name='question_bank_extract'),
    path('questions/bulk/', views.question_bank_bulk, name='question_bank_bulk'),
    path('<int:pk>/', views.textbook_detail, name='textbook_detail'),
    path('<int:pk>/extract/', views.textbook_extract, name='textbook_extract'),
    path('<int:pk>/extract/puter/', views.textbook_extract_puter, name='textbook_extract_puter'),
    path('<int:pk>/extract/puter/save/', views.textbook_extract_puter_save, name='textbook_extract_puter_save'),
    path('<int:pk>/finalize/', views.textbook_finalize, name='textbook_finalize'),
    path('<int:pk>/questions/bulk-approve/', views.question_bulk_approve, name='question_bulk_approve'),
    path('<int:pk>/questions/<int:question_pk>/approve/', views.question_approve, name='question_approve'),
    path('<int:pk>/questions/<int:question_pk>/reject/', views.question_reject, name='question_reject'),
    path('<int:pk>/questions/<int:question_pk>/edit/', views.question_edit, name='question_edit'),
]
