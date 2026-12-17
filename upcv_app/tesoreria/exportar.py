"""Documentos de Tesorería. Medidas en puntos PDF y píxeles a 300 ppp."""
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from tempfile import SpooledTemporaryFile

import reportlab
from django.http import FileResponse
from django.utils.formats import date_format
from PIL import Image, ImageDraw, ImageFont
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from .templatetags.moneda import letras, q

CARTA = (792, 612)
CUARTO = (396, 306)
OFICIO = (612, 936)
FUENTES = Path(reportlab.__file__).parent / 'fonts'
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
    return ImageFont.truetype(str(FUENTES / ('VeraBd.ttf' if negrita else 'Vera.ttf')), tamano)


def imagen(m, entidad):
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
    with Image.open(LOGO) as logo:
        marca = logo.convert('RGBA')
        marca.thumbnail((225, 245))
        hoja.paste(marca, (66, 62), marca)
    nombre = entidad.nombre.upper()
    if nombre in ('IGLESIA PRESBITERIANA MONTE DE SANTIDAD', 'IGLESIA EVANGÉLICA PRESBITERIANA MONTE DE SANTIDAD'):
        texto('IGLESIA EVANGÉLICA PRESBITERIANA', 292, 65, 795, 64, 39, centro=True)
        texto('“MONTE DE SANTIDAD”', 292, 130, 795, 76, 56, True, centro=True)
    else:
        texto(nombre, 292, 65, 795, 140, 48, True, centro=True)
    texto(entidad.direccion, 292, 207, 795, 93, 33, centro=True)
    dibujo.rounded_rectangle((1110, 60, 1590, 209), radius=20, outline=TINTA, width=3)
    texto('R E C I B O' if ingreso else 'COMPROBANTE', 1120, 68, 460, 52, 33, True, centro=True)
    texto('No. ' + m.folio, 1120, 120, 460, 82, 51, True, '#ab2536', True)
    texto('POR  ' + q(m.total), 1095, 215, 505, 90, 45, True, centro=True)
    dibujo.rounded_rectangle((55, 326, 1595, 1215), radius=22, outline=TINTA, width=3)

    def linea(etiqueta, valor, y, alto=103):
        texto(etiqueta, 85, y, 343, alto, 30, True)
        texto(valor, 438, y, 1110, alto, 39)
        dibujo.line((430, y + alto, 1555, y + alto), fill=TINTA, width=2)

    linea('RECIBIDO DE' if ingreso else 'ENTREGADO A' if m.tipo == 'E' else 'REFERENCIA',
          m.persona or ('Anónimo' if ingreso else '—'), 340)
    linea('LA CANTIDAD DE', letras(m.total), 451, 118)
    if ingreso:
        texto('POR CONCEPTO DE', 85, 600, 340, 65, 29, True)
        conceptos = [('diezmo', 'Diezmo del mes de', m.detalle or date_format(m.fecha, 'F Y')),
                     ('especial', 'Ofrenda especial', m.detalle),
                     ('otros', 'Otros', ' · '.join(filter(None, [m.categoria, m.detalle])))]
        for i, (clave, nombre, detalle) in enumerate(conceptos):
            y = 585 + i * 104
            dibujo.rectangle((434, y + 25, 492, y + 75), outline=TINTA, width=3)
            texto(nombre, 511, y, 365, 100, 33, True)
            if m.concepto_recibo == clave:
                dibujo.line([(441, y + 50), (459, y + 67), (490, y + 22)], fill=VERDE, width=8)
                texto(detalle, 883, y, 671, 99, 38)
            dibujo.line((880, y + 100, 1555, y + 100), fill=TINTA, width=2)
    else:
        linea(m.get_tipo_display().upper(), m.categoria, 580)
        linea('CONCEPTO', m.detalle or '—', 690, 145)
    texto(date_format(m.fecha, r'd \d\e F \d\e Y'), 998, 904, 560, 78, 35, True, centro=True)
    info = [m.fondo.nombre, m.get_medio_display(), f'{m.cantidad} × {q(m.precio)}']
    texto('  ·  '.join(filter(None, info)), 86, 904, 890, 82, 30)
    if m.anulado:
        texto('ANULADO · ' + m.motivo, 88, 990, 1460, 100, 42, True, '#ab2536', True)
    dibujo.line((110, 1105, 815, 1105), fill=TINTA, width=2)
    texto(entidad.firma + ' · Firma del tesorero(a)', 106, 1110, 720, 92, 28, centro=True)
    texto('Sello de tesorería', 880, 1120, 640, 70, 27, centro=True)
    archivo = BytesIO()
    hoja.save(archivo, 'JPEG', quality=95, dpi=(300, 300))
    archivo.seek(0)
    return archivo


def lotes_pdf(movimientos, entidad, cuatro, nombre):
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
        pdf.drawImage(ImageReader(imagen(m, entidad)), x, y, *CUARTO)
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
    for fondo, secciones in informes:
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
        yield 'seccion', 'Saldo para ' + mes, q(fondo['saldo'])
    if len(informes) != 1 or datos.get('general'):
        yield 'titulo', 'RESUMEN GENERAL', ''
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
        usado = 0
        for estilo, etiqueta, monto in filas:
            fuente_pdf = 'Helvetica' if estilo == 'item' else 'Helvetica-Bold'
            limite = espacio - tam * 1.4 - pdf.stringWidth(monto, fuente_pdf, tam)
            if limite < tam * 4:
                return None
            lineas = envolver(etiqueta, limite, lambda s: pdf.stringWidth(s, fuente_pdf, tam))
            altura = (1.18 * len(lineas) + (.65 if estilo == 'titulo' else .35)) * tam
            if altura > alto:
                return None
            if usado + altura > alto:
                if len(resultado) == columnas:
                    return None
                resultado.append([])
                usado = 0
            resultado[-1].append((estilo, fuente_pdf, lineas, monto, altura))
            usado += altura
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


def oficio(datos, informes, titulo, nombre, descargar):
    archivo = BytesIO()
    pdf = Canvas(archivo, pagesize=OFICIO)
    pdf.setTitle(titulo)
    entidad = datos['entidad']

    def centrar(texto, y, puntos, fuente_pdf='Helvetica'):
        longitud = pdf.stringWidth(texto, fuente_pdf, puntos)
        pdf.setFont(fuente_pdf, puntos * min(1, 550 / max(1, longitud)))
        pdf.drawCentredString(306, y, texto)

    pdf.setFillColor(TINTA)
    centrar(entidad.nombre, 900, 14, 'Helvetica-Bold')
    centrar(entidad.direccion, 884, 10)
    pdf.setFillColor(VERDE)
    centrar(titulo + '   /   ' + date_format(datos['mes'], 'F Y').capitalize(), 858, 16, 'Helvetica-Bold')
    filas = list(filas_informe(datos, informes))
    tam, n, columnas = ajustar(pdf, filas, 558, 766)
    ancho = (558 - 12 * (n - 1)) / n
    colores = {'titulo': VERDE, 'seccion': '#dcece9', 'subtotal': '#eef4f6', 'item': '#ffffff'}
    for i, columna in enumerate(columnas):
        x = 27 + i * (ancho + 12)
        y = 840
        extra = (766 - sum(f[-1] for f in columna)) / len(columna)
        if i and i == len(columnas)-1:
            extra = min(extra, .55 * tam)
        for estilo, fuente_pdf, lineas, monto, altura in columna:
            h = altura + extra
            pdf.setFillColor(colores[estilo])
            pdf.setStrokeColor('#bdcdd0')
            pdf.setLineWidth(min(.45, tam / 10))
            pdf.rect(x, y - h, ancho, h, fill=1)
            pdf.setFillColor('#ffffff' if estilo == 'titulo' else TINTA)
            pdf.setFont(fuente_pdf, tam)
            base = y - h / 2 - .34 * tam
            for j, linea in enumerate(lineas):
                pdf.drawString(x + tam * .45, base + ((len(lineas) - 1) / 2 - j) * tam * 1.18, linea)
            pdf.drawRightString(x + ancho - tam * .45, base, monto)
            y -= h
    pdf.setStrokeColor(TINTA)
    pdf.setFillColor(TINTA)
    pdf.line(195, 48, 417, 48)
    centrar(entidad.firma + '   ·   Firma y sello', 32, 10)
    pdf.save()
    archivo.seek(0)
    return FileResponse(archivo, filename=nombre + '.pdf', as_attachment=descargar)
