from django.apps import AppConfig


class SenderConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "sender"

    def ready(self):
        import sys

        # Skip during migrate / makemigrations / test collection boot.
        if any(arg in {"makemigrations", "migrate", "test"} for arg in sys.argv):
            return

        # Defer DB access until after app init (avoids Django RuntimeWarning).
        def reset_orphaned_runs(**_kwargs):
            try:
                from django.core.signals import request_started
                from django.db.utils import OperationalError, ProgrammingError
                from django.utils import timezone

                from .models import SimulationRun

                request_started.disconnect(
                    reset_orphaned_runs, dispatch_uid="sender_reset_sims_once"
                )
                SimulationRun.objects.filter(
                    status=SimulationRun.Status.RUNNING
                ).update(
                    status=SimulationRun.Status.STOPPED,
                    stopped_at=timezone.now(),
                    last_error="Stopped because the application restarted.",
                )
            except (OperationalError, ProgrammingError, ImportError):
                pass

        from django.core.signals import request_started

        request_started.connect(
            reset_orphaned_runs,
            dispatch_uid="sender_reset_sims_once",
            weak=False,
        )
