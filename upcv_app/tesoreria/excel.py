"""Libros de Tesorer\xeda basados en los mismos datos del informe mensual."""
import re
from datetime import date
from decimal import Decimal
from io import BytesIO
from tempfile import SpooledTemporaryFile

from django.http import FileResponse
from django.utils.formats import date_format
from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.drawing.image import Image
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .exportar import LOGO

AZUL = '153D52'
VERDE = '11645D'
CLARO = 'DAEFEA'
MONEDA = '"Q" #,##0.00;[Red]-"Q" #,##0.00'


def fila(hoja, valores, fondo=None):
    numero = hoja.siguiente_fila
    hoja.siguiente_fila += 1
    for i, valor in enumerate(valores, 1):
        celda = hoja.cell(numero, i)
        if isinstance(valor, str):
            # Los textos introducidos por usuarios nunca se interpretan como expresiones de Excel.
            celda.value = ILLEGAL_CHARACTERS_RE.sub('', valor)
            celda.data_type = 's'
        else:
            celda.value = valor
        if isinstance(valor, Decimal):
            celda.number_format = MONEDA
        elif isinstance(valor, date):
            celda.number_format = 'dd/mm/yyyy'
        celda.font = Font(name='Calibri', size=11, bold=bool(fondo),
                          color='FFFFFF' if fondo in (AZUL, VERDE) else AZUL)
        celda.fill = PatternFill('solid', fgColor=fondo or ('F2F6F8' if numero % 2 else 'FFFFFF'))
        celda.alignment = Alignment(vertical='center', wrap_text=True)


def nueva_hoja(libro, datos, nombre, anchos):
    titulo = re.sub(r'[\\/*?:\[\]]', '-', nombre).strip("' ") or 'Fondo'
    hoja = libro.create_sheet(titulo[:27].rstrip("'"))
    hoja.sheet_view.showGridLines = False
    hoja.sheet_properties.pageSetUpPr.fitToPage = True
    hoja.page_setup.orientation = 'landscape'
    hoja.page_setup.fitToWidth = 1
    hoja.page_setup.fitToHeight = 0
    hoja.freeze_panes = 'B6'
    hoja.print_title_rows = '1:5'
    for i, ancho in enumerate(anchos, 1):
        hoja.column_dimensions[get_column_letter(i)].width = ancho
    logo = Image(str(LOGO))
    logo.width, logo.height = 55, 60
    hoja.add_image(logo, 'A1')
    entidad = datos['entidad']
    periodo = date_format(datos['mes'], 'F Y').capitalize()
    for n, texto in enumerate((entidad.nombre, entidad.direccion, nombre + '  \xb7  ' + periodo), 1):
        hoja.merge_cells(start_row=n, start_column=2, end_row=n, end_column=len(anchos))
        celda = hoja.cell(n, 2)
        celda.value = ILLEGAL_CHARACTERS_RE.sub('', texto)
        celda.data_type = 's'
        celda.font = Font(name='Calibri', bold=n != 2, size=11 if n == 2 else 14, color=VERDE if n == 3 else AZUL)
        celda.alignment = Alignment(vertical='center', shrink_to_fit=True)
        hoja.row_dimensions[n].height = 20
    hoja.row_dimensions[4].height = 7
    hoja.siguiente_fila = 5
    return hoja


def resumen(libro, datos):
    hoja = nueva_hoja(libro, datos, 'Resumen general', [36, 21, 21, 21, 21])
    fila(hoja, ['Fondo', 'Saldo anterior', 'Ingresos', 'Egresos', 'Saldo final'], AZUL)
    campos = ('anterior', 'ingresos', 'egresos', 'saldo')
    for f in datos['fondos']:
        fila(hoja, [f['nombre'], *(f[c] for c in campos)])
    fila(hoja, ['Total de fondos', *(sum(f[c] for f in datos['fondos']) for c in campos)], VERDE)
    arqueo = datos['arqueo']
    if arqueo:
        for titulo, monto in [('Efectivo disponible', arqueo.efectivo), ('Estado de cuenta', arqueo.banco),
                              ('Total disponible', datos['disponible']),
                              ('Diferencia' if datos['diferencia'] else 'Sumas iguales',
                               datos['diferencia'] or datos['total'])]:
            fila(hoja, [titulo, None, None, None, monto], CLARO)
    else:
        fila(hoja, ['Conciliaci\xf3n pendiente', None, None, None, None], CLARO)


def detalle(libro, datos, fondo, secciones):
    hoja = nueva_hoja(libro, datos, fondo['nombre'], [15, 14, 30, 40, 19, 13, 19, 21])
    fila(hoja, ['Fecha', 'Folio', 'Persona', 'Concepto', 'Medio', 'Cantidad', 'Precio unitario', 'Total'], AZUL)
    fila(hoja, ['Saldo anterior'] + [None] * 6 + [fondo['anterior']], CLARO)
    def banda(texto, total, color):
        n = hoja.siguiente_fila
        fila(hoja, [texto] + [None] * 6 + [total], color)
        hoja.merge_cells(start_row=n, start_column=1, end_row=n, end_column=7)

    for seccion in secciones:
        unidades = seccion['tipo'] == 'D'
        banda(seccion['nombre'], seccion['total'], VERDE)
        for grupo in seccion['categorias']:
            banda(grupo['nombre'], grupo['subtotal'], CLARO)
            for m in grupo['filas']:
                fila(hoja, [m.fecha, m.folio, m.persona, m.detalle, m.get_medio_display(),
                            m.cantidad if m.mostrar_desglose and not unidades else None,
                            m.precio if m.mostrar_desglose and not unidades else None,
                            m.cantidad if unidades else m.total])
    fila(hoja, ['Saldo final'] + [None] * 6 + [fondo['saldo']], AZUL)


def libro_informe(datos):
    libro = Workbook()
    libro.remove(libro.active)
    if datos['general'] or datos['solo_resumen']:
        resumen(libro, datos)
    for fondo, secciones in datos['informes']:
        detalle(libro, datos, fondo, secciones)
    for hoja in libro:
        n = hoja.max_row + 2
        hoja.row_dimensions[n].height = 58
        for campo, columna in [('firma_img', 'B'), ('sello_img', 'C')]:
            if datos.get(campo):
                marca = Image(BytesIO(datos[campo]))
                escala = min(90 / marca.width, 72 / marca.height)
                marca.width *= escala
                marca.height *= escala
                hoja.add_image(marca, columna + str(n))
        hoja.siguiente_fila = n + 1
        entidad = datos['entidad']
        for indice, valor in enumerate((entidad.firma, entidad.cargo), n + 1):
            if valor:
                fila(hoja, [valor])
                hoja.merge_cells(start_row=indice, start_column=1, end_row=indice, end_column=3)
                hoja.cell(indice, 1).alignment = Alignment(horizontal='center', shrink_to_fit=True)
    # Passenger puede solicitar fileno() al servir la descarga.
    archivo = SpooledTemporaryFile(max_size=8 * 1024 * 1024)
    libro.save(archivo)
    archivo.seek(0)
    nombre = f"informe-{datos['clave']}-{datos['mes']:%Y-%m}.xlsx"
    return FileResponse(archivo, as_attachment=True, filename=nombre,
                        content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
