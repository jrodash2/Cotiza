"""Documentos de Tesorería. Medidas en puntos PDF y píxeles a 300 ppp."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from tempfile import SpooledTemporaryFile

from django.http import FileResponse
from django.utils.formats import date_format
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from .templatetags.moneda import letras, q

CARTA = (792, 612)
CUARTO = (396, 306)
OFICIO = (612, 936)
FUENTES = Path(__file__).parent / 'static' / 'tesoreria' / 'fonts'
for estilo in ('Lato-Regular', 'Lato-Bold'):
    pdfmetrics.registerFont(TTFont(estilo, str(FUENTES / (estilo + '.ttf'))))
LOGO = Path(__file__).resolve().parent.parent / 'iglesia' / 'ienpg.png'
TINTA = '#153d52'
VERDE = '#11645d'


def envolver(texto, ancho, medir):
    lineas = []
    linea = ''
    for palabra in texto.split():
        propuesta = (linea + ' ' + palabra).strip()
        if medir(propuesta) <= ancho:
            linea = propuesta
            continue
        if linea:
            lineas.append(linea)
        linea = ''
        for caracter in palabra:
            if linea and medir(linea + caracter) > ancho:
                lineas.append(linea)
                linea = ''
            linea += caracter
    return lineas + [linea]


@lru_cache(maxsize=80)
def fuente(tamano, negrita):
    return ImageFont.truetype(str(FUENTES / ('Lato-Bold.ttf' if negrita else 'Lato-Regular.ttf')), tamano)


def imagen(m, entidad, marcas=None):
    hoja = Image.new('RGB', (1650, 1275), 'white')
    dibujo = ImageDraw.Draw(hoja)

    def texto(cadena, x, y, ancho, alto, tam=39, negrita=False, color=TINTA, centro=False):
        if not cadena:
            return
        for puntos in range(tam, 3, -1):
            tipografia = fuente(puntos, negrita)
            filas = envolver(cadena, ancho - 6, tipografia.getlength)
            paso = int(puntos * 1.28)
            if paso * len(filas) <= alto:
                break
        inicio = y + (alto - paso * len(filas)) / 2
        for i, fila in enumerate(filas):
            izq = x + (ancho - tipografia.getlength(fila)) / 2 if centro else x
            dibujo.text((izq, inicio + i * paso), fila, font=tipografia, fill=color)

    ingreso = m.tipo == 'I'
    dibujo.rectangle((0, 0, 1650, 18), fill=VERDE)
    with Image.open(LOGO) as logo:
        marca = logo.convert('RGBA')
        marca.thumbnail((161, 187))
        hoja.paste(marca, (70, 60), marca)
    texto(entidad.nombre, 267, 49, 871, 116, 50, True)
    texto(entidad.direccion, 267, 166, 871, 79, 34)
    texto('RECIBO DE INGRESO' if ingreso else 'COMPROBANTE', 1152, 71, 430, 58, 33, True, VERDE, True)
    texto('No. ' + m.folio, 1152, 134, 430, 83, 57, True, '#a53242', True)
    dibujo.line((70, 270, 1580, 270), fill='#c69b52', width=4)
    dibujo.rounded_rectangle((70, 308, 1580, 506), radius=25, fill='#e9f5f2')
    texto(m.get_tipo_display().upper() + '   /   ' + m.fondo.nombre.upper(), 112, 320, 820, 74, 32, True, VERDE)
    texto(q(m.total), 110, 389, 828, 105, 79, True, VERDE)
    dibujo.line((965, 345, 965, 470), fill='#b7d9d1', width=3)
    texto(date_format(m.fecha, r'd \d\e F \d\e Y'), 1000, 338, 544, 77, 38, True, TINTA, True)
    texto(m.get_medio_display(), 1000, 410, 544, 68, 36, centro=True)
    texto('RECIBIDO DE' if ingreso else 'ENTREGADO A' if m.tipo == 'E' else 'REFERENCIA',
          75, 538, 615, 50, 30, True, VERDE)
    texto(m.persona or 'Sin identificar', 75, 594, 615, 119, 45, True)
    texto('CANTIDAD EN LETRAS', 739, 538, 830, 50, 30, True, VERDE)
    texto(letras(m.total), 739, 594, 830, 119, 41)
    dibujo.line((70, 730, 1580, 730), fill='#d6e2e5', width=3)
    if ingreso:
        for x, codigo, etiqueta in [(80, 'diezmo', 'Diezmo'), (557, 'especial', 'Ofrenda especial'), (1220, 'otros', 'Otros')]:
            activo = m.concepto_recibo == codigo
            dibujo.rounded_rectangle((x, 762, x + 50, 812), radius=10,
                                     outline=VERDE, width=3, fill=VERDE if activo else 'white')
            if activo:
                dibujo.line([(x + 9, 787), (x + 21, 799), (x + 42, 773)], fill='white', width=6)
            texto(etiqueta, x + 73, 748, 383, 78, 37, True)
        dibujo.line((70, 846, 1580, 846), fill='#d6e2e5', width=3)
    detalle = m.detalle
    if ingreso and m.concepto_recibo == 'diezmo' and not detalle:
        detalle = date_format(m.fecha, 'F Y')
    y = 860 if ingreso else 765
    texto('CONCEPTO', 75, y, 980, 44, 30, True, VERDE)
    texto(' · '.join(filter(None, [m.categoria, detalle])), 75, y + 48, 995, 1020 - y - 48, 41)
    texto('CANTIDAD × PRECIO', 1110, y, 468, 44, 29, True, VERDE, True)
    texto(f'{m.cantidad} × {q(m.precio)}', 1110, y + 48, 468, 82, 38, True, TINTA, True)
    if m.anulado:
        dibujo.rounded_rectangle((75, 1030, 1575, 1123), radius=14, fill='#ffedef')
        texto('ANULADO · ' + m.motivo, 90, 1034, 1470, 84, 41, True, '#a53242', True)
    for x in (144, 930):
        dibujo.line((x, 1140, x + 576, 1140), fill=TINTA, width=2)
    marcas = {} if m.anulado else (marcas or {})
    sello_grande = ingreso and marcas.get('sello_img')
    if marcas:
        for campo, centro in [('firma_img', 432), ('sello_img', 1218)]:
            if marcas.get(campo):
                with Image.open(BytesIO(marcas[campo])) as marca:
                    alto = 145 if campo == "sello_img" and sello_grande else 116
                    escala = min(555 / marca.width, alto / marca.height)
                    tamano = tuple(max(1, round(d * escala)) for d in marca.size)
                    marca = marca.resize(tamano, Image.Resampling.LANCZOS)
                    hoja.paste(marca, (centro - marca.width // 2, 1140 - round(marca.height * .80)), marca)
    inicio_nombre = 1166 if marcas.get('firma_img') else 1147
    texto(entidad.firma, 120, inicio_nombre, 624, 1201 - inicio_nombre, 31, True, TINTA, True)
    texto('Firma del tesorero(a)', 120, 1201, 624, 42, 27, centro=True)
    texto('Sello de tesorería', 910, 1171 if sello_grande else (1157 if marcas.get('sello_img') else 1150), 616, 62, 30, centro=True)
    archivo = BytesIO()
    hoja.save(archivo, 'JPEG', quality=95, dpi=(300, 300))
    archivo.seek(0)
    return archivo


def lotes_pdf(movimientos, entidad, cuatro, nombre, marcas=None):
    archivo = SpooledTemporaryFile(max_size=8 * 1024 * 1024)
    pdf = Canvas(archivo, pagesize=CARTA if cuatro else CUARTO)
    pdf.setTitle(nombre)
    por_hoja = 4 if cuatro else 1
    for i, m in enumerate(movimientos.iterator(chunk_size=100)):
        pos = i % por_hoja
        if i and not pos:
            pdf.showPage()
        x = (pos % 2) * CUARTO[0]
        y = (1 - pos // 2) * CUARTO[1] if cuatro else 0
        pdf.drawImage(ImageReader(imagen(m, entidad, marcas)), x, y, *CUARTO)
        if cuatro and not pos:
            pdf.setStrokeColorRGB(.72, .72, .72)
            pdf.setLineWidth(.4)
            pdf.setDash(3, 4)
            pdf.line(396, 0, 396, 612)
            pdf.line(0, 306, 792, 306)
    pdf.save()
    archivo.seek(0)
    return FileResponse(archivo, as_attachment=True, filename=nombre + '.pdf')


def filas_informe(datos, informes):
    mes = date_format(datos['siguiente'], 'F Y')
    general = datos.get('general')
    for indice, (fondo, secciones) in enumerate(informes, 1):
        if general:
            yield 'fondo', fondo['nombre'].upper(), f'FONDO {indice:02d}'
        else:
            yield 'titulo', fondo['nombre'].upper(), ''
        yield 'subtotal', 'Saldo anterior', q(fondo['anterior'])
        for seccion in secciones:
            unidades = seccion['tipo'] == 'D'
            formato = str if unidades else q
            yield 'seccion', seccion['nombre'], formato(seccion['total'])
            for grupo in seccion['categorias']:
                yield 'subtotal', grupo['nombre'], formato(grupo['subtotal'])
                for m in grupo['filas']:
                    partes = [f'{m.fecha:%d/%m}   #{m.folio}', m.persona, m.detalle, m.get_medio_display()]
                    if not unidades and (m.cantidad > 1 or m.fondo_id == 'P'):
                        partes.append(f'{m.cantidad} × {q(m.precio)}')
                    yield 'item', '   ·   '.join(filter(None, partes)), formato(m.cantidad if unidades else m.total)
        yield 'cierre' if general else 'seccion', 'Saldo para ' + mes, q(fondo['saldo'])
    if len(informes) != 1 or datos.get('general'):
        yield 'resumen' if general else 'titulo', 'RESUMEN GENERAL', ''
        for f in datos['fondos']:
            yield 'item', f['nombre'], q(f['saldo'])
        yield 'seccion', 'Saldo de fondos', q(datos['total'])
        arqueo = datos['arqueo']
        if arqueo:
            yield 'item', 'Efectivo disponible', q(arqueo.efectivo)
            yield 'item', 'Estado de cuenta', q(arqueo.banco)
            yield 'subtotal', 'Total disponible', q(datos['disponible'])
            yield 'seccion', 'Diferencia' if datos['diferencia'] else 'Sumas iguales', q(
                datos['diferencia'] or datos['total'])
        else:
            yield 'subtotal', 'Conciliación pendiente', ''


def ajustar(pdf, filas, ancho, alto):
    # Medir las celdas antes de dibujar. Las filas completas pasan a la columna siguiente.
    def distribuir(columnas, tam):
        espacio = (ancho - 12 * (columnas - 1)) / columnas
        resultado = [[]]
        medidas = []
        for estilo, etiqueta, monto in filas:
            fuente_pdf = 'Lato-Regular' if estilo == 'item' else 'Lato-Bold'
            limite = espacio - tam * 1.4 - pdf.stringWidth(monto, fuente_pdf, tam)
            if limite < tam * 4:
                return None
            lineas = envolver(etiqueta, limite, lambda s: pdf.stringWidth(s, fuente_pdf, tam))
            altura = (1.18 * len(lineas) + (.65 if estilo == 'titulo' else .35)) * tam
            if estilo in ('fondo', 'resumen'):
                altura += 1.45 * tam  # Incluye el espacio que separa fondos.
            medidas.append((estilo, fuente_pdf, lineas, monto, altura))

        usado = 0
        cabecera = None
        for indice, fila in enumerate(medidas):
            nueva = fila[0] in ('fondo', 'resumen')
            requerido = fila[-1]
            if nueva and indice + 1 < len(medidas):
                requerido += medidas[indice + 1][-1]
            if usado + requerido > alto:
                if len(resultado) == columnas or not resultado[-1]:
                    return None
                resultado.append([])
                usado = 0
                if cabecera and not nueva:
                    resultado[-1].append(cabecera)
                    usado = cabecera[-1]
                if usado + requerido > alto:
                    return None
            if nueva:
                cabecera = fila
            resultado[-1].append(fila)
            usado += fila[-1]
        return resultado

    mejor = 0
    for columnas in range(1, min(6, 1 + len(filas) // 35) + 1):
        bajo, alto_tam = mejor, 16
        if mejor and not distribuir(columnas, mejor):
            continue
        while bajo == 0 or alto_tam - bajo > bajo * .005:
            tam = (bajo + alto_tam) / 2
            prueba = distribuir(columnas, tam)
            if prueba:
                bajo = tam
                mejor = tam
                distribucion = prueba
                n = columnas
            else:
                alto_tam = tam
    return mejor, n, distribucion


def encabezado_general(pdf, datos, titulo):
    entidad = datos['entidad']

    def rotulo(x, y, texto, tam, ancho, color, fuente='Lato-Bold'):
        pdf.setFillColor(color)
        pdf.setFont(fuente, min(tam, ancho / max(1, pdf.stringWidth(texto, fuente, 1))))
        pdf.drawString(x, y, texto)

    pdf.setFillColor(TINTA)
    pdf.rect(27, 916, 558, 3, fill=1, stroke=0)
    pdf.setFillColor('#cc963d')
    pdf.rect(27, 916, 48, 3, fill=1, stroke=0)
    pdf.drawImage(str(LOGO), 27, 858, 45, 51, mask='auto', preserveAspectRatio=True)
    y = 908
    for texto, fuente_pdf, tam, color in [(entidad.nombre, 'Lato-Bold', 15, TINTA),
                                           (entidad.direccion, 'Lato-Regular', 11, '#526777')]:
        lineas = envolver(texto, 502, lambda t: pdf.stringWidth(t, fuente_pdf, tam))
        while len(lineas) > 2:
            tam -= 1
            lineas = envolver(texto, 502, lambda t: pdf.stringWidth(t, fuente_pdf, tam))
        for linea in lineas:
            y -= tam + 2
            rotulo(83, y, linea, tam, 502, color, fuente_pdf)
        y -= 2
    rotulo(27, 837, titulo, 22, 370, TINTA)
    pdf.setFillColor(VERDE)
    pdf.setFont('Lato-Bold', 12)
    pdf.drawRightString(585, 838, date_format(datos['mes'], 'F Y').capitalize())

    indicadores = [('Saldo anterior', 'anterior', '#eef3f7', TINTA),
                   ('Ingresos', 'ingresos', '#e5f4ee', VERDE),
                   ('Egresos', 'egresos', '#fff0e8', '#933e24'),
                   ('Saldo final', 'saldo', TINTA, '#ffffff')]
    for i, (etiqueta, clave, fondo, tinta) in enumerate(indicadores):
        x = 27 + 141 * i
        pdf.setFillColor(fondo)
        pdf.roundRect(x, 773, 135, 48, 5, stroke=0, fill=1)
        rotulo(x + 10, 805, etiqueta.upper(), 9, 115, tinta)
        monto = sum(f[clave] for f in datos['fondos'])
        rotulo(x + 10, 784, q(monto), 15, 115, tinta)


def oficio(datos, informes, titulo, nombre, descargar):
    archivo = BytesIO()
    pdf = Canvas(archivo, pagesize=OFICIO)
    pdf.setTitle(titulo)
    entidad = datos['entidad']

    def centrar(texto, y, puntos, fuente_pdf='Lato-Regular'):
        longitud = pdf.stringWidth(texto, fuente_pdf, puntos)
        pdf.setFont(fuente_pdf, puntos * min(1, 550 / max(1, longitud)))
        pdf.drawCentredString(306, y, texto)

    general = datos.get('general')
    if general:
        encabezado_general(pdf, datos, titulo)
    else:
        pdf.setFillColor(VERDE)
        pdf.rect(0, 929, 612, 7, fill=1, stroke=0)
        pdf.drawImage(str(LOGO), 27, 864, 45, 55, mask='auto', preserveAspectRatio=True)
        for valor, y, puntos, tipo in [(entidad.nombre, 898, 15, 'Lato-Bold'),
                                        (entidad.direccion, 879, 11, 'Lato-Regular')]:
            lineas = envolver(valor, 500, lambda s: pdf.stringWidth(s, tipo, puntos))
            while len(lineas) > 2:
                puntos -= 1
                lineas = envolver(valor, 500, lambda s: pdf.stringWidth(s, tipo, puntos))
            pdf.setFont(tipo, puntos)
            pdf.setFillColor(TINTA)
            for i, linea in enumerate(lineas):
                pdf.drawString(84, y + (len(lineas) - 1 - i) * puntos, linea)
        pdf.setStrokeColor('#c69b52')
        pdf.line(27, 858, 585, 858)
        pdf.setFillColor(VERDE)
        centrar(titulo + '   /   ' + date_format(datos['mes'], 'F Y').capitalize(), 835, 16, 'Lato-Bold')
    filas = list(filas_informe(datos, informes))
    techo = 761 if general else 817
    alto_tabla = techo - (122 if datos.get('firma_img') or datos.get('sello_img') else 74)
    tam, n, columnas = ajustar(pdf, filas, 558, alto_tabla)
    ancho = (558 - 12 * (n - 1)) / n
    colores = {'fondo': TINTA, 'resumen': VERDE, 'cierre': '#c5e8df',
               'titulo': VERDE, 'seccion': '#dcece9', 'subtotal': '#eef4f6', 'item': '#ffffff'}
    for i, columna in enumerate(columnas):
        x = 27 + i * (ancho + 12)
        y = techo
        extra = (alto_tabla - sum(f[-1] for f in columna)) / len(columna)
        if i and i == len(columnas)-1:
            extra = min(extra, .55 * tam)
        for fila, (estilo, fuente_pdf, lineas, monto, altura) in enumerate(columna):
            h = altura + extra
            if estilo in ('fondo', 'resumen') and y < techo:
                y -= tam * .85
                h -= tam * .85
            fondo = colores[estilo]
            tinta = '#ffffff' if estilo in ('titulo', 'fondo', 'resumen') else TINTA
            banda = estilo in ('fondo', 'resumen')
            if general:
                if estilo == 'item':
                    fondo = '#f7fafb' if fila % 2 else '#ffffff'
                elif estilo == 'subtotal':
                    fondo, tinta = '#ffffff', '#516978'
                elif estilo == 'seccion':
                    fondo = '#eaf1f5'
                elif estilo == 'cierre':
                    fondo, tinta = '#d9f1e9', '#07594e'
            pdf.setFillColor(fondo)
            pdf.setStrokeColor('#dbe5ea' if general else '#bdcdd0')
            pdf.setLineWidth(min(.45, tam / 10))
            if banda:
                pdf.roundRect(x, y - h, ancho, h, .3 * tam, fill=1, stroke=0)
                pdf.setFillColor('#eac179')
                pdf.rect(x, y - .78 * h, .2 * tam, .56 * h, fill=1, stroke=0)
            else:
                pdf.rect(x, y - h, ancho, h, fill=1, stroke=int(not general))
                if general:
                    pdf.line(x, y - h, x + ancho, y - h)
            pdf.setFillColor(tinta)
            pdf.setFont(fuente_pdf, tam)
            base = y - h / 2 - .34 * tam
            for j, linea in enumerate(lineas):
                pdf.drawString(x + tam * .45, base + ((len(lineas) - 1) / 2 - j) * tam * 1.18, linea)
            if estilo == 'fondo':
                pdf.setFillColor('#ffe0a2')
            pdf.drawRightString(x + ancho - tam * .45, base, monto)
            y -= h
    pdf.setStrokeColor(TINTA)
    pdf.setFillColor(TINTA)
    pdf.line(195, 48, 417, 48)
    for campo, x in [('firma_img', 188), ('sello_img', 310)]:
        if datos.get(campo):
            marca = ImageReader(BytesIO(datos[campo]))
            ancho, alto = marca.getSize()
            escala = min(114 / ancho, 65 / alto)
            pdf.drawImage(marca, x + (114 - ancho * escala) / 2, 48 - alto * escala * .15,
                          ancho * escala, alto * escala, mask='auto')
    if general:
        centrar(entidad.firma, 32, 10, 'Lato-Bold')
        pdf.setFillColor(VERDE)
        centrar('Firma y sello', 20, 8)
    else:
        centrar(entidad.firma + '   ·   Firma y sello', 32, 10)
    pdf.save()
    archivo.seek(0)
    return FileResponse(archivo, filename=nombre + '.pdf', as_attachment=descargar)
