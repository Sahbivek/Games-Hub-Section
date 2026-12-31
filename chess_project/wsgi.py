import os
from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "chess_project.settings")
application = get_wsgi_application()

from chess_project.startup import run_render_startup_tasks  # noqa: E402

run_render_startup_tasks()
