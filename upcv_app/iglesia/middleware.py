from django.conf import settings
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.urls import reverse
from django.utils.cache import add_never_cache_headers


def es_iglesia(user):
    return user.is_authenticated and user.groups.filter(name__iexact='Iglesia').exists()


class AccesoIglesia:
    """Iglesia tiene prioridad incluso para cuentas con varios grupos."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        ruta = request.path_info
        inicio = reverse('iglesia:inicio')
        en_iglesia = ruta.startswith(inicio)
        miembro = es_iglesia(request.user)
        if en_iglesia:
            acceso = reverse('iglesia:acceso')
            if not request.user.is_authenticated:
                if ruta != acceso:
                    return redirect(acceso)
            elif not miembro:
                return HttpResponseForbidden('Acceso exclusivo para el grupo Iglesia.')
            elif ruta == acceso:
                return redirect(inicio)
        elif miembro and not ruta.startswith((
            settings.STATIC_URL + 'assets/css/', settings.STATIC_URL + 'assets/fonts/',
            settings.STATIC_URL + 'assets/images/login/', settings.STATIC_URL + 'iglesia/',
        )):
            if request.method in ('GET', 'HEAD'):
                return redirect(inicio)
            return HttpResponseForbidden('Acceso restringido.')

        response = self.get_response(request)
        if en_iglesia:
            add_never_cache_headers(response)
        return response
