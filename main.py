
"""PyQt5 entrypoint with robust exception handling, GUI dialog, and file logging.

Why this structure:
- `SafeApplication.notify` catches exceptions inside Qt's event loop so the app can continue.
- `sys.excepthook` and `threading.excepthook` catch uncaught errors elsewhere.
- A modal `QMessageBox` offers Close (continue) or Quit, and shows the full traceback in Details.
- Rotating file logger writes errors to ./logs/errors.log for supportability.
- Debounce/guard ensures the dialog isn't re-opened repeatedly, so you *can* close and continue.
"""

from __future__ import annotations

import sys
import threading
import multiprocessing as mp
from src.exception_handler import ExceptionHandler
import os

from PyQt5.QtWidgets import (
    QApplication
)

os.environ.setdefault("RESOURCE_NAME", "WildGPT")


# --- GUI-thread bridge for showing the dialog ---------------------------------

from src.controller import Controller

exception_handler: ExceptionHandler | None = None

# --- Application subclass ----------------------------------------------------
class SafeApplication(QApplication):
    """QApplication that converts Qt event-handler exceptions into dialogs.

    Why: Qt swallows exceptions raised in event handlers; overriding `notify`
    ensures they are surfaced consistently.
    """

    def notify(self, receiver, event):  # type: ignore[override]
        try:
            return super().notify(receiver, event)
        except Exception:
            exc_type, exc_value, exc_tb = sys.exc_info()
            exception_handler.handle_exception(exc_type, exc_value, exc_tb)
            return True  # swallow the error to keep event loop alive

# --- Entrypoint --------------------------------------------------------------

def main(argv: list[str]) -> int:
    global exception_handler

    app = SafeApplication(argv)
    exception_handler = ExceptionHandler()
    exception_handler.setup_logging()

    # Global hooks for uncaught exceptions
    sys.excepthook = exception_handler.handle_exception

    if hasattr(threading, "excepthook"):
        def _thread_hook(args: threading.ExceptHookArgs) -> None:
            exception_handler.handle_exception(args.exc_type, args.exc_value, args.exc_traceback)
        threading.excepthook = _thread_hook

    app.controller = Controller()  # app.controller is just a placeholder for Controller to live
    return app.exec_()


if __name__ == "__main__":
    # In frozen apps, child processes re-launch the EXE.
    # These lines prevent your GUI from starting again in the child.
    if getattr(sys, "frozen", False):
        mp.freeze_support()
        mp.set_executable(sys.executable)

    # Ensure 'spawn' everywhere (safe for PyQt + frozen apps)
    try:
        mp.set_start_method("spawn", force=True)
    except RuntimeError:
        pass  # already set

    try:
        sys.exit(main(sys.argv))
    except Exception:
        if exception_handler is None:
            sys.__excepthook__(*sys.exc_info())
        else:
            exception_handler.handle_exception(*sys.exc_info())
        sys.exit(1)
