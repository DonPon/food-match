from django.urls import path
from . import views

app_name = 'match'

urlpatterns = [
    path('', views.index, name='index'),
    path('interact/', views.interact, name='interact'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('search/', views.search, name='search'),
    path('details/<str:restaurant_id>/', views.restaurant_details, name='details'),
]
