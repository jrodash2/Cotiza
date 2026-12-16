from io import BytesIO
from pathlib import Path

from django.http import FileResponse
from django.utils.formats import date_format
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt


def romano(numero):
    letras = ''
    for valor, signo in ((1000, 'M'), (900, 'CM'), (500, 'D'), (400, 'CD'),
                         (100, 'C'), (90, 'XC'), (50, 'L'), (40, 'XL'),
                         (10, 'X'), (9, 'IX'), (5, 'V'), (4, 'IV'), (1, 'I')):
        veces, numero = divmod(numero, valor)
        letras += signo * veces
    return letras


def descargar_word(orden):
    doc = Document()
    doc.core_properties.author = ''
    pagina = doc.sections[0]
    pagina.page_width, pagina.page_height = Inches(8.5), Inches(11)
    pagina.left_margin = pagina.right_margin = Inches(.6)
    pagina.top_margin = pagina.bottom_margin = Inches(.55)
    marco = OxmlElement('w:pgBorders')
    marco.set(qn('w:offsetFrom'), 'page')
    for lado in ('top', 'left', 'bottom', 'right'):
        borde = OxmlElement('w:' + lado)
        for atributo, valor in dict(val='double', sz='8', space='16', color='BA8B3A').items():
            borde.set(qn('w:' + atributo), valor)
        marco.append(borde)
    pagina._sectPr.insert_element_before(marco, 'w:cols', 'w:docGrid')

    estilo = doc.styles['Normal']
    estilo.font.name = 'Arial'
    estilo.font.size = Pt(10.5)
    estilo.paragraph_format.space_after = Pt(1)
    estilo.paragraph_format.line_spacing = 1.05

    cabecera = doc.add_table(rows=1, cols=3)
    cabecera.autofit = False
    for columna, ancho in zip(cabecera.columns, (.8, 5.7, .8)):
        columna.width = columna.cells[0].width = Inches(ancho)
    logo, centro, _ = cabecera.rows[0].cells
    logo.paragraphs[0].add_run().add_picture(str(Path(__file__).with_name('ienpg.png')), width=Inches(.53))
    titulo = centro.paragraphs[0]
    titulo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for texto, destacado in ((orden.comite, False), (orden.titulo, True),
                             (orden.iglesia, False), (orden.direccion_impresa, False)):
        if texto:
            if titulo.runs:
                titulo.add_run().add_break()
            titulo.add_run(texto.upper()).bold = destacado

    fecha = doc.add_paragraph(date_format(orden.fecha, r'l d \d\e F \d\e Y').upper())
    fecha.paragraph_format.space_before = Pt(6)
    fecha.paragraph_format.space_after = Pt(0)
    if orden.celebrante or orden.operador:
        responsables = doc.add_paragraph()
        responsables.paragraph_format.tab_stops.add_tab_stop(Inches(7.28), WD_TAB_ALIGNMENT.RIGHT)
        if orden.celebrante:
            responsables.add_run(orden.cargo + ' ')
            responsables.add_run(orden.celebrante).underline = True
        if orden.operador:
            responsables.add_run(('\t' if orden.celebrante else '') + 'Operador de cabina de sonido ')
            responsables.add_run(orden.operador).underline = True

    for i, seccion in enumerate(orden.secciones, 1):
        if seccion['titulo']:
            encabezado = doc.add_paragraph()
            encabezado.paragraph_format.keep_with_next = True
            encabezado.paragraph_format.space_before = Pt(8)
            encabezado.paragraph_format.space_after = Pt(4)
            encabezado.add_run(f"{romano(i)}. {seccion['titulo'].upper()}").bold = True
        for j, acto in enumerate(seccion['actos'], 1):
            fila = doc.add_paragraph()
            formato = fila.paragraph_format
            formato.keep_together = True
            formato.left_indent = Inches(.10)
            fila.add_run(f"{j}. {acto['nombre']}")
            if acto['detalle']:
                formato.tab_stops.add_tab_stop(Inches(2.65), leader=WD_TAB_LEADER.LINES)
                formato.left_indent = Inches(2.65)
                formato.first_line_indent = Inches(-2.55)
                fila.add_run(' \t ' + acto['detalle'])
            if acto['nota']:
                formato.keep_with_next = True
                doc.add_paragraph(acto['nota']).paragraph_format.left_indent = Inches(.4)
    if orden.notas:
        notas = doc.add_paragraph()
        notas.paragraph_format.space_before = Pt(14)
        notas.add_run(orden.notas).bold = True
    archivo = BytesIO()
    doc.save(archivo)
    archivo.seek(0)
    return FileResponse(archivo, as_attachment=True, filename=f'orden-{orden.fecha}-{orden.pk}.docx')
