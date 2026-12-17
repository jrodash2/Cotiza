from django.db import migrations


def preparar(apps, schema_editor):
    db = schema_editor.connection.alias
    apps.get_model('auth', 'Group').objects.using(db).get_or_create(name='Tesorería')
    apps.get_model('tesoreria', 'Encabezado').objects.using(db).create(
        pk=1, nombre='Iglesia Presbiteriana Monte de Santidad',
        direccion='San Agustín Acasaguastlán, El Progreso', firma='Tesorería')


class Migration(migrations.Migration):
    dependencies = [('tesoreria', '0001_initial')]
    operations = [migrations.RunPython(preparar, migrations.RunPython.noop)]
