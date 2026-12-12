"""T10: el historial de psicólogos deja de copiar el hash de la contraseña y la fecha de último acceso.

Primero vacía los valores ya guardados y después quita las columnas.
Nota PostgreSQL: los valores antiguos pueden seguir en disco hasta que el autovacuum reutilice
el espacio; para purgarlos ya, ejecuta `VACUUM FULL accounts_historicalpsychologist;`
(ver docs/SECURITY_CHECKLIST.md).
"""
from django.db import migrations


def clear_password_hashes(apps, schema_editor):
    apps.get_model('accounts', 'HistoricalPsychologist').objects.update(password='', last_login=None)


class Migration(migrations.Migration):

    dependencies = [
        ('accounts', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(clear_password_hashes, migrations.RunPython.noop),
        migrations.RemoveField(
            model_name='historicalpsychologist',
            name='last_login',
        ),
        migrations.RemoveField(
            model_name='historicalpsychologist',
            name='password',
        ),
    ]
