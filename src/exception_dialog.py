from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QApplication, QDialog, QDialogButtonBox, QLabel, QPlainTextEdit,
    QStyle, QHBoxLayout, QVBoxLayout, QSizePolicy
)
from src.resources import resource_path


class ExceptionDialog(QDialog):
    def __init__(self, message: str, details: str, parent=None):
        super().__init__(parent)
        self.setWindowFlags(
            Qt.Window
            | Qt.WindowTitleHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinMaxButtonsHint
            | Qt.WindowCloseButtonHint
        )
        self._choice = "continue"
        self.setWindowTitle("Unexpected Error")
        self.setWindowModality(Qt.ApplicationModal)
        # Make it clearly resizable
        self.setSizeGripEnabled(True)
        self.setMinimumSize(520, 360)
        self.setWindowIcon(QIcon(str(resource_path("Dependencies/wildAI.png"))))
        self.setWindowFlags(
            self.windowFlags()
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinimizeButtonHint
            | Qt.WindowMaximizeButtonHint
        )

        # --- Header: icon + message ---
        icon = self.style().standardIcon(QStyle.SP_MessageBoxCritical)
        icon_lbl = QLabel()
        icon_lbl.setPixmap(icon.pixmap(40, 40))
        icon_lbl.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)

        msg_lbl = QLabel(message or "Unexpected Error")
        msg_lbl.setWordWrap(True)

        sub_lbl = QLabel("Close to continue using the app, or Quit to exit.")
        sub_lbl.setWordWrap(True)

        header_text = QVBoxLayout()
        header_text.addWidget(msg_lbl)
        header_text.addWidget(sub_lbl)

        header = QHBoxLayout()
        header.addWidget(icon_lbl)
        header.addLayout(header_text)
        header.addStretch(1)

        # --- Details area (expandable, scrollable) ---
        details_edit = QPlainTextEdit(details or "")
        details_edit.setReadOnly(True)
        details_edit.setLineWrapMode(QPlainTextEdit.NoWrap)

        # --- Buttons ---
        buttons = QDialogButtonBox()
        close_btn = buttons.addButton("Close", QDialogButtonBox.AcceptRole)
        quit_btn = buttons.addButton("Quit", QDialogButtonBox.DestructiveRole)
        copy_btn = buttons.addButton("Copy details", QDialogButtonBox.ActionRole)

        close_btn.clicked.connect(self.accept)
        def _quit():
            self._choice = "quit"
            self.accept()
        quit_btn.clicked.connect(_quit)

        def _copy():
            QApplication.clipboard().setText(details_edit.toPlainText())
        copy_btn.clicked.connect(_copy)

        # --- Layout ---
        root = QVBoxLayout(self)
        root.addLayout(header)
        root.addWidget(details_edit)
        root.addWidget(buttons)

        # Default focus & button
        close_btn.setDefault(True)

        self.setObjectName("ExceptionDialog")
        msg_lbl.setObjectName("message")
        sub_lbl.setObjectName("subtitle")
        icon_lbl.setObjectName("icon")
        details_edit.setObjectName("details")

    def sizeHint(self) -> QSize:
        return super().sizeHint().expandedTo(QSize(900, 600))

    @property
    def choice(self) -> str:
        return self._choice
