from django.urls import include, path
from django.views.generic import RedirectView

from . import views

app_name = 'iglesia'
internas = [
    path('', RedirectView.as_view(pattern_name='iglesia:inicio', query_string=True)),
    path('crear/', views.crear_iglesia, name='crear'),
    path('comunidad/<int:iglesia_id>/', views.inicio, name='comunidad'),
    path('comunidad/<int:iglesia_id>/direccion/', views.direccion, name='direccion'),
    path('comunidad/<int:iglesia_id>/nueva/', views.editar, name='nueva_en'),
    path('acceso/', RedirectView.as_view(pattern_name='iglesia:inicio')),
    path('salir/', views.salir, name='salir'),
    path('nueva/', views.editar, name='nueva'),
    path('<int:pk>/orden.docx', views.word, name='word'),
    path('<int:pk>/', views.detalle, name='detalle'),
    path('<int:pk>/editar/', views.editar, name='editar'),
    path('<int:pk>/duplicar/', views.editar, {'copiar': True}, name='duplicar'),
]

urlpatterns = [
    path('', views.inicio, name='inicio'),
    path('iglesia/', include(internas)),
]
