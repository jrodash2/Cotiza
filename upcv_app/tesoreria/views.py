import uuid
from datetime import datetime, timedelta
from decimal import Decimal
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import DecimalField, F, Q, Sum
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from .forms import Arqueo, Datos, Lote, NuevoFondo, Registro, SaldosIniciales
from .models import Conciliacion, Encabezado, Fondo, Movimiento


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
              for clave, nombre in Fondo.opciones()}
    previos = activos.filter(Q(fecha__lt=mes) | Q(tipo='A'))
    for fila in previos.order_by().values('fondo', 'tipo').annotate(
            importe=Sum(F('precio') * F('cantidad'), output_field=DecimalField())):
        fondos[fila['fondo']]['anterior'] += fila['importe'] * (-1 if fila['tipo'] == 'E' else 1)
    movimientos = activos.filter(fecha__gte=mes).exclude(tipo='A')
    for m in movimientos:
        fondo = fondos[m.fondo_id]
        if m.tipo == 'D':
            fondo['donados'] += m.cantidad
        else:
            fondo['ingresos' if m.tipo == 'I' else 'egresos'] += m.total
    for f in fondos.values():
        f['saldo'] = f['anterior'] + f['ingresos'] - f['egresos']
    total = sum(f['saldo'] for f in fondos.values())
    arqueo = Conciliacion.objects.filter(mes=mes).first()
    disponible = arqueo.efectivo + arqueo.banco if arqueo else None
    return dict(mes=mes, ultimo=siguiente - timedelta(days=1), siguiente=siguiente, fondos=fondos.values(), total=total,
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
    tamanos = (10, 20, 50, 100)
    limite = next((n for n in tamanos if str(n) == request.GET.get('limite')), 20)
    pagina = Paginator(filas.select_related('fondo').order_by('-fecha', '-pk'), limite).get_page(request.GET.get('pagina'))
    datos.update(tamanos=tamanos, limite=limite, entidad=Encabezado.objects.get(pk=1),
                 numeros=pagina.paginator.get_elided_page_range(pagina.number, on_each_side=1, on_ends=1))
    datos.update(primera_vez=not Movimiento.objects.filter(anulado=None).exists(), form=form, pagina=pagina, q=q, filtro=fondo)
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
                activos = Movimiento.objects.filter(fondo=m.fondo_id, anulado=None)
                if m.tipo == 'A' and activos.filter(tipo='A').exists():
                    form.add_error('fondo', 'Este fondo ya tiene saldo inicial.')
                elif m.tipo == 'A' and activos.filter(fecha__lt=m.fecha).exists():
                    form.add_error('fecha', 'El saldo inicial debe preceder a los movimientos del fondo.')
                elif activos.filter(tipo='A', fecha__gt=m.fecha).exists():
                    form.add_error('fecha', 'La fecha es anterior al saldo inicial.')
                else:
                    m.autor = request.user
                    m.apertura = m.fondo_id if m.tipo == 'A' else None
                    m.save()
                    return redirect('tesoreria:recibo', pk=m.pk)
    personas = Movimiento.objects.filter(anulado=None).exclude(persona='').order_by(
        'persona').values_list('persona', flat=True).distinct()
    return render(request, 'tesoreria/form.html', dict(form=form, personas=personas, mes=mes))


@privado
def configurar(request):
    form = Datos(request.POST if request.method == 'POST' else None, request.FILES or None, instance=Encabezado.objects.get(pk=1))
    if request.method == 'POST' and form.is_valid():
        form.save()
        return redirect('tesoreria:panel')
    return render(request, 'tesoreria/form.html', dict(form=form, config=True))


def seleccion(request, entidad, movimiento=None):
    modo = request.GET.get('marcas', '') if movimiento is None or movimiento.admite_marcas_tesoreria else ''
    firma = entidad.firma_png if modo in ('firma', 'ambas') else None
    sello = entidad.sello_inclinado if modo in ('sello', 'ambas') else None
    modo = 'ambas' if firma and sello else 'firma' if firma else 'sello' if sello else ''
    return dict(marcas=modo, firma_img=firma, sello_img=sello)


@privado
def recibo(request, pk):
    m = get_object_or_404(Movimiento, pk=pk)
    entidad = Encabezado.objects.get(pk=1)
    return render(request, 'tesoreria/documento.html', dict(
        m=m, mes=m.fecha, entidad=entidad, **seleccion(request, entidad, m)))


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


def secciones_fondo(fondo, grupos):
    clave = fondo['clave']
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
    return secciones


@privado
def informe(request):
    datos = resumen(*periodo(request))
    clave = request.GET.get('fondo', 'T')
    general = clave == 'general'
    solo_resumen = clave == 'resumen'
    fondos = [f for f in datos['fondos'] if general or f['clave'] == clave]
    if not fondos and not solo_resumen:
        raise Http404
    grupos = {}
    for m in datos['movimientos']:
        por_fondo = grupos.setdefault(m.fondo_id, {})
        por_fondo.setdefault((m.tipo, m.categoria.casefold()), []).append(m)
    informes = [(f, secciones_fondo(f, grupos.get(f['clave'], {}))) for f in fondos]
    titulo = 'Informe general' if general else 'Resumen general' if solo_resumen else 'Informe de ' + fondos[0]['nombre']
    datos.update(entidad=Encabezado.objects.get(pk=1), general=general, solo_resumen=solo_resumen,
                 clave=clave, informes=informes, titulo=titulo)
    if not general and not solo_resumen:
        datos['fondo'] = fondos[0]
    datos.update(seleccion(request, datos['entidad']))
    if request.GET.get('excel') == 'descargar':
        from .excel import libro_informe
        return libro_informe(datos)
    if request.GET.get('pdf'):
        from .exportar import oficio
        return oficio(datos, informes, titulo, f"informe-{clave}-{datos['mes']:%Y-%m}",
                      request.GET['pdf'] == 'descargar')
    return render(request, 'tesoreria/documento.html', datos)


@privado
def jpg(request, pk):
    from .exportar import imagen
    m = get_object_or_404(Movimiento.objects.select_related('fondo'), pk=pk)
    clase = 'recibo' if m.tipo == 'I' else 'comprobante'
    entidad = Encabezado.objects.get(pk=1)
    marcas = seleccion(request, entidad, m)
    return FileResponse(imagen(m, entidad, marcas), as_attachment=True,
                        filename=f'{clase}-{m.folio}.jpg')


@privado
def lote(request):
    form = Lote(request.GET)
    if form.is_valid():
        from .exportar import lotes_pdf
        datos = form.cleaned_data
        movimientos = Movimiento.objects.select_related('fondo').filter(
            anulado=None, fecha__range=(datos['desde'], datos['hasta']))
        if datos['clase'] == 'recibos':
            movimientos = movimientos.filter(tipo='I')
        else:
            movimientos = movimientos.exclude(tipo='I')
        if movimientos.exists():
            nombre = f"{datos['clase']}-{datos['desde']}-{datos['hasta']}"
            entidad = Encabezado.objects.get(pk=1)
            return lotes_pdf(movimientos, entidad, datos['formato'] == '4', nombre, seleccion(request, entidad))
        form.add_error(None, 'No hay documentos vigentes de este tipo para las fechas indicadas.')
    return render(request, 'tesoreria/lote_error.html', {'form': form}, status=400)


@privado
@transaction.atomic
def apertura(request):
    mes, _ = periodo(request)
    if request.method == 'POST':
        # El mismo bloqueo que en nuevo evita saldos duplicados entre sesiones.
        Encabezado.objects.select_for_update().get(pk=1)
    registrados = {m.fondo_id: m for m in Movimiento.objects.select_related('fondo').filter(tipo='A', anulado=None)}
    form = SaldosIniciales(request.POST if request.method == 'POST' else None,
                           initial={'mes': mes}, registrados=registrados)
    if request.method == 'POST' and form.is_valid():
        mes = form.cleaned_data['mes']
        for clave, _ in Fondo.opciones():
            importe = form.cleaned_data.get(clave)
            if importe is not None:
                Movimiento.objects.create(fecha=mes, fondo_id=clave, apertura=clave, tipo='A',
                                          precio=importe, categoria='Saldo inicial',
                                          envio=uuid.uuid4(), autor=request.user)
        return redirect(f"{reverse('tesoreria:panel')}?mes={mes:%Y-%m}")
    return render(request, 'tesoreria/apertura.html', {
        'mes': mes, 'form': form, 'registrados': registrados.values(),
        'pendientes': len(registrados) < len(Fondo.opciones()),
    })


@privado
@transaction.atomic
def nuevo_fondo(request):
    mes, _ = periodo(request)
    if request.method == 'POST':
        Encabezado.objects.select_for_update().get(pk=1)
    form = NuevoFondo(request.POST if request.method == 'POST' else None)
    if request.method == 'POST' and form.is_valid():
        form.instance.codigo = uuid.uuid4().hex
        form.save()
        return redirect(f"{reverse('tesoreria:apertura')}?mes={mes:%Y-%m}")
    return render(request, 'tesoreria/form.html', dict(form=form, alta_fondo=True, mes=mes))
