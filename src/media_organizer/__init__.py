"""Media Organizer — sort a download queue into a clean Movies / TV / Anime / JAV library.

Public API::

    from media_organizer import MediaOrganizer, MediaFile, Config
"""
from .models import MediaFile
from .config import Config, load_config
from .organizer import MediaOrganizer, main

__version__ = "2.0.0"
__all__ = ["MediaOrganizer", "MediaFile", "Config", "load_config", "main", "__version__"]
