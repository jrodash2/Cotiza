from datetime import date, timedelta

from django.contrib.auth import logout
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import OrdenForm
from .models import Iglesia, OrdenCulto
from .plantilla import programa, seccion


@require_POST
def salir(request):
    logout(request)
    return redirect('iglesia:inicio')


def puede_editar_comunidad(request, comunidad):
    # Conserva los derechos de las iglesias creadas antes del directorio público.
    if comunidad.visitante and str(comunidad.visitante) == request.session.get('iglesia_visitante'):
        return True
    return request.user.is_authenticated and comunidad.miembros.filter(pk=request.user.pk).exists()


def puede_editar(request, orden):
    return (orden.pk in request.session.get('ordenes_propias', [])
            or puede_editar_comunidad(request, orden.comunidad))


def obtener_iglesia(nombre):
    return Iglesia.objects.filter(nombre__iexact=nombre).first() or Iglesia.objects.create(nombre=nombre)


@require_POST
@transaction.atomic
def crear_iglesia(request):
    nombre = request.POST.get('nombre', '').strip()
    if not 1 <= len(nombre) <= 250:
        return render(request, 'iglesia/error.html', status=400)
    return redirect('iglesia:comunidad', iglesia_id=obtener_iglesia(nombre).pk)


def inicio(request, iglesia_id=None):
    iglesias = Iglesia.objects.all().annotate(total=Count('ordenes'))
    actual = get_object_or_404(iglesias, pk=iglesia_id) if iglesia_id else None
    q = request.GET.get('q', '').strip()
    ordenes = actual.ordenes.all() if actual else OrdenCulto.objects.none()
    if q:
        ordenes = ordenes.filter(Q(titulo__icontains=q) | Q(celebrante__icontains=q)
                                 | Q(operador__icontains=q))
    pagina = Paginator(ordenes, 10).get_page(request.GET.get('pagina'))
    if actual:
        administra = puede_editar_comunidad(request, actual)
        propias = set(request.session.get('ordenes_propias', []))
        for orden in pagina:
            orden.editable = administra or orden.pk in propias
    hoy = timezone.localdate()
    return render(request, 'iglesia/inicio.html', {
        'iglesias': iglesias, 'actual': actual, 'pagina': pagina, 'q': q,
        'numeros': pagina.paginator.get_elided_page_range(pagina.number, on_each_side=1, on_ends=1),
        'domingo': hoy + timedelta(days=6 - hoy.weekday()),
    })


def editar(request, pk=None, copiar=False, iglesia_id=None):
    orden = get_object_or_404(OrdenCulto.objects.select_related('comunidad'), pk=pk) if pk else None
    if orden and not copiar and not puede_editar(request, orden):
        raise PermissionDenied
    actual = orden.comunidad if orden else None
    if iglesia_id:
        actual = get_object_or_404(Iglesia, pk=iglesia_id)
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
                nueva = orden.pk is None
                orden.comunidad = actual or obtener_iglesia(orden.iglesia or 'Mi iglesia')
                form.save()
                if nueva:
                    request.session['ordenes_propias'] = [
                        *request.session.get('ordenes_propias', []), orden.pk,
                    ]
                return redirect('iglesia:detalle', pk=orden.pk)
        bloques = form.cleaned_data.get('secciones', bloques)
    return render(request, 'iglesia/editor.html', {
        'form': form, 'bloques': bloques, 'copiar': copiar, 'actual': actual,
        'nombres': Iglesia.objects.values_list('nombre', flat=True) if not actual else [],
    })


def detalle(request, pk):
    orden = get_object_or_404(OrdenCulto.objects.select_related('comunidad'), pk=pk)
    return render(request, 'iglesia/detalle.html', {
        'orden': orden, 'actual': orden.comunidad, 'editable': puede_editar(request, orden),
    })
