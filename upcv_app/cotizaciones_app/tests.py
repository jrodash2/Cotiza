from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Cliente, Cotizacion, CotizacionItem, ProductoServicio, Venta


class CotizacionUpdateTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username='tester', password='password')
        self.client.force_login(self.user)
        self.cliente = Cliente.objects.create(nombre='Cliente Demo')
        self.producto_a = ProductoServicio.objects.create(
            tipo=ProductoServicio.TIPO_PRODUCTO,
            nombre='Producto A',
            descripcion='Desc A',
            unidad='Unidad',
            precio_costo=Decimal('10.00'),
            precio_venta=Decimal('20.00'),
        )
        self.producto_b = ProductoServicio.objects.create(
            tipo=ProductoServicio.TIPO_PRODUCTO,
            nombre='Producto B',
            descripcion='Desc B',
            unidad='Unidad',
            precio_costo=Decimal('15.00'),
            precio_venta=Decimal('30.00'),
        )
        self.cotizacion = Cotizacion.objects.create(
            fecha_emision=timezone.now().date(),
            cliente=self.cliente,
            titulo='Titulo',
            validez_dias=15,
            observaciones='',
            garantia_texto='GARANTIA',
            estado=Cotizacion.ESTADO_BORRADOR,
        )
        self.item = CotizacionItem.objects.create(
            cotizacion=self.cotizacion,
            producto_servicio=self.producto_a,
            cantidad=Decimal('1.00'),
            precio_venta_unitario=self.producto_a.precio_venta,
            precio_costo_unitario=self.producto_a.precio_costo,
        )

    def _base_form_data(self):
        return {
            'fecha_emision': self.cotizacion.fecha_emision.isoformat(),
            'cliente': str(self.cliente.id),
            'titulo': self.cotizacion.titulo,
            'validez_dias': str(self.cotizacion.validez_dias),
            'observaciones': self.cotizacion.observaciones,
            'garantia_texto': self.cotizacion.garantia_texto,
            'estado': self.cotizacion.estado,
        }

    def test_update_existing_item_persists(self):
        url = reverse('cotizaciones:cotizacion_update', args=[self.cotizacion.pk])
        data = {
            **self._base_form_data(),
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '1',
            'items-MIN_NUM_FORMS': '0',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-id': str(self.item.id),
            'items-0-producto_servicio': str(self.producto_a.id),
            'items-0-cantidad': '2.00',
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)
        self.item.refresh_from_db()
        self.assertEqual(self.item.cantidad, Decimal('2'))
        self.assertEqual(self.item.total_linea_venta, Decimal('40.00'))

    def test_reject_decimal_quantity(self):
        url = reverse('cotizaciones:cotizacion_update', args=[self.cotizacion.pk])
        data = {
            **self._base_form_data(),
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '1',
            'items-MIN_NUM_FORMS': '0',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-id': str(self.item.id),
            'items-0-producto_servicio': str(self.producto_a.id),
            'items-0-cantidad': '1.50',
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'La cantidad debe ser un número entero.')

    def test_add_new_item_persists(self):
        url = reverse('cotizaciones:cotizacion_update', args=[self.cotizacion.pk])
        data = {
            **self._base_form_data(),
            'items-TOTAL_FORMS': '2',
            'items-INITIAL_FORMS': '1',
            'items-MIN_NUM_FORMS': '0',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-id': str(self.item.id),
            'items-0-producto_servicio': str(self.producto_a.id),
            'items-0-cantidad': '1.00',
            'items-1-id': '',
            'items-1-producto_servicio': str(self.producto_b.id),
            'items-1-cantidad': '3.00',
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(self.cotizacion.items.count(), 2)
        nuevo_item = self.cotizacion.items.order_by('-id').first()
        self.assertEqual(nuevo_item.producto_servicio_id, self.producto_b.id)

    def test_delete_item_persists(self):
        url = reverse('cotizaciones:cotizacion_update', args=[self.cotizacion.pk])
        data = {
            **self._base_form_data(),
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '1',
            'items-MIN_NUM_FORMS': '0',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-id': str(self.item.id),
            'items-0-producto_servicio': str(self.producto_a.id),
            'items-0-cantidad': '1.00',
            'items-0-DELETE': 'on',
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(CotizacionItem.objects.filter(id=self.item.id).exists())


class CotizacionCreateTests(TestCase):
    def setUp(self):
        user_model = get_user_model()
        self.user = user_model.objects.create_user(username='creator', password='password')
        self.client.force_login(self.user)
        self.cliente = Cliente.objects.create(nombre='Cliente Create')
        self.producto = ProductoServicio.objects.create(
            tipo=ProductoServicio.TIPO_PRODUCTO,
            nombre='Producto C',
            descripcion='Desc C',
            unidad='Unidad',
            precio_costo=Decimal('5.00'),
            precio_venta=Decimal('12.00'),
        )

    def test_create_cotizacion_with_item(self):
        url = reverse('cotizaciones:cotizacion_create')
        data = {
            'cliente': str(self.cliente.id),
            'titulo': 'Nueva',
            'validez_dias': '15',
            'observaciones': '',
            'garantia_texto': 'GARANTIA',
            'estado': Cotizacion.ESTADO_BORRADOR,
            'items-TOTAL_FORMS': '1',
            'items-INITIAL_FORMS': '0',
            'items-MIN_NUM_FORMS': '0',
            'items-MAX_NUM_FORMS': '1000',
            'items-0-id': '',
            'items-0-producto_servicio': str(self.producto.id),
            'items-0-cantidad': '1.00',
        }
        response = self.client.post(url, data)
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Cotizacion.objects.count(), 1)
        self.assertEqual(CotizacionItem.objects.count(), 1)
        item = CotizacionItem.objects.first()
        self.assertEqual(item.precio_venta_unitario, self.producto.precio_venta)


class CotizacionCalculoTotalesTests(TestCase):
    def setUp(self):
        self.cliente = Cliente.objects.create(nombre='Cliente Totales')

    def test_descuento_porcentaje_e_iva_activo(self):
        cotizacion = Cotizacion.objects.create(
            cliente=self.cliente,
            descuento_porcentaje=Decimal('10.00'),
            iva_activo=True,
            iva_porcentaje=Decimal('12.00'),
        )
        cotizacion.subtotal_venta = Decimal('100.00')

        self.assertEqual(cotizacion.descuento_calculado, Decimal('10.00'))
        self.assertEqual(cotizacion.base_imponible, Decimal('90.00'))
        self.assertEqual(cotizacion.iva_monto, Decimal('10.80'))
        self.assertEqual(cotizacion.total, Decimal('100.80'))

    def test_descuento_monto_superior_normaliza_base_a_cero(self):
        cotizacion = Cotizacion.objects.create(
            cliente=self.cliente,
            descuento_monto=Decimal('80.00'),
            iva_activo=True,
            iva_porcentaje=Decimal('12.00'),
        )
        cotizacion.subtotal_venta = Decimal('50.00')

        self.assertEqual(cotizacion.descuento_calculado, Decimal('50.00'))
        self.assertEqual(cotizacion.base_imponible, Decimal('0.00'))
        self.assertEqual(cotizacion.iva_monto, Decimal('0.00'))
        self.assertEqual(cotizacion.total, Decimal('0.00'))


class BusquedaPorTituloTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.usuario = get_user_model().objects.create_user(username='consulta')
        cls.cliente = Cliente.objects.create(nombre='Empresa Norte', nit='NIT-123')
        cls.cotizacion = Cotizacion.objects.create(cliente=cls.cliente, titulo='Proyecto Solar')
        cls.venta = Venta.objects.create(cliente=cls.cliente, cotizacion=cls.cotizacion)
        otra = Cotizacion.objects.create(cliente=cls.cliente, titulo='Red local')
        Venta.objects.create(cliente=cls.cliente, cotizacion=otra)

    def setUp(self):
        self.client.force_login(self.usuario)

    def test_titulo_parcial_y_correlativo(self):
        for vista, contexto, resultado in [
            ('cotizacion_list', 'cotizaciones', self.cotizacion),
            ('venta_list', 'ventas', self.venta),
        ]:
            for termino in ['  sOLa  ', self.cotizacion.correlativo]:
                with self.subTest(vista=vista, termino=termino):
                    response = self.client.get(reverse('cotizaciones:' + vista), {'q': termino})
                    self.assertEqual(list(response.context[contexto]), [resultado])
                    self.assertContains(response, 'Proyecto Solar')
                    self.assertNotContains(response, 'Red local')

    def test_titulo_respeta_filtro_de_cliente(self):
        response = self.client.get(reverse('cotizaciones:cotizacion_list'),
                                   {'q': 'solar', 'q_cliente': 'Empresa Sur'})
        self.assertFalse(response.context['cotizaciones'].exists())

    def test_busqueda_ventas_por_cliente(self):
        for parametros in [{'cliente': 'norte'}, {'q': 'NIT-123'}]:
            response = self.client.get(reverse('cotizaciones:venta_list'), parametros)
            self.assertEqual(response.context['ventas'].count(), 2)

    def test_tabla_ventas_suma_pagos_sin_consultas_por_fila(self):
        self.venta.pagos.create(monto=Decimal('3.25'), metodo_pago='EFECTIVO')
        self.venta.pagos.create(monto=Decimal('6.75'), metodo_pago='EFECTIVO')
        response = self.client.get(reverse('cotizaciones:venta_list'), {'q': 'solar'})
        venta = list(response.context['ventas'])[0]
        with self.assertNumQueries(0):
            self.assertEqual(venta.total_pagado, Decimal('10.00'))
            self.assertEqual(venta.saldo, venta.total - Decimal('10.00'))
