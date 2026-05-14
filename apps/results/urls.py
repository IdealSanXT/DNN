from django.urls import path
from . import views

app_name = 'results'

urlpatterns = [
    path('', views.index, name='index'),
    path('export/', views.export_csv, name='export'),
    path('detail/<int:record_id>/', views.get_record_detail, name='detail'),
    path('delete/<int:record_id>/', views.delete_record, name='delete'),
]