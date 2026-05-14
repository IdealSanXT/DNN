from django.urls import path
from . import views

app_name = 'defense'

urlpatterns = [
    path('', views.index, name='index'),
    path('process/', views.defense_process, name='process'),
]