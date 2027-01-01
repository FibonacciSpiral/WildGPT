from pathlib import Path
from dataclasses import dataclass
from PyQt5.QtGui import QFont, QPalette, QGuiApplication, QColor
from PyQt5.QtWidgets import QApplication
from src.resources import resource_path


# ---- Theming ----
@dataclass(frozen=True)
class Theme:
    name: str
    font_family: str
    font_size: int
    widget_padding: int
    widget_radius: int
    bg: str
    text: str
    panel: str
    border: str
    input_bg: str
    button_bg: str
    button_bg_hover: str
    button_bg_pressed: str
    button_border: str
    accent1: str
    accent2: str
    selection: str
    user_bubble_bg: str
    assistant_bubble_bg: str
    list_bg: str
    list_alternate: str
    list_border: str
    list_header: str
    list_thumb: str
    list_thumb_hover: str
    list_hover: str
    list_selected: str
    list_selected_text: str


class ThemeManager:
    DARK = Theme(
        name="Dark",
        list_bg="#1b1d24",
        list_alternate="#21242d",
        list_border="#363945",
        list_header="#343b4b",
        list_thumb="#939cab",
        list_thumb_hover="#bac2cf",
        list_hover="#2c303c",
        list_selected="#38466b",
        list_selected_text="#ffffff",
        font_family="Inter, Segoe UI, Roboto, Arial",
        font_size=QGuiApplication.font().pointSize(),
        widget_padding=10,
        widget_radius=20,
        bg="#0f1115",
        text="#eaeef2",
        panel="rgba(47, 47, 47, 0.4);",
        border="rgba(182, 182, 196, 0.25);",
        input_bg="rgba(85, 82, 82, 0.2)",
        button_bg="rgba(85, 82, 82, 0.2)",
        button_bg_hover="#252d40",
        button_bg_pressed="#191e2a",
        button_border="#2a3142",
        accent1="#3857ff",
        accent2="#3a5fff",
        selection="#2a3553",
        user_bubble_bg="rgba(78, 44, 102, 0.25);",
        assistant_bubble_bg="rgba(90, 87, 63, 0.35);",
    )

    LIGHT = Theme(
        name="Light",
        list_bg="#ffffff",
        list_alternate="#f3f5f7",
        list_border="#dfe3ea",
        list_header="#e5eaf2",
        list_thumb="#798393",
        list_thumb_hover="#566172",
        list_hover="#eef0f6",
        list_selected="#dbe4ff",
        list_selected_text="#202124",
        font_family="Inter, Segoe UI, Roboto, Arial",
        font_size=25,
        widget_padding=8,
        widget_radius=10,
        bg="#ffffff",
        text="#202124",
        panel="#f3f5f7",
        border="#dfe3ea",
        input_bg="#ffffff",
        button_bg="#f6f7fb",
        button_bg_hover="#eef0f6",
        button_bg_pressed="#e2e6ef",
        button_border="#d9deea",
        accent1="#335cff",
        accent2="#2a50f8",
        selection="#dbe4ff",
        user_bubble_bg="qlineargradient( x1:0, y1:0, x2:1, y2:1, stop:0 #9bb5ff, stop:1 #c79fff )",
        assistant_bubble_bg="qlineargradient( x1:0, y1:0, x2:1, y2:1, stop:0 #dfe3e6, stop:1 #bfc4c9 )"
    )

    @staticmethod
    def apply_palette(app: QApplication, theme: Theme) -> None:
        app.setStyle("Fusion")
        pal = app.palette()
        colors = {
            QPalette.Window: theme.bg,
            QPalette.WindowText: theme.text,
            QPalette.Base: theme.input_bg,
            QPalette.AlternateBase: theme.panel,
            QPalette.ToolTipBase: theme.panel,
            QPalette.ToolTipText: theme.text,
            QPalette.Text: theme.text,
            QPalette.Button: theme.button_bg,
            QPalette.ButtonText: theme.text,
            QPalette.BrightText: "#ffffff",
            QPalette.Highlight: theme.accent2,
            QPalette.HighlightedText: "#ffffff",
            QPalette.Link: theme.accent1,
            QPalette.LinkVisited: theme.selection,
            QPalette.Shadow: theme.border,
        }
        for role, color in colors.items():
            pal.setColor(role, QColor(color))
        app.setPalette(pal)
        app.setFont(QFont(theme.font_family, theme.font_size))

    @staticmethod
    def stylesheet(theme: Theme) -> str:
        icons = Path(__file__).resolve().with_name("icons").as_posix()
        background = resource_path("Dependencies/bg.jpg").as_posix()
        return f"""
        QWidget {{ font-family: {theme.font_family}; font-size: {theme.font_size}px; }}
        QMainWindow {{ background: {theme.bg}; color: {theme.text}; }}
        QLabel {{ color: {theme.text}; line-height: 1.5em; }}
        QTextBrowser, QSpinBox, QDoubleSpinBox, QTextEdit, QPlainTextEdit, QLineEdit {{
            background: {theme.input_bg};
            color: {theme.text};
            border: 2px solid {theme.border};
            border-radius: {theme.widget_radius}px;
            padding: {theme.widget_padding}px {theme.widget_padding}px;
        }}
        QDialog#ExceptionDialog {{
            background: {theme.bg};
            border: 1px solid {theme.border};
            border-radius: 12px;
        }}
        QDialog#ExceptionDialog[severity="critical"] {{
            border-color: #d9534f;
        }}
        QDialog#ExceptionDialog QLabel#message {{
            font-weight: 600;
            font-size: 14pt;
        }}
        QDialog#ExceptionDialog QLabel#subtitle {{
            color: gray;
            margin-top: 2px;
        }}
        QDialog#ExceptionDialog QLabel#icon {{
            margin-right: 12px;
        }}
        QDialog#ExceptionDialog QPlainTextEdit#details {{
            font-family: "Courier New", "DejaVu Sans Mono", monospace;
            border-width: 1px;
            border-radius: 8px;
            padding: 6px;
        }}
        QDialog#ExceptionDialog QDialogButtonBox QPushButton {{
            padding: 6px 12px;
            border-radius: 8px;
        }}
        QDialog#ExceptionDialog QDialogButtonBox QPushButton:default {{
            font-weight: 600;
        }}

        QComboBox {{
            background: {theme.input_bg};
            color: {theme.text};
            border: 2px solid {theme.border};
            border-radius: {theme.widget_radius}px;
            padding: {theme.widget_padding}px {theme.widget_padding}px;
            min-height: 28px;
            selection-background-color: rgba(255, 85, 0, 0.2);
        }}

        QComboBox:hover {{
            background: #111827;
        }}
        QComboBox:disabled {{
            background: #111827;
            color: #6b7280;
            border-color: #1f2937;
        }}

        /* Editable mode (when setEditable(True)) */
        QComboBox::editable {{
            background: transparent;
        }}

        /* Drop-down button & arrow */
        QComboBox::drop-down {{
            subcontrol-origin: padding;
            subcontrol-position: top right;
            width: 60px;
            border-left: 1px solid #374151;
        }}
        QComboBox::down-arrow {{
            image: url("star2.png");
            width: 60px;
            height: 60px;
        }}

        /* Exact class selectors exclude custom lists such as ChatScrollArea. */
        QComboBox QAbstractItemView, .QListView, .QListWidget,
        QTableWidget#modelTable {{
            background-color: {theme.list_bg};
            alternate-background-color: {theme.list_alternate};
            color: {theme.text};
            border: 1px solid {theme.list_border};
            border-radius: 10px;
            padding: 4px;
            selection-background-color: {theme.list_selected};
            selection-color: {theme.list_selected_text};
            outline: none;
        }}
        QComboBox QAbstractItemView::item, .QListView::item, .QListWidget::item {{
            min-height: 28px;
            padding: 4px 10px;
            border-radius: 6px;
        }}
        QComboBox QAbstractItemView::item:hover, .QListView::item:hover, .QListWidget::item:hover,
        QTableWidget#modelTable::item:hover {{
            background-color: {theme.list_hover};
        }}
        QComboBox QAbstractItemView::item:selected, .QListView::item:selected, .QListWidget::item:selected,
        QTableWidget#modelTable::item:selected {{
            background-color: {theme.list_selected};
            color: {theme.list_selected_text};
        }}

        QDialog#modelPicker {{ background: {theme.bg}; }}
        #modelPicker QWidget {{ font-size: 24px; }}
        #modelPicker QCheckBox {{
            color: {theme.text};
            spacing: 7px;
        }}
        #modelPicker QCheckBox::indicator {{
            width: 14px;
            height: 14px;
            border: 1px solid {theme.list_thumb};
            border-radius: 3px;
            background: {theme.list_bg};
        }}
        #modelPicker QCheckBox::indicator:hover,
        #modelPicker QCheckBox::indicator:focus {{
            border-color: {theme.accent2};
            background: {theme.list_hover};
        }}
        #modelPicker QCheckBox::indicator:checked {{
            background: {theme.accent1};
            border-color: {theme.accent1};
            image: url("{icons}/check.svg");
        }}
        #modelPicker QLineEdit, #modelPicker QComboBox, #modelPicker QSpinBox {{
            background: {theme.list_bg};
            border: 1px solid {theme.list_border};
            border-radius: 5px;
            min-height: 20px;
            padding: 4px 8px;
        }}
        #modelPicker QSpinBox QLineEdit {{
            border: none;
            padding: 0;
            background: transparent;
        }}
        #modelPicker QSpinBox::up-button, #modelPicker QSpinBox::down-button {{
            width: 18px;
            border: none;
        }}
        #modelPicker QSpinBox::up-arrow {{ image: url("{icons}/up.svg"); }}
        #modelPicker QSpinBox::down-arrow {{ image: url("{icons}/down.svg"); }}
        #modelPicker QComboBox {{ padding-right: 26px; }}
        #modelPicker QComboBox::drop-down {{ width: 24px; border: none; }}
        #modelPicker QComboBox::down-arrow {{
            image: url("{icons}/down.svg");
            width: 12px;
            height: 12px;
        }}
        #modelPicker QLineEdit:focus, #modelPicker QComboBox:focus,
        #modelPicker QSpinBox:focus {{ border-color: {theme.accent2}; }}
        #modelPicker QPushButton {{
            border-radius: 5px;
            padding: 6px 12px;
            min-width: 64px;
        }}
        #modelPicker QPushButton#selectModel:enabled {{
            background: {theme.accent1};
            color: white;
        }}
        #modelPicker QLabel#priceNote {{ font-size: 20px; }}
        QTableWidget#modelTable {{
            gridline-color: {theme.list_border};
            border-radius: 4px;
            padding: 0;
        }}
        QTableWidget#modelTable::item {{ padding: 0 7px; }}
        QTableWidget#modelTable QTableCornerButton::section {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0.49 {theme.list_alternate}, stop:0.5 {theme.list_thumb});
            border: 1px solid {theme.list_border};
        }}
        QTableWidget#modelTable QTableCornerButton::section:hover {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0.49 {theme.list_alternate}, stop:0.5 {theme.accent1});
            border: 1px solid {theme.list_border};
        }}
        QTableWidget#modelTable QScrollBar:vertical {{
            background: {theme.list_bg};
            width: 14px;
            margin: 0;
            border: none;
        }}
        QTableWidget#modelTable QScrollBar::handle:vertical {{
            background: {theme.list_thumb};
            min-height: 32px;
            margin: 2px;
            border-radius: 5px;
        }}
        QTableWidget#modelTable QScrollBar::handle:vertical:hover {{
            background: {theme.list_thumb_hover};
        }}
        QTableWidget#modelTable QScrollBar::add-line:vertical,
        QTableWidget#modelTable QScrollBar::sub-line:vertical {{
            height: 0;
        }}
        QTableWidget#modelTable QScrollBar::add-page:vertical,
        QTableWidget#modelTable QScrollBar::sub-page:vertical {{
            background: transparent;
        }}
        QTableWidget#modelTable QHeaderView,
        QTableWidget#modelTable QHeaderView::section {{
            background-color: {theme.list_header};
        }}
        QTableWidget#modelTable QHeaderView::section {{
            color: {theme.text};
            border: none;
            border-bottom: 1px solid {theme.list_border};
            border-right: 1px solid {theme.list_border};
            padding: 5px 7px;
            font-weight: 600;
        }}
        QTableWidget#modelTable QHeaderView::section:vertical {{
            background: {theme.list_alternate};
            font-weight: normal;
            padding: 2px 6px;
        }}

        QPushButton {{
            background: {theme.button_bg};
            color: {theme.text};
            border: 1px solid {theme.button_border};
            border-radius: {theme.widget_radius}px;
            padding: {theme.widget_padding}px {theme.widget_padding}px;
        }}
        QToolButton {{
            background: {theme.button_bg};
            color: {theme.text};
            border: 1px solid {theme.button_border};
            border-radius: 6px;
            padding: {theme.widget_padding}px {theme.widget_padding}px;
        }}

        QPushButton:hover, QToolButton:hover {{
            background: {theme.button_bg_hover};
        }}

        QPushButton:pressed, QToolButton:pressed {{
            background: {theme.button_bg_pressed};
        }}
        QPushButton:disabled {{ color: #8b93a6; }}

        /* User bubble: ChatGPT style */
        #ai_bubble[variant="user"] {{
            background: {theme.user_bubble_bg};
            color: {theme.text};
            border-radius: 30px;
            border: 1px solid {theme.border};
        }}
        /* Assistant bubble: ChatGPT style */
        #ai_bubble[variant="assistant"] {{
            background: {theme.assistant_bubble_bg};
            color: {theme.text};
            border-radius: 50px;
            border: 1px solid {theme.border};
        }}

        QTextBrowser#ai_bubble {{
            background: rgba(85, 82, 82, 0.7);
            font-family: Inter, Segoe UI, Roboto, Arial;
            font-size: {theme.font_size}px;
            color: #eaeef2;
        }}    

        QWidget#inputPane {{
            background: {theme.panel};
            border-top: 2px solid rgba(255, 255, 255, 0.2);
            padding: 8px;
        }}
        
        #chatScroll QScrollBar:vertical {{
            border: none;
            background: #2e2e2e;   /* scrollbar track */
            margin: 12px 0px 12px 0px;  /* top right bottom left */
        }}
        
        #chatScroll QScrollBar::handle:vertical {{
            background: #5c5c5c;   /* handle (thumb) */
            min-height: 20px;
            border-radius: 6px;
        }}
        
        #chatScroll QScrollBar::handle:vertical:hover {{
            background: #808080;   /* hover color */
        }}
        
        #chatScroll QScrollBar::sub-line:vertical {{
            height: 12px;                 /* reserve space at top */
            background: #5c5c5c;       /* no visible button */
            subcontrol-origin: margin;
            subcontrol-position: top;
        }}
        
        #chatScroll QScrollBar::add-line:vertical {{
            height: 12px;                 /* reserve space at bottom */
            background: #5c5c5c;
            subcontrol-origin: margin;
            subcontrol-position: bottom;
        }}
        #ai_bubble QScrollBar:vertical {{
            width: 0px;
            margin: 0;
            background: transparent;
        }}
        #ai_bubble QScrollBar:horizontal {{
            height: 0px;
            margin: 0;
            background: transparent;
        }}

        QWidget#central {{ 
        border-image: url("{background}") 0 0 0 0 stretch stretch;
        }}

        QWidget#chatScroll {{ background: Transparent; }}       

        """