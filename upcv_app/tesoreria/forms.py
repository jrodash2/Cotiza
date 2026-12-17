from django import forms

from .models import Conciliacion, Encabezado, Fondo, Movimiento


class Formulario(forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for campo in self.visible_fields():
            campo.field.widget.attrs['class'] = 'form-control'


class Registro(Formulario):
    class Meta:
        model = Movimiento
        fields = ['envio', 'fecha', 'fondo', 'tipo', 'categoria', 'persona', 'detalle',
                  'medio', 'cantidad', 'precio']
        widgets = {
            'envio': forms.HiddenInput(),
            'fecha': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'categoria': forms.TextInput(attrs={'list': 'categorias'}),
            'persona': forms.TextInput(attrs={'list': 'personas'}),
            'cantidad': forms.NumberInput(attrs={'min': 1}),
            'precio': forms.NumberInput(attrs={'min': 0, 'step': '0.01'}),
        }

    def clean(self):
        datos = super().clean()
        tipo = datos.get('tipo')
        if datos.get('cantidad') == 0:
            self.add_error('cantidad', 'Ingresa al menos una unidad.')
        if tipo == 'D':
            if getattr(datos.get('fondo'), 'pk', None) != 'P' or datos.get('precio') != 0:
                raise forms.ValidationError('Registra los garrafones en Purificadora con precio cero.')
        elif tipo == 'A' and datos.get('precio', 0) < 0:
            self.add_error('precio', 'Ingresa un saldo de cero o más.')
        elif tipo != 'A' and datos.get('precio', 0) <= 0:
            self.add_error('precio', 'El importe debe ser positivo.')
        if tipo in ('I', 'E') and not datos.get('medio'):
            self.add_error('medio', 'Elige una forma de pago.')
        if tipo in ('A', 'D'):
            datos['medio'] = ''
        if tipo == 'A' and datos.get('cantidad') != 1:
            self.add_error('cantidad', 'El saldo inicial se registra como una unidad.')
        return datos


class Arqueo(Formulario):
    class Meta:
        model = Conciliacion
        fields = ['efectivo', 'banco']

    def clean_efectivo(self):
        valor = self.cleaned_data['efectivo']
        if valor < 0:
            raise forms.ValidationError('El efectivo no puede ser negativo.')
        return valor


class Datos(Formulario):
    class Meta:
        model = Encabezado
        fields = ['nombre', 'direccion', 'firma']


class SaldosIniciales(forms.Form):
    mes = forms.DateField(label='Mes de inicio', input_formats=['%Y-%m'],
                          widget=forms.DateInput(format='%Y-%m', attrs={'type': 'month', 'class': 'form-control'}))

    def __init__(self, *args, registrados, **kwargs):
        super().__init__(*args, **kwargs)
        for clave, nombre in Fondo.opciones():
            if clave not in registrados:
                self.fields[clave] = forms.DecimalField(
                    label=nombre + ' (Q)', max_digits=14, decimal_places=2, min_value=0,
                    required=False, widget=forms.NumberInput(attrs={'class': 'form-control', 'placeholder': '0.00'}))

    def clean(self):
        datos = super().clean()
        if self.errors:
            return datos
        if not any(datos.get(clave) is not None for clave, _ in Fondo.opciones()):
            raise forms.ValidationError('Ingresa al menos un saldo pendiente.')
        anteriores = Movimiento.objects.filter(anulado=None, fecha__lt=datos['mes']).values_list('fondo', flat=True)
        for clave in set(anteriores):
            if datos.get(clave) is not None:
                self.add_error(clave, 'Ya hay movimientos anteriores. Selecciona el mes de inicio del fondo.')
        return datos


class NuevoFondo(Formulario):
    class Meta:
        model = Fondo
        fields = ['nombre']

    def clean_nombre(self):
        nombre = ' '.join(self.cleaned_data['nombre'].split())
        if Fondo.objects.filter(nombre__iexact=nombre).exists():
            raise forms.ValidationError('Ya existe un fondo con este nombre.')
        return nombre


class Lote(forms.Form):
    desde = forms.DateField(input_formats=['%Y-%m-%d'])
    hasta = forms.DateField(input_formats=['%Y-%m-%d'])
    clase = forms.ChoiceField(choices=[('recibos', 'Recibos'), ('comprobantes', 'Comprobantes')])
    formato = forms.ChoiceField(choices=[('4', 'Carta horizontal'), ('1', 'Cuarto de carta')])

    def clean(self):
        datos = super().clean()
        if not self.errors and datos['desde'] > datos['hasta']:
            raise forms.ValidationError('La fecha inicial debe ser anterior o igual a la final.')
        return datos
