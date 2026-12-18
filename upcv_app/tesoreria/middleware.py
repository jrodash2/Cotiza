from django.conf import settings
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.utils.deprecation import MiddlewareMixin
from django.views.static import serve


class AccesoTesoreria(MiddlewareMixin):
    """Las cuentas del grupo Tesorería sólo operan dentro del módulo."""

    def process_view(self, request, view_func, view_args, view_kwargs):
        if not request.user.is_authenticated:
            return None
        if view_func is serve and request.path_info.startswith(settings.STATIC_URL):
            return None
        request.solo_tesoreria = request.user.groups.filter(name='Tesorería').exists()
        if not request.solo_tesoreria:
            return None
        ruta = request.resolver_match
        if ruta.namespace == 'tesoreria' or ruta.view_name == 'almacen:logout':
            return None
        # Iglesia conserva prioridad para cuentas que pertenecen a ambos grupos.
        if ruta.namespace == 'iglesia' and request.user.groups.filter(name__iexact='Iglesia').exists():
            return None
        if request.method in ('GET', 'HEAD'):
            return redirect('tesoreria:panel')
        return HttpResponseForbidden('Acceso restringido a Tesorería.')
