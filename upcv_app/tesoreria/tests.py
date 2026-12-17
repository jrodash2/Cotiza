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
        resumen = self.client.get(self.url + 'informe/' + self.fecha + '&fondo=P')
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
        self.assertContains(informe, 'Diferencia Q 8.00')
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
