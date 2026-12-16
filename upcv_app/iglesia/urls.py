from django.urls import path

from . import views

app_name = 'iglesia'
urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('acceso/', views.Acceso.as_view(), name='acceso'),
    path('salir/', views.salir, name='salir'),
    path('nueva/', views.editar, name='nueva'),
    path('<int:pk>/', views.detalle, name='detalle'),
    path('<int:pk>/editar/', views.editar, name='editar'),
    path('<int:pk>/duplicar/', views.editar, {'copiar': True}, name='duplicar'),
]
