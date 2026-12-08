"""TXT.MAG — Texto Magnífico. Autoria invisível verificável + Raio-X de Unicode.

Órbita: @gerivanc · STRUCTURA — "Structure first. Secure code always."
"""
__version__ = "1.0.2"

from .core import MagError, Verification, embed, verify  # noqa: E402,F401
from .unicode_scan import ScanReport, canonical, sanitize, scan  # noqa: E402,F401
