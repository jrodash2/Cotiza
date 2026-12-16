from django import forms

from .models import OrdenCulto


class OrdenForm(forms.ModelForm):
    class Meta:
        model = OrdenCulto
        fields = ['titulo', 'fecha', 'iglesia', 'direccion', 'comite', 'cargo', 'celebrante', 'operador', 'notas', 'secciones']
        widgets = {
            'fecha': forms.DateInput(format='%Y-%m-%d', attrs={'type': 'date'}),
            'operador': forms.Textarea(attrs={'rows': 1}),
            'notas': forms.Textarea(attrs={'rows': 2}),
            'secciones': forms.HiddenInput(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.visible_fields():
            field.field.widget.attrs['class'] = 'form-control'

    def clean_secciones(self):
        secciones = self.cleaned_data['secciones']
        if not isinstance(secciones, list):
            raise forms.ValidationError('Revisa el formato de las secciones.')
        for seccion in secciones:
            if (not isinstance(seccion, dict) or not isinstance(seccion.get('titulo'), str)
                    or not isinstance(seccion.get('actos'), list)):
                raise forms.ValidationError('Revisa los títulos y actividades.')
            for acto in seccion['actos']:
                if not isinstance(acto, dict) or not all(
                    isinstance(acto.get(campo), str) for campo in ('nombre', 'detalle', 'nota')
                ):
                    raise forms.ValidationError('Revisa los datos de las actividades.')
        return secciones
