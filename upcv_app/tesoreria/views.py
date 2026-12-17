import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import DecimalField, F, Q, Sum
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import Arqueo, Datos, Registro
from .models import Conciliacion, Encabezado, Movimiento


def privado(view):
    @never_cache
    @login_required(login_url='cotizaciones:login')
    @wraps(view)
    def acceso(request, *args, **kwargs):
        if not (request.user.is_superuser or request.user.groups.filter(
                name__in=['Administrador', 'Tesorería']).exists()):
            raise PermissionDenied
        return view(request, *args, **kwargs)
    return acceso


def periodo(request):
    valor = request.GET.get('mes') or timezone.localdate().strftime('%Y-%m')
    try:
        mes = datetime.strptime(valor, '%Y-%m').date()
        siguiente = (mes + timedelta(days=32)).replace(day=1)
    except (ValueError, OverflowError):
        raise Http404
    return mes, siguiente


def resumen(mes, siguiente):
    activos = Movimiento.objects.filter(anulado=None, fecha__lt=siguiente)
    fondos = {clave: dict(clave=clave, nombre=nombre, anterior=Decimal(0),
                          ingresos=Decimal(0), egresos=Decimal(0), donados=0)
              for clave, nombre in Movimiento.FONDOS}
    previos = activos.filter(Q(fecha__lt=mes) | Q(tipo='A'))
    for fila in previos.order_by().values('fondo', 'tipo').annotate(
            importe=Sum(F('precio') * F('cantidad'), output_field=DecimalField())):
        fondos[fila['fondo']]['anterior'] += fila['importe'] * (-1 if fila['tipo'] == 'E' else 1)
    movimientos = activos.filter(fecha__gte=mes).exclude(tipo='A')
    for m in movimientos:
        fondo = fondos[m.fondo]
        if m.tipo == 'D':
            fondo['donados'] += m.cantidad
        else:
            fondo['ingresos' if m.tipo == 'I' else 'egresos'] += m.total
    for f in fondos.values():
        f['saldo'] = f['anterior'] + f['ingresos'] - f['egresos']
    total = sum(f['saldo'] for f in fondos.values())
    arqueo = Conciliacion.objects.filter(mes=mes).first()
    disponible = arqueo.efectivo + arqueo.banco if arqueo else None
    return dict(mes=mes, siguiente=siguiente, fondos=fondos.values(), total=total,
                arqueo=arqueo, disponible=disponible, movimientos=movimientos,
                diferencia=total - disponible if arqueo else None)


@privado
def panel(request):
    mes, siguiente = periodo(request)
    datos = resumen(mes, siguiente)
    form = Arqueo(request.POST if request.method == 'POST' else None, instance=datos['arqueo'])
    if request.method == 'POST' and form.is_valid():
        Conciliacion.objects.update_or_create(mes=mes, defaults={**form.cleaned_data, 'autor': request.user})
        return redirect(f"{request.path}?mes={mes:%Y-%m}#conciliar")
    filas = Movimiento.objects.filter(fecha__gte=mes, fecha__lt=siguiente)
    q = request.GET.get('q', '').strip()
    if q:
        filas = filas.filter(Q(persona__icontains=q) | Q(categoria__icontains=q) | Q(detalle__icontains=q))
    fondo = request.GET.get('fondo', '')
    if fondo:
        filas = filas.filter(fondo=fondo)
    pagina = Paginator(filas.order_by('-fecha', '-pk'), 20).get_page(request.GET.get('pagina'))
    datos.update(form=form, pagina=pagina, q=q, filtro=fondo)
    return render(request, 'tesoreria/panel.html', datos)


@privado
def nuevo(request):
    mes, _ = periodo(request)
    hoy = timezone.localdate()
    tipo = request.GET.get('tipo', 'I')
    inicial = dict(envio=uuid.uuid4(), tipo=tipo, medio='C',
                   fecha=hoy if hoy.replace(day=1) == mes else mes)
    if tipo == 'A':
        inicial.update(categoria='Saldo inicial', fecha=mes)
    form = Registro(request.POST if request.method == 'POST' else None, initial=inicial)
    if request.method == 'POST':
        with transaction.atomic():
            Encabezado.objects.select_for_update().get(pk=1)
            try:
                envio = uuid.UUID(request.POST.get('envio', ''))
            except ValueError:
                envio = None
            previo = Movimiento.objects.filter(envio=envio, autor=request.user).first()
            if previo:
                return redirect('tesoreria:recibo', pk=previo.pk)
            if form.is_valid():
                m = form.save(commit=False)
                activos = Movimiento.objects.filter(fondo=m.fondo, anulado=None)
                if m.tipo == 'A' and activos.filter(tipo='A').exists():
                    form.add_error('fondo', 'Este fondo ya tiene saldo inicial.')
                elif m.tipo == 'A' and activos.filter(fecha__lt=m.fecha).exists():
                    form.add_error('fecha', 'El saldo inicial debe preceder a los movimientos del fondo.')
                elif activos.filter(tipo='A', fecha__gt=m.fecha).exists():
                    form.add_error('fecha', 'La fecha es anterior al saldo inicial.')
                else:
                    m.autor = request.user
                    m.apertura = m.fondo if m.tipo == 'A' else None
                    m.save()
                    return redirect('tesoreria:recibo', pk=m.pk)
    personas = Movimiento.objects.filter(anulado=None).exclude(persona='').order_by(
        'persona').values_list('persona', flat=True).distinct()
    return render(request, 'tesoreria/form.html', dict(form=form, personas=personas, mes=mes))


@privado
def configurar(request):
    form = Datos(request.POST if request.method == 'POST' else None, instance=Encabezado.objects.get(pk=1))
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tesoreria:panel')
    return render(request, 'tesoreria/form.html', dict(form=form, config=True))


@privado
def recibo(request, pk):
    m = get_object_or_404(Movimiento, pk=pk)
    return render(request, 'tesoreria/documento.html', dict(m=m, mes=m.fecha, entidad=Encabezado.objects.get(pk=1)))


@privado
@require_POST
def anular(request, pk):
    motivo = request.POST.get('motivo', '').strip()
    if not 1 <= len(motivo) <= 250:
        return render(request, 'tesoreria/documento.html', dict(
            m=get_object_or_404(Movimiento, pk=pk), entidad=Encabezado.objects.get(pk=1),
            error='Indica el motivo de la anulación.'), status=400)
    Movimiento.objects.filter(pk=pk, anulado=None).update(
        anulado=timezone.now(), anulado_por=request.user, motivo=motivo, apertura=None)
    return redirect('tesoreria:recibo', pk=pk)


@privado
def informe(request):
    datos = resumen(*periodo(request))
    clave = request.GET.get('fondo', 'T')
    fondo = next((f for f in datos['fondos'] if f['clave'] == clave), None)
    if not fondo:
        raise Http404
    grupos = {}
    for m in datos['movimientos']:
        if m.fondo == clave:
            grupos.setdefault((m.tipo, m.categoria.casefold()), []).append(m)
    secciones = []
    for tipo, nombre, campo in [('I', 'Ingresos', 'ingresos'), ('E', 'Egresos', 'egresos'),
                                ('D', 'Garrafones donados', 'donados')]:
        if tipo == 'D' and clave != 'P':
            continue
        categorias = []
        for (codigo, _), filas in grupos.items():
            if codigo == tipo:
                categorias.append(dict(nombre=filas[0].categoria, filas=filas,
                                       subtotal=sum(m.cantidad if tipo == 'D' else m.total for m in filas)))
        secciones.append(dict(tipo=tipo, nombre=nombre, categorias=categorias, total=fondo[campo]))
    datos.update(fondo=fondo, secciones=secciones, entidad=Encabezado.objects.get(pk=1))
    return render(request, 'tesoreria/documento.html', datos)
