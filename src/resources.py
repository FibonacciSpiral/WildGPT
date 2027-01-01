import sys
from pathlib import Path


def resource_path(relative_path: str) -> Path:
    """Return a project resource path in development or a frozen bundle."""
    bundle_dir = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return bundle_dir / relative_path
