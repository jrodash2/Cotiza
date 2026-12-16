from datetime import date

from django.contrib.auth import logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import OrdenForm
from .middleware import es_iglesia
from .models import OrdenCulto
from .plantilla import programa, seccion


class AccesoForm(AuthenticationForm):
    def confirm_login_allowed(self, user):
        super().confirm_login_allowed(user)
        if not es_iglesia(user):
            raise ValidationError('Esta cuenta no tiene acceso a Iglesia.')


class Acceso(LoginView):
    template_name = 'iglesia/acceso.html'
    authentication_form = AccesoForm

    def get_success_url(self):
        return reverse('iglesia:inicio')


@require_POST
def salir(request):
    logout(request)
    return redirect('iglesia:acceso')


def inicio(request):
    q = request.GET.get('q', '').strip()
    ordenes = OrdenCulto.objects.all()
    if q:
        ordenes = ordenes.filter(Q(titulo__icontains=q) | Q(iglesia__icontains=q)
                                 | Q(celebrante__icontains=q))
    return render(request, 'iglesia/inicio.html', {'ordenes': ordenes, 'q': q})


def editar(request, pk=None, copiar=False):
    orden = get_object_or_404(OrdenCulto, pk=pk) if pk else None
    if copiar:
        orden.pk = None
        orden.fecha = timezone.localdate()
    elif not orden:
        ejemplo = request.GET.get('modelo') == 'ejemplo'
        orden = OrdenCulto(secciones=programa(ejemplo))
        if ejemplo:
            orden.fecha = date(2026, 12, 6)
            orden.celebrante = 'Hna. Norma Marroquín'
            orden.operador = 'Hno. Julio Rodas'
        elif request.GET.get('modelo') == 'blanco':
            orden.comite = orden.iglesia = orden.cargo = ''
            orden.secciones = [seccion('', ('', ''))]

    form = OrdenForm(request.POST if request.method == 'POST' else None, instance=orden)
    bloques = orden.secciones
    if form.is_bound:
        if form.is_valid():
            return redirect('iglesia:detalle', pk=form.save().pk)
        bloques = form.cleaned_data.get('secciones', bloques)
    return render(request, 'iglesia/editor.html', {'form': form, 'bloques': bloques, 'copiar': copiar})


def detalle(request, pk):
    return render(request, 'iglesia/detalle.html', {'orden': get_object_or_404(OrdenCulto, pk=pk)})
