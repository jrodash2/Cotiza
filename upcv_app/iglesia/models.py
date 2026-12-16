from django.db import models
from django.utils import timezone


class OrdenCulto(models.Model):
    comunidad = models.ForeignKey('Iglesia', on_delete=models.PROTECT, related_name='ordenes')
    comite = models.CharField('Comité', max_length=200, blank=True, default='Comité de Liturgia')
    titulo = models.CharField('Título', max_length=200, default='Orden de culto')
    iglesia = models.CharField('Iglesia', max_length=250, blank=True,
                               default='Iglesia Evangélica Presbiteriana Monte de Santidad')
    direccion = models.CharField('Dirección de la iglesia', max_length=300, blank=True)

    @property
    def direccion_impresa(self):
        return self.direccion or self.comunidad.direccion

    fecha = models.DateField('Fecha', default=timezone.localdate)
    cargo = models.CharField('Función', max_length=100, blank=True, default='Celebrante')
    celebrante = models.CharField('Nombre', max_length=200, blank=True)
    operador = models.TextField('Operador de cabina de sonido', blank=True)
    secciones = models.JSONField()
    notas = models.TextField('Notas finales', blank=True)

    class Meta:
        ordering = ['-fecha', '-pk']

    def __str__(self):
        return f'{self.titulo} · {self.fecha:%d/%m/%Y}'


class Iglesia(models.Model):
    nombre = models.CharField(max_length=250)
    direccion = models.CharField("Dirección", max_length=300, blank=True)
    miembros = models.ManyToManyField('auth.User', blank=True, related_name='iglesias')
    visitante = models.UUIDField(null=True, blank=True, db_index=True, editable=False)

    class Meta:
        ordering = ['nombre', 'pk']

    def __str__(self):
        return self.nombre
