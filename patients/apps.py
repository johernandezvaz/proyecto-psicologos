from django.apps import AppConfig


class PatientsConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'patients'

    def ready(self):
        from patients.analysis.store import connect_signals as connect_analysis
        from patients.media import connect_signals
        connect_signals()
        connect_analysis()
