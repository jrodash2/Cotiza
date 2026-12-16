from datetime import date, timedelta
from uuid import uuid4

from django.contrib.auth import logout
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.auth.views import LoginView
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import OrdenForm
from .middleware import es_iglesia
from .models import Iglesia, OrdenCulto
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


def comunidades(request):
    if request.user.is_authenticated:
        return request.user.iglesias.all()
    token = request.session.get('iglesia_visitante')
    return Iglesia.objects.filter(visitante=token) if token else Iglesia.objects.none()


def orden_visible(request, pk):
    return get_object_or_404(
        OrdenCulto.objects.select_related('comunidad'), comunidad__in=comunidades(request), pk=pk
    )


def obtener_iglesia(request, nombre):
    existente = comunidades(request).filter(nombre__iexact=nombre).first()
    if existente:
        return existente
    if request.user.is_authenticated:
        comunidad = Iglesia.objects.create(nombre=nombre)
        comunidad.miembros.add(request.user)
        return comunidad
    token = request.session.setdefault('iglesia_visitante', str(uuid4()))
    return Iglesia.objects.create(nombre=nombre, visitante=token)


@require_POST
@transaction.atomic
def crear_iglesia(request):
    nombre = request.POST.get('nombre', '').strip()
    if not 1 <= len(nombre) <= 250:
        return render(request, 'iglesia/error.html', status=400)
    return redirect('iglesia:comunidad', iglesia_id=obtener_iglesia(request, nombre).pk)


def inicio(request, iglesia_id=None):
    iglesias = comunidades(request).annotate(total=Count('ordenes'))
    actual = get_object_or_404(iglesias, pk=iglesia_id) if iglesia_id else None
    q = request.GET.get('q', '').strip()
    ordenes = actual.ordenes.all() if actual else OrdenCulto.objects.none()
    if q:
        ordenes = ordenes.filter(Q(titulo__icontains=q) | Q(celebrante__icontains=q)
                                 | Q(operador__icontains=q))
    pagina = Paginator(ordenes, 10).get_page(request.GET.get('pagina'))
    hoy = timezone.localdate()
    return render(request, 'iglesia/inicio.html', {
        'iglesias': iglesias, 'actual': actual, 'pagina': pagina, 'q': q,
        'numeros': pagina.paginator.get_elided_page_range(pagina.number, on_each_side=1, on_ends=1),
        'domingo': hoy + timedelta(days=6 - hoy.weekday()),
    })


def editar(request, pk=None, copiar=False, iglesia_id=None):
    orden = orden_visible(request, pk) if pk else None
    actual = orden.comunidad if orden else None
    if iglesia_id:
        actual = get_object_or_404(comunidades(request), pk=iglesia_id)
    if copiar:
        orden.pk = None
        orden.fecha = timezone.localdate()
    elif not orden:
        ejemplo = request.GET.get('modelo') == 'ejemplo'
        orden = OrdenCulto(secciones=programa(ejemplo))
        if ejemplo:
            orden.fecha = date(2026, 12, 6)
            if request.user.is_authenticated:
                orden.celebrante = 'Hna. Norma Marroquín'
                orden.operador = 'Hno. Julio Rodas'
            else:
                # Los nombres de la orden original son privados.
                orden.iglesia = 'Iglesia Central'
                orden.celebrante = 'María López'
                orden.operador = 'Juan Pérez'
                for bloque in orden.secciones:
                    for acto in bloque['actos']:
                        detalle = acto['detalle'].split(' · Hn')[0]
                        acto['detalle'] = 'Equipo de liturgia' if detalle.startswith(('Hna.', 'Hno.')) else detalle
        elif request.GET.get('modelo') == 'blanco':
            orden.comite = orden.iglesia = orden.cargo = ''
            orden.secciones = [seccion('', ('', ''))]
        else:
            orden.iglesia = ''
        if actual:
            orden.iglesia = actual.nombre

    form = OrdenForm(request.POST if request.method == 'POST' else None, instance=orden)
    if not actual:
        form.fields['iglesia'].widget.attrs.update({
            'list': 'mis-iglesias', 'placeholder': 'Escribe o elige una iglesia',
        })
    bloques = orden.secciones
    if form.is_bound:
        if form.is_valid():
            with transaction.atomic():
                orden.comunidad = actual or obtener_iglesia(request, orden.iglesia or 'Mi iglesia')
                return redirect('iglesia:detalle', pk=form.save().pk)
        bloques = form.cleaned_data.get('secciones', bloques)
    return render(request, 'iglesia/editor.html', {
        'form': form, 'bloques': bloques, 'copiar': copiar, 'actual': actual,
        'nombres': comunidades(request).values_list('nombre', flat=True) if not actual else [],
    })


def detalle(request, pk):
    orden = orden_visible(request, pk)
    return render(request, 'iglesia/detalle.html', {'orden': orden, 'actual': orden.comunidad})
