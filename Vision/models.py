# Compatibility shim
# Some scripts may attempt to import `vision.models`. The real app models
# live in the `home` app (home/models.py). To avoid ModuleNotFoundError
# for older imports, re-export the home models here.
from home.models import *

# Optionally define __all__ if you want to control what gets imported
# when doing `from vision.models import *`.
try:
    __all__ = home_models_all  # if home.models sets this
except Exception:
    __all__ = []
