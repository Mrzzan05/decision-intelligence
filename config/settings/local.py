from .base import *  # noqa: F403, F401

DEBUG = True

ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

import sys  # noqa: E402

# Optional: Django Debug Toolbar (development only, opt-in via SHOW_DEBUG_TOOLBAR=True in .env).
# Kept off by default so the floating sidebar does not clutter demos or screenshots.
if "test" not in sys.argv and env.bool("SHOW_DEBUG_TOOLBAR", default=False):  # noqa: F405
    try:
        import debug_toolbar  # noqa: F401

        INSTALLED_APPS += ["debug_toolbar"]  # noqa: F405
        MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")  # noqa: F405
        INTERNAL_IPS = ["127.0.0.1"]
    except ImportError:
        pass
