"""Top-level package for Vision project.

This file keeps the package importable. It defines a simple
`__version__` and exposes `default_app_config` for Django apps
that may expect it.
"""

__all__ = ["__version__"]

# Semantic version for the project — update when releasing.
__version__ = "0.0.0"

# Some Django setups expect an app's package to define
# `default_app_config`. If you have an app module that needs
# an explicit AppConfig, set it in that app's __init__.py instead.
# default_app_config = 'vision.apps.VisionConfig'

