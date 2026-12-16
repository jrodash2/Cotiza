from django.db import migrations


def registrar_direccion(apps, schema_editor):
    iglesias = apps.get_model('iglesia', 'Iglesia').objects.using(schema_editor.connection.alias)
    nombre = 'Iglesia Evangélica Presbiteriana Monte de Santidad'
    direccion = 'San Agustin Ac. El Progreso'
    variantes = [
        nombre, nombre.replace('é', 'e'), 'Iglesia Presbiteriana Monte de Santidad',
        'Iglesia Monte de Santidad', 'Monte de Santidad',
    ]
    for variante in variantes:
        if iglesias.filter(nombre__iexact=variante).update(direccion=direccion):
            return
    iglesias.create(nombre=nombre, direccion=direccion)


class Migration(migrations.Migration):
    dependencies = [('iglesia', '0006_ordenculto_direccion')]
    operations = [migrations.RunPython(registrar_direccion, migrations.RunPython.noop)]
