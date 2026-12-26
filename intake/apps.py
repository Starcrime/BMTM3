import os, sys
from django.apps import AppConfig


class IntakeConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "intake"

    def ready(self):
        # Hanya saat `runserver` (di proses yang melayani), tidak saat migrate/test.
        # Di server produksi (gunicorn) aktifkan dengan AUTOSYNC_FORCE=1.
        serving = "runserver" in sys.argv and (os.environ.get("RUN_MAIN") == "true" or "--noreload" in sys.argv)
        if serving or os.environ.get("AUTOSYNC_FORCE") == "1":
            from . import autosync
            autosync.start()
