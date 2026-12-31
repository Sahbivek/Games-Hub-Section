"""Safe one-time database migration & seeding helper for Render deployments."""

import logging
import os

logger = logging.getLogger(__name__)
_BOOTSTRAPPED = False


def run_render_startup_tasks():
    """Ensure pending migrations and initial Country Cup data exist on Render boot."""
    global _BOOTSTRAPPED
    if _BOOTSTRAPPED or not os.environ.get("RENDER"):
        return
    _BOOTSTRAPPED = True
    try:
        from django.core.management import call_command

        call_command("migrate", interactive=False, verbosity=0)
        from ludo_app.models import LudoProfile

        if not LudoProfile.objects.exists():
            call_command("seed_ludo", verbosity=0)
    except Exception as exc:
        logger.exception("Render startup migrate/seed failed: %s", exc)
