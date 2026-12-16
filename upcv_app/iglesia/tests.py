import json

from django.contrib.auth.models import Group, User
from django.test import Client, TestCase
from django.urls import reverse

from .models import Iglesia, OrdenCulto
from .plantilla import programa


class IglesiaTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.miembro = User.objects.create_user('liturgia', password='clave-de-prueba')
        cls.miembro.groups.add(Group.objects.get(name='Iglesia'))
        cls.comercial = User.objects.create_user('comercial')
        cls.comercial.groups.add(Group.objects.get_or_create(name='Administrador')[0])

    def test_iglesia_tiene_prioridad_en_acceso_general(self):
        self.miembro.groups.add(Group.objects.get(name='Administrador'))
        response = self.client.post('/signin/', {'username': 'liturgia', 'password': 'clave-de-prueba'})
        self.assertRedirects(response, '/iglesia/')
        menu = self.client.get('/iglesia/')
        self.assertContains(menu, 'Órdenes de culto')
        for texto in ['Tecnologías de Guatemala', 'Cotiza', 'Almacén', 'Servicio técnico']:
            self.assertNotContains(menu, texto)

    def test_no_accede_a_modulos_comerciales(self):
        self.client.force_login(self.miembro)
        for ruta in ['/', '/admin/', '/usuario/crear/', '/dahsboard/', '/almacen/dahsboard/',
                     '/cotizaciones/', '/cotizaciones/ventas/', '/servicio-tecnico/', '/media/logo.png']:
            with self.subTest(ruta=ruta):
                self.assertRedirects(self.client.get(ruta), '/iglesia/', fetch_redirect_response=False)
                self.assertEqual(self.client.post(ruta).status_code, 403)

    def test_entrada_cotizaciones(self):
        self.assertRedirects(self.client.get('/cotizaciones/'), '/cotizaciones/login/?next=/cotizaciones/')
        self.assertContains(self.client.get('/cotizaciones/login/'), 'action="/cotizaciones/login/"')
        self.comercial.set_password('clave-prueba')
        self.comercial.save()
        respuesta = self.client.post('/cotizaciones/login/', {'username': 'comercial', 'password': 'clave-prueba'})
        self.assertRedirects(respuesta, '/cotizaciones/')
        self.assertRedirects(self.client.get('/'), '/iglesia/')

    def test_himnos_del_ejemplo(self):
        himnos = [(a['nombre'], a['detalle']) for s in programa(True)
                  for a in s['actos'] if a['nombre'].startswith('Himno')]
        self.assertEqual(himnos, [
            ('Himno # 90', 'Venid fieles todos'), ('Himno # 97', 'Oíd un son en alta esfera'),
            ('Himno # 52 (anexo)', 'Al mundo paz nació Jesús'), ('Himno # 35', 'Dios te bendiga'),
        ])
        self.assertEqual(programa()[0]['actos'][1]['nombre'], 'Himno #')

    def test_portal_publico_para_cuentas_comerciales(self):
        self.assertContains(self.client.get('/iglesia/'), 'Editar ejemplo')
        self.client.force_login(self.comercial)
        self.assertEqual(self.client.get('/iglesia/').status_code, 200)
        self.assertEqual(self.client.get('/iglesia/nueva/').status_code, 200)
        self.assertEqual(self.client.get('/cotizaciones/').status_code, 200)

    def test_crear_editar_duplicar(self):
        self.client.force_login(self.miembro)
        datos = {'titulo': 'Culto especial', 'fecha': '2026-12-06', 'secciones': json.dumps(programa(True))}
        response = self.client.post('/iglesia/nueva/', datos)
        orden = OrdenCulto.objects.get()
        self.assertRedirects(response, reverse('iglesia:detalle', args=[orden.pk]))
        self.assertEqual(sum(len(b['actos']) for b in orden.secciones), 22)
        datos.update(titulo='Otra orden', secciones=json.dumps(programa()[:2]))
        self.client.post(reverse('iglesia:duplicar', args=[orden.pk]), datos)
        orden.refresh_from_db()
        self.assertEqual(orden.titulo, 'Culto especial')
        self.assertEqual(len(OrdenCulto.objects.get(titulo='Otra orden').secciones), 2)
        datos['titulo'] = 'Título editado'
        self.client.post(reverse('iglesia:editar', args=[orden.pk]), datos)
        orden.refresh_from_db()
        self.assertEqual(orden.titulo, 'Título editado')
        self.assertEqual(len(orden.secciones), 2)

    def test_programa_invalido_no_se_guarda(self):
        self.client.force_login(self.miembro)
        for valor in ['[]', '[null]', '[{"titulo":"I","actos":[42]}]', 'invalido']:
            response = self.client.post('/iglesia/nueva/', {
                'titulo': 'Culto', 'fecha': '2026-12-06', 'secciones': valor,
            })
            self.assertIn('secciones', response.context['form'].errors)
        self.assertFalse(OrdenCulto.objects.exists())

    def test_operador_en_encabezado_y_notas_finales(self):
        self.client.force_login(self.miembro)
        ejemplo = self.client.get('/iglesia/nueva/?modelo=ejemplo')
        self.assertContains(ejemplo, 'Hno. Julio Rodas')
        datos = {
            'titulo': 'Culto', 'fecha': '2026-12-06', 'celebrante': 'Norma',
            'operador': 'Julio', 'notas': 'Aviso final', 'secciones': json.dumps(programa(True)),
        }
        response = self.client.post('/iglesia/nueva/', datos, follow=True)
        self.assertContains(response, 'Operador de cabina', count=1)
        self.assertContains(response, '<u>Julio</u>')
        self.assertContains(response, '<div class="notas-finales">Aviso final</div>')
        orden = OrdenCulto.objects.get()
        self.assertContains(self.client.get(reverse('iglesia:editar', args=[orden.pk])), 'Julio')
        datos.update(operador='', notas='')
        response = self.client.post(reverse('iglesia:editar', args=[orden.pk]), datos, follow=True)
        self.assertNotContains(response, 'Operador de cabina')
        self.assertNotContains(response, 'notas-finales')


class PortalPublicoTests(TestCase):
    def setUp(self):
        self.datos = {'titulo': 'Celebración', 'fecha': '2026-12-06',
                      'iglesia': 'Iglesia Central', 'secciones': json.dumps(programa())}

    def test_portada_y_ejemplo_publicos(self):
        self.assertRedirects(self.client.get('/'), '/iglesia/')
        portada = self.client.get('/iglesia/')
        self.assertContains(portada, 'Editar ejemplo')
        self.assertNotContains(portada, 'Editar ejemplo del')
        ejemplo = self.client.get('/iglesia/nueva/?modelo=ejemplo')
        self.assertContains(ejemplo, 'Salmo 95')
        self.assertContains(ejemplo, '2026-12-20')
        self.assertContains(ejemplo, 'Monte de Santidad')
        self.assertContains(ejemplo, 'San Agustin Ac. El Progreso')
        self.assertNotContains(ejemplo, 'Marroquín')
        self.assertNotContains(ejemplo, 'Hno. Julio Rodas')

    def test_lectura_publica_y_edicion_protegida(self):
        respuesta = self.client.post('/iglesia/nueva/', self.datos, follow=True)
        self.assertContains(respuesta, 'Descargar JPG')
        orden = OrdenCulto.objects.get()
        otro = Client()
        otro.post('/iglesia/crear/', {'nombre': self.datos['iglesia']})
        self.assertEqual(Iglesia.objects.filter(nombre=self.datos['iglesia']).count(), 1)
        url = f'/iglesia/{orden.pk}/'
        detalle = otro.get(url)
        self.assertContains(detalle, 'ienpg.svg')
        self.assertContains(detalle, 'Julio Rodas')
        self.assertNotContains(detalle, '>Editar<')
        self.assertContains(otro.get(f'/iglesia/comunidad/{orden.comunidad_id}/'), orden.titulo)
        self.assertEqual(otro.get(url + 'editar/').status_code, 403)
        self.assertEqual(otro.post(url + 'editar/', self.datos).status_code, 403)
        copia = otro.post(url + 'duplicar/', self.datos, follow=True)
        self.assertContains(copia, '>Editar<')
        self.assertEqual(OrdenCulto.objects.count(), 2)
        self.assertRedirects(otro.get('/iglesia/acceso/'), '/iglesia/')

    def test_paginacion_y_filtro_por_iglesia(self):
        self.client.post('/iglesia/crear/', {'nombre': 'Norte'})
        self.client.post('/iglesia/crear/', {'nombre': 'Sur'})
        norte = Iglesia.objects.get(nombre='Norte')
        sur = Iglesia.objects.get(nombre='Sur')
        for i in range(12):
            OrdenCulto.objects.create(comunidad=norte, titulo=f'Culto {i}', secciones=programa())
        self.client.post(reverse('iglesia:nueva_en', args=[sur.pk]), self.datos)
        url = reverse('iglesia:comunidad', args=[norte.pk])
        self.assertEqual(len(self.client.get(url).context['pagina']), 10)
        segunda = self.client.get(url, {'pagina': 2, 'q': 'Culto'})
        self.assertEqual(len(segunda.context['pagina']), 2)
        self.assertContains(segunda, 'q=Culto')
        self.assertNotContains(segunda, 'Celebración')
        self.assertEqual(sur.ordenes.count(), 1)

    def test_directorio_compartido(self):
        for nombre in ['Uno', 'Dos']:
            usuario = User.objects.create_user(nombre)
            usuario.groups.add(Group.objects.get(name='Iglesia'))
            self.client.force_login(usuario)
            self.client.post('/iglesia/crear/', {'nombre': nombre})
        self.assertContains(self.client.get('/iglesia/'), 'Uno')
        url = reverse('iglesia:comunidad', args=[Iglesia.objects.get(nombre='Uno').pk])
        self.assertEqual(self.client.get(url).status_code, 200)

    def test_direccion_publica_y_credito_fuera_de_la_hoja(self):
        self.client.post('/iglesia/crear/', {'nombre': self.datos['iglesia'], 'direccion': 'Zona 1'})
        iglesia = Iglesia.objects.get(nombre=self.datos['iglesia'])
        url = reverse('iglesia:direccion', args=[iglesia.pk])
        self.assertContains(Client().get('/iglesia/'), 'Zona 1')
        self.assertEqual(Client().post(url, {'direccion': 'Otra'}).status_code, 403)
        self.client.post(url, {'direccion': 'Zona 2'})
        respuesta = self.client.post('/iglesia/nueva/', self.datos, follow=True)
        hoja = respuesta.content.decode().split('<article')[1].split('</article>')[0]
        self.assertIn('Zona 2', hoja)
        self.assertNotIn('Aplicación creada', hoja)
        self.assertContains(respuesta, 'Aplicación creada')

    def test_buscar_fecha_anio_y_texto(self):
        iglesia = Iglesia.objects.create(nombre='Centro')
        url = reverse('iglesia:comunidad', args=[iglesia.pk])
        for fecha in ('2025-12-06', '2026-12-06', '2026-12-13'):
            OrdenCulto.objects.create(comunidad=iglesia, fecha=fecha, secciones=programa())
        for filtros, total in [
            ({'q': '06/12/2026'}, 1), ({'q': '2026'}, 2),
            ({'fecha': '2026-12-13'}, 1), ({'anio': '2025'}, 1),
            ({'anio': '2026', 'q': 'culto'}, 2), ({'fecha': 'invalida'}, 0),
        ]:
            with self.subTest(filtros=filtros):
                self.assertEqual(len(self.client.get(url, filtros).context['pagina']), total)

    def test_word_editable_con_direccion_y_sin_creditos(self):
        from docx import Document
        from io import BytesIO

        self.client.post('/iglesia/nueva/', {**self.datos, 'direccion': 'San Agustín, Zona 3'})
        orden = OrdenCulto.objects.get()
        self.assertEqual(orden.comunidad.direccion, 'San Agustín, Zona 3')
        for direccion in ['San Agustín, Zona 3', 'Calle 5']:
            if direccion != orden.comunidad.direccion:
                self.client.post(reverse('iglesia:editar', args=[orden.pk]),
                                 {**self.datos, 'direccion': direccion})
            respuesta = Client().get(reverse('iglesia:word', args=[orden.pk]))
            self.assertIn('.docx', respuesta['Content-Disposition'])
            archivo = Document(BytesIO(b''.join(respuesta.streaming_content)))
            self.assertIn(direccion.upper(), archivo.tables[0].cell(0, 1).text)
            self.assertEqual(len(archivo.inline_shapes), 1)
            texto = '\n'.join(p.text for p in archivo.paragraphs)
            self.assertIn('2026', texto)
            self.assertNotIn('Aplicación creada', texto)
            self.assertContains(self.client.get(reverse('iglesia:detalle', args=[orden.pk])), direccion)
        self.assertEqual(Iglesia.objects.get(nombre=self.datos['iglesia']).direccion, 'San Agustín, Zona 3')
