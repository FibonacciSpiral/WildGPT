from __future__ import annotations

import logging
import sys
import threading
import time
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path

from PyQt5.QtCore import QThread

from PyQt5.QtWidgets import (
    QApplication
)

from src.exception_dialog import ExceptionDialog


# --- GUI-thread bridge for showing the dialog ---------------------------------
from PyQt5.QtCore import QObject, pyqtSignal, pyqtSlot, Qt


# --- Logging setup -----------------------------------------------------------
LOG_DIR = (
    Path.home() / "Documents" / "WildGPT" / "logs"
    if sys.platform == "linux"
    else Path.cwd() / "logs"
)
LOG_FILE = LOG_DIR / "errors.log"


# --- Exception handling state/logic -----------------------------------------
class _ExceptionDebouncer:
    """Debounce and guard exception UI so you can close & continue.

    Why: Prevents dialog storms caused by the same exception firing repeatedly
    (e.g., from timers/paint events). Ensures only one dialog is visible at a time.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.last_sig: tuple[str, str] | None = None
        self.last_shown = 0.0
        self.cooldown_sec = 1.0
        self.dialog_open = False

    def should_show(self, exc_type: type[BaseException], exc_value: BaseException) -> bool:
        """Atomically reserve the single dialog slot if this exception is allowed."""
        sig = (exc_type.__name__, str(exc_value))
        with self._lock:
            now = time.monotonic()
            if self.dialog_open:
                return False
            if self.last_sig == sig and (now - self.last_shown) < self.cooldown_sec:
                return False
            self.last_sig = sig
            self.last_shown = now
            self.dialog_open = True
            return True

    def on_closed(self) -> None:
        with self._lock:
            self.dialog_open = False


class _ErrorDialogDispatcher(QObject):
    """Display exception dialogs in the GUI thread and report completion."""

    show_dialog = pyqtSignal(str, str)  # (message, details)
    dialog_finished = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.show_dialog.connect(self._on_show, Qt.QueuedConnection)

    def show_exception_dialog(self, message: str, details: str) -> str:
        """Present a resizable critical error dialog; return 'continue' or 'quit'."""
        parent = QApplication.activeWindow()
        dlg = ExceptionDialog(message, details, parent)
        dlg.adjustSize()
        dlg.exec_()
        return dlg.choice

    @pyqtSlot(str, str)
    def _on_show(self, message: str, details: str) -> None:
        try:
            choice = self.show_exception_dialog(message=message, details=details)
            if choice == "quit":
                QApplication.instance().quit()
        finally:
            self.dialog_finished.emit()


class ExceptionHandler:
    """Consolidated exception handler; construct on the GUI thread after the app."""
    def __init__(self):
        # Recursion in one thread must not suppress exceptions in another.
        self._handling_guard = threading.local()
        self._logger = logging.getLogger("app")
        self._debouncer = _ExceptionDebouncer()
        # Create both the dispatcher and its completion connection on the GUI
        # thread, rather than in whichever thread reports the first exception.
        self._dialog_dispatcher = _ErrorDialogDispatcher()
        self._dialog_dispatcher.dialog_finished.connect(self._debouncer.on_closed)

    def setup_logging(self) -> None:
        """Configure a rotating file logger.

        Why: Ensures error history persists without unbounded growth.
        """
        LOG_DIR.mkdir(parents=True, exist_ok=True)
        self._logger.setLevel(logging.INFO)

        if not any(isinstance(h, RotatingFileHandler) for h in self._logger.handlers):
            file_handler = RotatingFileHandler(
                LOG_FILE, maxBytes=1_000_000, backupCount=5, encoding="utf-8"
            )
            fmt = logging.Formatter(
                fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                datefmt="%Y-%m-%d %H:%M:%S",
            )
            file_handler.setFormatter(fmt)
            self._logger.addHandler(file_handler)

        # Console output is helpful during development.
        if not any(type(h) is logging.StreamHandler for h in self._logger.handlers):
            console = logging.StreamHandler(sys.stdout)
            console.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
            self._logger.addHandler(console)

    
    def exception_to_text(self, exc_type, exc_value, exc_tb) -> str:
        """Return a readable traceback string for the Details panel."""
        return "".join(traceback.format_exception(exc_type, exc_value, exc_tb))


    def handle_exception(self, exc_type, exc_value, exc_tb) -> None:
        """Central unhandled-exception hook: log, show dialog, optionally quit."""

        # Application creation and its main event loop belong to the entrypoint.
        self.application = QApplication.instance()
        if self.application is None:
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return

        if getattr(self._handling_guard, "active", False):
            traceback.print_exception(exc_type, exc_value, exc_tb)
            return

        self._handling_guard.active = True
        try:
            # Always print something to the console, even if logging isn't ready yet.
            traceback.print_exception(exc_type, exc_value, exc_tb)
            if not self._logger.handlers:
                h = logging.StreamHandler(sys.stdout)
                h.setFormatter(logging.Formatter("%(levelname)s: %(message)s"))
                self._logger.addHandler(h)

            details = self.exception_to_text(exc_type, exc_value, exc_tb)
            self._logger.error("Unhandled exception", exc_info=(exc_type, exc_value, exc_tb))

            # Decide debouncing BEFORE posting to the GUI thread.
            if not self._debouncer.should_show(exc_type, exc_value):
                return

            message = str(exc_value) or exc_type.__name__

            # If we're already on the GUI thread, call directly; else, emit queued.
            if QThread.currentThread() is self.application.thread():
                self._dialog_dispatcher._on_show(message, details)
            else:
                self._dialog_dispatcher.show_dialog.emit(message, details)

        finally:
            self._handling_guard.active = False
