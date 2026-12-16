from datetime import date, datetime, timedelta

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


def obtener_iglesia(request, nombre, direccion=''):
    iglesia = Iglesia.objects.filter(nombre__iexact=nombre).first()
    if not iglesia:
        iglesia = Iglesia.objects.create(nombre=nombre, direccion=direccion)
        request.session['iglesias_propias'] = [*request.session.get('iglesias_propias', []), iglesia.pk]
    return iglesia


def puede_editar_direccion(request, iglesia):
    return (iglesia.pk in request.session.get('iglesias_propias', [])
            or puede_editar_comunidad(request, iglesia)
            or (not iglesia.direccion and iglesia.ordenes.filter(
                pk__in=request.session.get('ordenes_propias', [])).exists()))


@require_POST
@transaction.atomic
def direccion(request, iglesia_id):
    iglesia = get_object_or_404(Iglesia.objects.select_for_update(), pk=iglesia_id)
    if not puede_editar_direccion(request, iglesia):
        raise PermissionDenied
    valor = request.POST.get('direccion', '').strip()
    if not valor or len(valor) > 300:
        return render(request, 'iglesia/error.html', status=400)
    iglesia.direccion = valor
    iglesia.save(update_fields=['direccion'])
    if iglesia.pk not in request.session.get('iglesias_propias', []):
        request.session['iglesias_propias'] = [*request.session.get('iglesias_propias', []), iglesia.pk]
    return redirect('iglesia:comunidad', iglesia_id=iglesia.pk)


@require_POST
@transaction.atomic
def crear_iglesia(request):
    nombre = request.POST.get('nombre', '').strip()
    valor = request.POST.get('direccion', '').strip()
    if len(valor) > 300 or not 1 <= len(nombre) <= 250:
        return render(request, 'iglesia/error.html', status=400)
    return redirect('iglesia:comunidad', iglesia_id=obtener_iglesia(request, nombre, valor).pk)


def inicio(request, iglesia_id=None):
    iglesias = Iglesia.objects.all().annotate(total=Count('ordenes'))
    actual = get_object_or_404(iglesias, pk=iglesia_id) if iglesia_id else None
    q = request.GET.get('q', '').strip()
    ordenes = actual.ordenes.all() if actual else OrdenCulto.objects.none()
    anios = ordenes.dates('fecha', 'year', order='DESC')
    fecha = request.GET.get('fecha', '').strip()
    anio = request.GET.get('anio', '').strip()
    if q:
        criterio = Q(titulo__icontains=q) | Q(celebrante__icontains=q) | Q(operador__icontains=q)
        for formato in ('%d/%m/%Y', '%Y-%m-%d', '%d-%m-%Y', '%Y'):
            try:
                dia = datetime.strptime(q, formato).date()
            except ValueError:
                continue
            criterio |= Q(fecha__year=dia.year) if formato == '%Y' else Q(fecha=dia)
            break
        ordenes = ordenes.filter(criterio)
    if fecha:
        try:
            ordenes = ordenes.filter(fecha=date.fromisoformat(fecha))
        except ValueError:
            ordenes = ordenes.none()
    if anio:
        if len(anio) == 4 and anio.isdecimal() and int(anio):
            ordenes = ordenes.filter(fecha__year=int(anio))
        else:
            ordenes = ordenes.none()
    pagina = Paginator(ordenes, 10).get_page(request.GET.get('pagina'))
    if actual:
        administra = puede_editar_comunidad(request, actual)
        propias = set(request.session.get('ordenes_propias', []))
        for orden in pagina:
            orden.editable = administra or orden.pk in propias
    hoy = timezone.localdate()
    return render(request, 'iglesia/inicio.html', {
        'anios': anios, 'fecha': fecha, 'anio': anio,
        'editar_direccion': actual and puede_editar_direccion(request, actual),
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
            orden.fecha = date(2026, 12, 20)
            if not actual:
                monte = Iglesia.objects.filter(nombre__iexact=orden.iglesia).first()
                if not monte:
                    monte = Iglesia.objects.filter(nombre__iendswith='Monte de Santidad',
                                                   direccion='San Agustin Ac. El Progreso').first()
                if monte:
                    orden.iglesia = monte.nombre
                    orden.direccion = monte.direccion
            if request.user.is_authenticated:
                orden.celebrante = 'Hna. Norma Marroquín'
                orden.operador = 'Hno. Julio Rodas'
            else:
                # Los nombres de la orden original son privados.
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
    if actual and not form.is_bound:
        form.initial['direccion'] = orden.direccion or actual.direccion
    if not actual:
        form.fields['iglesia'].widget.attrs.update({
            'list': 'mis-iglesias', 'placeholder': 'Escribe o elige una iglesia',
        })
    bloques = orden.secciones
    if form.is_bound:
        if form.is_valid():
            with transaction.atomic():
                nueva = orden.pk is None
                orden.comunidad = actual or obtener_iglesia(
                    request, orden.iglesia or 'Mi iglesia', orden.direccion)
                if orden.direccion == orden.comunidad.direccion:
                    orden.direccion = ''
                form.save()
                if nueva:
                    request.session['ordenes_propias'] = [
                        *request.session.get('ordenes_propias', []), orden.pk,
                    ]
                return redirect('iglesia:detalle', pk=orden.pk)
        bloques = form.cleaned_data.get('secciones', bloques)
    return render(request, 'iglesia/editor.html', {
        'form': form, 'bloques': bloques, 'copiar': copiar, 'actual': actual,
        'nombres': Iglesia.objects.values_list('nombre', 'direccion') if not actual else [],
    })


def detalle(request, pk):
    orden = get_object_or_404(OrdenCulto.objects.select_related('comunidad'), pk=pk)
    return render(request, 'iglesia/detalle.html', {
        'orden': orden, 'actual': orden.comunidad, 'editable': puede_editar(request, orden),
    })


def word(request, pk):
    from .documento import descargar_word
    orden = get_object_or_404(OrdenCulto.objects.select_related('comunidad'), pk=pk)
    return descargar_word(orden)
