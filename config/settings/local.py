from .base import *  # noqa: F403, F401

DEBUG = True

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

import sys  # noqa: E402

# Optional: Django Debug Toolbar (development only).
#  - not installed while running the tests (it must not be active during `manage.py test`)
#  - SHOW_DEBUG_TOOLBAR=False in .env hides it completely (e.g. for clean screenshots)
if "test" not in sys.argv and env.bool("SHOW_DEBUG_TOOLBAR", default=True):  # noqa: F405
    try:
        import debug_toolbar  # noqa: F401

        INSTALLED_APPS += ["debug_toolbar"]  # noqa: F405
        MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")  # noqa: F405
        INTERNAL_IPS = ["127.0.0.1"]
    except ImportError:
        pass
