from django.urls import path

from . import views

app_name = 'tesoreria'
urlpatterns = [
    path('descargas/pdf/', views.lote, name='lote'),
    path('recibo/<int:pk>/imagen.jpg', views.jpg, name='jpg'),
    path('fondos/nuevo/', views.nuevo_fondo, name='nuevo_fondo'),
    path('saldos-iniciales/', views.apertura, name='apertura'),
    path('', views.panel, name='panel'),
    path('nuevo/', views.nuevo, name='nuevo'),
    path('informe/', views.informe, name='informe'),
    path('recibo/<int:pk>/', views.recibo, name='recibo'),
    path('anular/<int:pk>/', views.anular, name='anular'),
    path('configurar/', views.configurar, name='configurar'),
]
