from django.urls import path
from . import views

app_name = 'operaciones'

urlpatterns = [
    path('dashboard/', views.dashboard, name='dashboard'),
    path('reporte/<int:pk>/', views.reporte_detalle, name='reporte_detalle'),
    path('reporte/<int:pk>/pdf/', views.reporte_pdf, name='reporte_pdf'),
]
