from django.db import migrations


def crear_grupo(apps, schema_editor):
    grupos = apps.get_model('auth', 'Group').objects.using(schema_editor.connection.alias)
    if not grupos.filter(name__iexact='Iglesia').exists():
        grupos.create(name='Iglesia')


class Migration(migrations.Migration):
    dependencies = [('iglesia', '0001_initial'), ('auth', '0012_alter_user_first_name_max_length')]
    operations = [migrations.RunPython(crear_grupo, migrations.RunPython.noop)]
