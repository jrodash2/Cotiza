import uuid

from django.contrib.auth.models import User, Group
from django.test import TestCase

from .models import Movimiento


class TesoreriaTests(TestCase):
    def setUp(self):
        self.usuario = User.objects.create_user('tesorero')
        self.usuario.groups.add(Group.objects.get(name='Tesorería'))
        self.client.force_login(self.usuario)
        self.url = '/tesoreria/'
        self.fecha = '?mes=2026-11'

    def registrar(self, tipo='I', fondo='T', precio='100.25', cantidad=1, **otros):
        datos = dict(fecha='2026-11-01', envio=uuid.uuid4(), tipo=tipo, fondo=fondo,
                     precio=precio, cantidad=cantidad, categoria='Diezmos', persona='Prueba', medio='C')
        datos.update(otros)
        return self.client.post(self.url + 'nuevo/', datos)

    def test_acceso(self):
        recibo = self.registrar().url
        self.assertContains(self.client.get(recibo), 'Recibo de ingreso')
        self.assertIn('no-store', self.client.get(recibo)['Cache-Control'])
        self.client.logout()
        self.assertEqual(self.client.get(recibo).status_code, 302)
        usuario = User.objects.create_user('sinpermiso')
        self.client.force_login(usuario)
        for ruta in (self.url, recibo, self.url + 'informe/', self.url + 'nuevo/', self.url + 'configurar/'):
            self.assertEqual(self.client.get(ruta).status_code, 403)
        self.assertEqual(self.client.post(self.url + 'anular/1/').status_code, 403)
        usuario.groups.add(Group.objects.get_or_create(name='Administrador')[0])
        self.assertContains(self.client.get(self.url), 'Movimientos y recibos')

    def test_informe(self):
        self.registrar('A', precio='172502.42')
        self.registrar(precio='8080.19')
        self.registrar('E', precio='5969.95')
        self.registrar('A', 'P', '10714.25')
        self.registrar('A', 'F', '40226.00')
        self.client.post(self.url + self.fecha, {'efectivo': '25360.05', 'banco': '200192.86'})
        resumen = self.client.get(self.url + 'informe/' + self.fecha + '&fondo=resumen')
        self.assertContains(resumen, 'Sumas iguales')
        self.assertContains(resumen, 'Q 225,552.91')
        self.assertContains(resumen, 'Q 174,612.66')
        self.assertContains(self.client.get(self.url + '?mes=2027-01'), 'Q 174,612.66')
        self.assertContains(self.client.get(self.url + 'informe/?mes=2026-12'), 'enero 2027')

    def test_purificadora(self):
        self.registrar('I', 'P', '7', 10)
        self.registrar('E', 'P', '3', 10)
        self.registrar('D', 'P', '0', 5)
        self.client.post(self.url + self.fecha, {'efectivo': 2, 'banco': 30})
        informe = self.client.get(self.url + 'informe/' + self.fecha + '&fondo=P')
        self.assertNotContains(informe, 'Resumen general')
        self.assertContains(self.client.get(self.url + 'informe/' + self.fecha + '&fondo=general'), 'Diferencia Q 8.00')
        self.assertEqual(informe.context['fondo']['donados'], 5)
        self.assertEqual(informe.context['fondo']['saldo'], 40)

    def test_anular_y_reintentar(self):
        envio = uuid.uuid4()
        url = self.registrar(envio=envio).url
        self.assertEqual(self.registrar(envio=envio).url, url)
        m = Movimiento.objects.get()
        ruta = f'/tesoreria/anular/{m.pk}/'
        self.assertEqual(self.client.get(ruta).status_code, 405)
        self.assertEqual(self.client.post(ruta, {'motivo': ''}).status_code, 400)
        self.client.post(ruta, {'motivo': 'Duplicado'})
        self.assertContains(self.client.get(url), 'ANULADO')
        self.assertEqual(self.client.get(self.url + self.fecha).context['total'], 0)

    def test_validacion(self):
        self.registrar('A')
        self.registrar('A')
        self.registrar(fecha='2026-10-30')
        self.registrar(precio='-3')
        self.registrar(cantidad=0)
        self.registrar('D', 'T', 0)
        self.assertEqual(Movimiento.objects.count(), 1)

    def test_apertura_parcial_y_saldo_cero(self):
        ruta = self.url + 'saldos-iniciales/'
        datos = {'mes': '2026-11', 'T': '1250.50', 'P': '0', 'F': ''}
        self.assertRedirects(self.client.post(ruta, datos), self.url + self.fecha)
        self.client.post(ruta, datos)
        self.assertEqual(Movimiento.objects.count(), 2)
        self.assertTrue(Movimiento.objects.filter(apertura='P', precio=0).exists())
        fondos = list(self.client.get(self.url + self.fecha).context['fondos'])
        self.assertEqual(fondos[0]['anterior'], 1250.50)
        self.assertEqual(fondos[0]['ingresos'], 0)
        self.assertEqual(self.client.get(self.url + '?mes=2026-10').context['total'], 0)
        self.assertEqual(self.client.get(self.url + '?mes=2026-12').context['total'], 1250.50)

    def test_apertura_atomica(self):
        self.registrar()
        ruta = self.url + 'saldos-iniciales/'
        for monto in ['-1', '200']:
            self.client.post(ruta, {'mes': '2026-12', 'T': monto, 'P': '50'})
        self.assertFalse(Movimiento.objects.filter(tipo='A').exists())

    def test_nuevo_fondo(self):
        from .models import Fondo
        ruta = self.url + 'fondos/nuevo/'
        self.client.post(ruta, {'nombre': 'Construcción'})
        self.client.post(ruta, {'nombre': ' construcción '})
        self.assertEqual(Fondo.objects.count(), 4)
        codigo = Fondo.objects.get(nombre='Construcción').pk
        self.client.post(self.url + 'saldos-iniciales/', {'mes': '2026-11', codigo: '70'})
        self.registrar('E', codigo, '10')
        informe = self.client.get(self.url + 'informe/' + self.fecha + '&fondo=' + codigo)
        self.assertContains(informe, 'Construcción')
        self.assertEqual(informe.context['fondo']['saldo'], 60)
        self.assertEqual(informe.context['total'], 60)

    def test_recibo_en_letras(self):
        url = self.registrar(precio='2000', detalle='Enero y febrero').url
        recibo = self.client.get(url)
        for texto in ['Dos mil quetzales exactos', 'Enero y febrero', 'ienpg.svg', 'Firma del tesorero']:
            self.assertContains(recibo, texto)
        self.assertContains(recibo, '✓', count=1)
        url = self.registrar(precio='21.01', categoria='Ofrenda especial').url
        self.assertContains(self.client.get(url), 'Veintiún quetzales con un centavo')
        url = self.registrar(precio='1000000', categoria='Proyecto').url
        self.assertContains(self.client.get(url), 'Un millón de quetzales exactos')

    def pdf(self, ruta, **parametros):
        from io import BytesIO
        from pypdf import PdfReader
        respuesta = self.client.get(self.url + ruta, parametros)
        self.assertEqual(respuesta['Content-Type'], 'application/pdf')
        return PdfReader(BytesIO(b''.join(respuesta.streaming_content)))

    def test_archivos(self):
        from io import BytesIO
        from PIL import Image
        for i in range(5):
            self.registrar(fecha='2026-11-30' if i else '2026-11-01')
        self.registrar('E')
        self.registrar('I', fecha='2026-12-01')
        anulado = self.registrar('E').url
        self.client.post(anulado.replace('recibo/', 'anular/'), {'motivo': 'Prueba'})
        for mov in (Movimiento.objects.filter(tipo='I').first(), Movimiento.objects.filter(tipo='E').first()):
            resp = self.client.get(f'/tesoreria/recibo/{mov.pk}/imagen.jpg')
            imagen = Image.open(BytesIO(b''.join(resp.streaming_content)))
            self.assertEqual(imagen.size, (1650, 1275))
        ruta = 'descargas/pdf/'
        rango = dict(desde='2026-11-01', hasta='2026-11-30')
        for clase, cantidad in [('recibos', 5), ('comprobantes', 1)]:
            for formato, dimensiones in [('4', (792, 612)), ('1', (396, 306))]:
                pdf = self.pdf(ruta, clase=clase, formato=formato, **rango)
                self.assertEqual(len(pdf.pages), (cantidad + int(formato)-1)//int(formato))
                self.assertEqual(sum(len(p['/Resources']['/XObject']) for p in pdf.pages), cantidad)
                self.assertEqual(tuple(pdf.pages[0].mediabox[2:]), dimensiones)
        self.assertEqual(self.client.get(self.url + ruta, dict(
            desde='2026-12-01', hasta='2026-11-01', clase='recibos', formato='4')).status_code, 400)

    def test_separacion_fondos(self):
        vista = self.client.get(self.url + "informe/", {"mes": "2026-11", "fondo": "general"})
        fondos = vista.context["fondos"]
        self.assertContains(vista, 'class="bloque-fondo"', count=len(fondos) + 1)
        for i in range(1, len(fondos) + 1):
            self.assertContains(vista, f'href="#fondo-{i}"')
            self.assertContains(vista, f'id="fondo-{i}"')
            self.assertContains(vista, f"Fondo {i:02d}")

    def test_indicadores_pdf_por_fondo(self):
        self.registrar(fondo='T', precio='150')
        self.registrar(fondo='P', precio='70')
        self.registrar(tipo='E', fondo='P', precio='10')
        for fondo, ingresos, saldo in [('T', '150', '150'), ('P', '70', '60'), ('F', '0', '0'),
                                       ('general', '220', '210'), ('resumen', '220', '210')]:
            pdf = self.pdf('informe/', mes='2026-11', fondo=fondo, pdf='descargar')
            self.assertEqual(len(pdf.pages), 1)
            texto = pdf.pages[0].extract_text()
            self.assertIn('SALDO ANTERIOR', texto)
            self.assertIn('EGRESOS', texto)
            self.assertIn(f'INGRESOS\nQ {ingresos}.00', texto)
            self.assertIn(f'SALDO FINAL\nQ {saldo}.00', texto)

    def test_oficio(self):
        from datetime import date
        from decimal import Decimal
        for fondo in ('P', 'general', 'resumen'):
            pdf = self.pdf('informe/', mes='2026-11', fondo=fondo, pdf='descargar')
            self.assertEqual(len(pdf.pages), 1)
            self.assertEqual(tuple(pdf.pages[0].mediabox[2:]), (612, 936))
            self.assertEqual('RESUMEN GENERAL' in pdf.pages[0].extract_text(), fondo != 'P')
        Movimiento.objects.bulk_create([
            Movimiento(autor=self.usuario, tipo='I', fondo_id='T', fecha=date(2026,11,1),
                       envio=uuid.uuid4(), categoria='Diezmos', precio=Decimal('1.50'),
                       persona=f'Persona {i}', detalle='enero y febrero') for i in range(350)])
        pdf = self.pdf('informe/', mes='2026-11', fondo='general', pdf='descargar')
        self.assertEqual(len(pdf.pages), 1)
        texto = pdf.pages[0].extract_text()
        self.assertEqual(texto.count('Persona'), 350)
        self.assertIn("FONDO 01", texto)
        self.assertIn('Q 525.00', texto)

    def test_paginacion_y_membrete(self):
        from .models import Encabezado
        Encabezado.objects.filter(pk=1).update(nombre='Centro Norte', direccion='Zona 4')
        for i in range(12):
            self.registrar(persona=f'Familia {i}')
        self.registrar(fondo='P', persona='Familia externa')
        resultado = self.client.get(self.url, dict(mes='2026-11', q='Familia', fondo='T',
                                                   limite=10, pagina=2))
        self.assertEqual(len(resultado.context['pagina']), 2)
        self.assertContains(resultado, '11–12 de 12 movimientos')
        self.assertContains(resultado, 'q=Familia&amp;limite=10&amp;pagina=1')
        egreso = self.registrar('E').url
        for url in (egreso, self.url + 'informe/' + self.fecha + '&fondo=general',
                    self.url + 'informe/' + self.fecha + '&fondo=resumen'):
            vista = self.client.get(url)
            for texto in ('Centro Norte', 'Zona 4', 'ienpg.svg'):
                self.assertContains(vista, texto)
        pagina = self.pdf('informe/', mes='2026-11', fondo='general', pdf='descargar').pages[0]
        self.assertIn('Centro Norte', pagina.extract_text())
        self.assertIn('Zona 4', pagina.extract_text())
        self.assertTrue(pagina['/Resources']['/XObject'])

    def png_prueba(self, color, formato='PNG'):
        from io import BytesIO
        from PIL import Image
        from django.core.files.uploadedfile import SimpleUploadedFile
        salida = BytesIO()
        Image.new('RGB', (120, 60), color).save(salida, formato)
        return SimpleUploadedFile('prueba.png', salida.getvalue(), 'image/png')

    def test_imagenes_privadas(self):
        from .models import Encabezado
        url = self.url + 'configurar/'
        campos = dict(nombre='Centro', direccion='Zona 5', firma='Responsable')
        invalido = self.client.post(url, dict(campos, nueva_firma=self.png_prueba('red', 'JPEG')))
        self.assertContains(invalido, 'PNG válida')
        self.assertFalse(Encabezado.objects.get().firma_png)
        self.assertRedirects(self.client.post(url, dict(campos, nueva_firma=self.png_prueba('red'),
                                                       nuevo_sello=self.png_prueba('blue'))), self.url)
        self.client.post(url, campos)
        self.assertContains(self.client.get(url), 'data:image/png', count=2)
        self.assertContains(self.client.get(url), 'value="Responsable"')
        recibo = self.registrar().url
        for modo, cantidad in [('', 0), ('ambas', 2), ('sello', 1), ('firma', 1)]:
            self.assertContains(self.client.get(recibo, {'marcas': modo}), 'data:image/png', count=cantidad)
            pdf = self.pdf('informe/', mes='2026-11', fondo='general', pdf='descargar', marcas=modo)
            self.assertEqual(len(pdf.pages), 1)
            self.assertEqual(len(pdf.pages[0]['/Resources']['/XObject']), 1 + cantidad)
        self.client.post(url, dict(campos, quitar_firma='on'))
        self.assertFalse(Encabezado.objects.get().firma_png)
        self.assertTrue(Encabezado.objects.get().sello_png)
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 302)
        self.assertEqual(self.client.get(recibo, {'marcas': 'ambas'}).status_code, 302)

    def test_marcas_en_jpg_y_lotes(self):
        from io import BytesIO
        from PIL import Image
        self.client.post(self.url + 'configurar/', dict(nombre='Centro', firma='Responsable',
                         nueva_firma=self.png_prueba('red'), nuevo_sello=self.png_prueba('blue')))
        for tipo, clase in [('I', 'recibos'), ('E', 'comprobantes')]:
            recibo = self.registrar(tipo).url
            ruta = recibo + 'imagen.jpg'
            def jpg(modo):
                return b''.join(self.client.get(ruta, {'marcas': modo}).streaming_content)
            original = jpg('')
            con_marcas = jpg('ambas')
            if tipo == 'E':
                self.assertEqual(original, con_marcas)
                vista = self.client.get(recibo, {'marcas': 'ambas'})
                self.assertContains(vista, 'Firma de quien recibe')
                self.assertContains(vista, 'Sello de quien recibe')
                for texto in ('Responsable', 'Firma del tesorero', 'data:image/png', 'name="marcas"'):
                    self.assertNotContains(vista, texto)
            else:
                self.assertNotEqual(original, con_marcas)
                imagen = Image.open(BytesIO(con_marcas))
                self.assertGreater(imagen.getpixel((432, 1080))[0], 220)
                self.assertLess(imagen.getpixel((432, 1080))[2], 30)
                self.assertLess(imagen.getpixel((1218, 1080))[0], 30)
                self.assertLess(imagen.getpixel((432, 1150))[2], 30)
                self.assertLess(imagen.getpixel((1175, 1150))[0], 30)
                self.assertGreater(imagen.getpixel((1261, 1150))[0], 220)
                self.assertEqual(imagen.getpixel((1261, 1035))[0] < 30, tipo == 'I')
            pdf = self.pdf('descargas/pdf/', desde='2026-11-01', hasta='2026-11-30',
                           clase=clase, formato='4', marcas='ambas')
            self.assertEqual(pdf.pages[0].images[0].data, con_marcas)
            self.client.post(recibo.replace('recibo/', 'anular/'), {'motivo': 'Error'})
            self.assertEqual(jpg(''), jpg('ambas'))

    def test_desglose_documento(self):
        for categoria, fondo, cantidad, mostrar in [
                ('Diezmo', 'T', 1, False), ('Ofrenda especial', 'T', 1, False),
                ('Electricidad', 'P', 1, False),
                ('Garrafón', 'P', 1, True), ('Libros', 'T', 3, True)]:
            ruta = self.registrar(categoria=categoria, fondo=fondo, cantidad=cantidad).url
            self.assertContains(self.client.get(ruta), 'Cantidad × precio', count=int(mostrar))

    def test_informes_excel(self):
        from io import BytesIO
        from openpyxl import load_workbook
        self.registrar(persona='=1+1')
        self.registrar(fondo='P', categoria='Venta', cantidad=3, precio='7')
        self.client.post(self.url + 'configurar/', dict(nombre='Centro', firma='Responsable',
                         nueva_firma=self.png_prueba('red'), nuevo_sello=self.png_prueba('blue')))
        for clave in ['T', 'P', 'F', 'general', 'resumen']:
            params = dict(mes='2026-11', fondo=clave)
            ruta = self.url + 'informe/'
            self.assertContains(self.client.get(ruta, params), 'Descargar Excel')
            params.update(excel='descargar', marcas='ambas' if clave == 'general' else '')
            respuesta = self.client.get(ruta, params)
            self.assertIn('.xlsx', respuesta['Content-Disposition'])
            libro = load_workbook(BytesIO(b''.join(respuesta.streaming_content)))
            self.assertEqual(len(libro.worksheets), 4 if clave == 'general' else 1)
            for hoja in libro:
                self.assertEqual(len(hoja._images), 3 if clave == 'general' else 1)
            if clave in ('general', 'resumen'):
                self.assertEqual(libro.active['E9'].value, 121.25)
            elif clave == 'T':
                self.assertEqual(libro.active['C9'].data_type, 's')
                self.assertEqual(libro.active['C9'].value, '=1+1')
                self.assertIsNone(libro.active['F9'].value)
                self.assertEqual(libro.active['H9'].value, 100.25)
            elif clave == 'P':
                self.assertEqual([c.value for c in libro.active[9][5:]], [3, 7, 21])

    def test_nombre_y_cargo_bajo_firma(self):
        from io import BytesIO
        from openpyxl import load_workbook
        recibo = self.registrar().url
        egreso = self.registrar('E').url
        informe = self.url + 'informe/'
        for cargo in ('Tesorera', 'Tesorero'):
            self.assertRedirects(self.client.post(self.url + 'configurar/', {
                'nombre': 'Centro', 'firma': 'Alex López', 'cargo': cargo}), self.url)
            for ruta in (recibo, informe):
                self.assertContains(self.client.get(ruta), '<strong>Alex López</strong>')
                self.assertContains(self.client.get(ruta), cargo)
            self.assertNotContains(self.client.get(egreso), 'Alex López')
            texto = self.pdf('informe/', pdf='descargar').pages[0].extract_text()
            self.assertIn('Alex López\n' + cargo, texto)
            respuesta = self.client.get(informe, {'excel': 'descargar'})
            hoja = load_workbook(BytesIO(b''.join(respuesta.streaming_content))).active
            self.assertEqual(hoja.cell(hoja.max_row - 1, 1).value, 'Alex López')
            self.assertEqual(hoja.cell(hoja.max_row, 1).value, cargo)

    def test_sesion_exclusiva_tesoreria(self):
        self.usuario.set_password('acceso-prueba')
        self.usuario.save()
        self.client.logout()
        for login in ('/signin/', '/cotizaciones/login/'):
            respuesta = self.client.post(login, dict(username='tesorero', password='acceso-prueba'))
            self.assertRedirects(respuesta, self.url)
            for ruta in (self.url, self.url + 'nuevo/', self.url + 'configurar/'):
                pagina = self.client.get(ruta)
                self.assertContains(pagina, 'Cerrar sesión')
                for texto in ('Cotiza', 'Servicio Técnico', '/cotizaciones/', 'Tecnologías de Guatemala'):
                    self.assertNotContains(pagina, texto)
            for ruta in ('/', '/admin/', '/cotizaciones/', '/cotizaciones/ventas/',
                         '/almacen/dahsboard/', '/servicio-tecnico/', '/usuario/crear/'):
                self.assertRedirects(self.client.get(ruta), self.url, fetch_redirect_response=False)
                self.assertEqual(self.client.post(ruta).status_code, 403)
            self.client.post('/logout/')
            self.assertNotIn('_auth_user_id', self.client.session)
            self.usuario.groups.add(Group.objects.get_or_create(name='Administrador')[0])

    def test_descargas_con_descriptor_wsgi(self):
        from os import fstat
        from django.test import RequestFactory
        from django.urls import resolve
        recibo = self.registrar().url
        ruta = self.url + 'informe/?mes=2026-11&fondo=T&marcas=&'
        for url, firma in [(ruta + 'pdf=descargar', b'%PDF-'), (ruta + 'pdf=ver', b'%PDF-'),
                           (ruta + 'excel=descargar', b'PK'), (recibo + 'imagen.jpg', b'\xff\xd8'),
                           (self.url + 'descargas/pdf/?desde=2026-11-01&hasta=2026-11-30&clase=recibos&formato=4', b'%PDF-')]:
            with self.subTest(url=url):
                request = RequestFactory().get(url)
                request.user = self.usuario
                ruta_resuelta = resolve(request.path)
                respuesta = ruta_resuelta.func(request, **ruta_resuelta.kwargs)
                self.assertEqual(respuesta.status_code, 200)
                archivo = respuesta.file_to_stream
                try:
                    longitud = fstat(archivo.fileno()).st_size
                    contenido = b''.join(respuesta.streaming_content)
                    self.assertTrue(contenido.startswith(firma))
                    self.assertEqual(longitud, len(contenido))
                finally:
                    archivo.close()
