from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'accounts'

    def ready(self):
        from django.contrib.auth import user_logged_in
        from django.contrib.auth.models import update_last_login

        # Django guarda last_login con user.save(), y simple-history crearía una revisión del
        # psicólogo en cada inicio de sesión. Se guarda con un UPDATE directo, sin historial.
        user_logged_in.disconnect(update_last_login, dispatch_uid='update_last_login')
        user_logged_in.connect(_update_last_login_without_history, dispatch_uid='update_last_login_quiet')


def _update_last_login_without_history(sender, user, **kwargs):
    from django.utils import timezone

    user.last_login = timezone.now()
    type(user)._default_manager.filter(pk=user.pk).update(last_login=user.last_login)
