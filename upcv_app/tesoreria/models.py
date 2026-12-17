from io import BytesIO

from PIL import Image
from django.db import models
from django.utils import timezone


class Encabezado(models.Model):
    nombre = models.CharField('Nombre para informes y recibos', max_length=180)
    direccion = models.CharField('Dirección', max_length=240, blank=True)
    firma = models.CharField('Responsable de tesorería', max_length=160)
    cargo = models.CharField('Cargo', max_length=8, blank=True, default='',
                             choices=[('Tesorera', 'Tesorera'), ('Tesorero', 'Tesorero')])
    firma_png = models.BinaryField(null=True, blank=True)
    sello_png = models.BinaryField(null=True, blank=True)

    @property
    def sello_inclinado(self):
        """Genera una copia para presentación sin modificar el PNG original."""
        if not self.sello_png:
            return None
        with Image.open(BytesIO(self.sello_png)) as sello:
            girado = sello.convert('RGBA').rotate(25, Image.Resampling.BICUBIC, expand=True)
            salida = BytesIO()
            girado.crop(girado.getchannel('A').getbbox()).save(salida, 'PNG')
            return salida.getvalue()


class Fondo(models.Model):
    codigo = models.CharField(primary_key=True, max_length=32)
    nombre = models.CharField(max_length=100, unique=True)
    orden = models.PositiveSmallIntegerField(default=4)

    class Meta:
        ordering = ['orden', 'nombre']

    def __str__(self):
        return self.nombre

    @classmethod
    def opciones(cls):
        return cls.objects.values_list('codigo', 'nombre')


class Movimiento(models.Model):
    TIPOS = [('I', 'Ingreso'), ('E', 'Egreso'), ('D', 'Garrafones donados'), ('A', 'Saldo inicial')]
    envio = models.UUIDField(unique=True)
    apertura = models.CharField(max_length=32, unique=True, null=True)
    fecha = models.DateField(default=timezone.localdate)
    fondo = models.ForeignKey(Fondo, db_column='fondo', default='T', on_delete=models.PROTECT)
    tipo = models.CharField(max_length=1, choices=TIPOS)
    categoria = models.CharField('Categoría', max_length=100)
    persona = models.CharField('Hermano, familia o beneficiario', max_length=180, blank=True)
    detalle = models.CharField('Concepto o referencia', max_length=250, blank=True)
    medio = models.CharField('Forma de pago', max_length=1, blank=True, choices=[
        ('C', 'Efectivo'), ('B', 'Depósito'), ('T', 'Transferencia'), ('Q', 'Cheque')])
    cantidad = models.PositiveIntegerField(default=1)
    precio = models.DecimalField('Precio unitario (Q)', max_digits=14, decimal_places=2)
    autor = models.ForeignKey('auth.User', on_delete=models.PROTECT)
    creado = models.DateTimeField(auto_now_add=True)
    anulado = models.DateTimeField(null=True)
    motivo = models.CharField(max_length=250, blank=True)
    anulado_por = models.ForeignKey('auth.User', null=True, related_name='+', on_delete=models.PROTECT)

    class Meta:
        ordering = ['fecha', 'pk']
        indexes = [models.Index(fields=['fondo', 'fecha'])]

    @property
    def total(self):
        return self.cantidad * self.precio

    @property
    def admite_marcas_tesoreria(self):
        return self.tipo != 'E' and not self.anulado

    @property
    def mostrar_desglose(self):
        if self.cantidad > 1:
            return True
        categoria = self.categoria.strip().casefold()
        return self.fondo_id == 'P' and categoria.startswith(('venta', 'garraf', 'recarga'))

    @property
    def concepto_recibo(self):
        categoria = self.categoria.strip().casefold()
        if categoria in ('diezmo', 'diezmos'):
            return 'diezmo'
        if categoria in ('ofrenda especial', 'ofrendas especiales', 'ofrenda extraordinaria',
                         'ofrendas extraordinarias'):
            return 'especial'
        return 'otros'

    @property
    def folio(self):
        return f'{self.pk:06d}'


class Conciliacion(models.Model):
    mes = models.DateField(unique=True)
    efectivo = models.DecimalField('Efectivo disponible (Q)', max_digits=18, decimal_places=2)
    banco = models.DecimalField('Estado de cuenta (Q)', max_digits=18, decimal_places=2)
    autor = models.ForeignKey('auth.User', on_delete=models.PROTECT)
    actualizado = models.DateTimeField(auto_now=True)
