from django import forms

from .models import Conciliacion, Encabezado, Movimiento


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
            if datos.get('fondo') != 'P' or datos.get('precio') != 0:
                raise forms.ValidationError('Registra los garrafones en Purificadora con precio cero.')
        elif datos.get('precio', 0) <= 0:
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
