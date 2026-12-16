import json

from django.contrib.auth.models import Group, User
from django.test import TestCase
from django.urls import reverse

from .models import OrdenCulto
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

    def test_aislamiento_inverso(self):
        self.assertRedirects(self.client.get('/iglesia/'), '/iglesia/acceso/')
        self.client.force_login(self.comercial)
        self.assertEqual(self.client.get('/iglesia/').status_code, 403)
        self.assertEqual(self.client.post('/iglesia/nueva/').status_code, 403)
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
