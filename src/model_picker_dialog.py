"""Search the Featherless model catalog in a standalone PyQt5 dialog."""
from __future__ import annotations

import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from dataclasses import dataclass
from typing import Optional

from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (
    QAbstractButton, QAbstractItemView, QCheckBox, QDialog, QDialogButtonBox,
    QGridLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QSpinBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)


@dataclass(frozen=True)
class ChatModel:
    id: str
    context: Optional[int]
    tools: bool
    vision: bool
    reasoning: bool
    fields: dict[str, object]


def _flatten_fields(record, prefix=""):
    """Keep one row per model; nested objects become dotted column names."""
    for key, value in record.items():
        path = prefix + key.replace(".", r"\.")
        if isinstance(value, dict) and value:
            yield from _flatten_fields(value, path + ".")
        else:
            if isinstance(value, (list, dict)):
                value = json.dumps(value, ensure_ascii=False)
            yield path, value


def _sort_key(value):
    # JSON prices may be decimal strings; mixed-type fields still need a total order.
    if isinstance(value, bool):
        return (0, value)
    try:
        number = float(value)
        if math.isfinite(number):
            return (1, number)
    except (ValueError, TypeError, OverflowError):
        pass
    return (2, str(value).casefold())


def _cell_text(value, fmt):
    if value is None:
        return "—"
    if isinstance(value, bool):
        return "true" if value else "false"
    return fmt.format(value)


def _number(value) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


_SIZE_COLUMN = "Est. parameters (B)"


def _parameter_billions(model_class) -> Optional[float]:
    """Read the class size, not a version number or an MoE active count."""
    if not isinstance(model_class, str):
        return None
    match = re.search(
        r"(?:^|[-_])e?(\d+(?:\.\d+)?)([mbt])(\d*)(?:a\d+b)?(?=$|[-_])",
        model_class, re.IGNORECASE,
    )
    if not match:
        return None
    number, unit, fraction = match.groups()
    if fraction:  # Featherless writes 10.7 billion as 10b7.
        number += "." + fraction
    size = _number(number)
    if size is None:
        return None
    return size * {"m": 0.001, "b": 1, "t": 1000}[unit.lower()]


def _parse_featherless_catalog(payload: dict) -> list[ChatModel]:
    """Parse the Featherless AI model catalogue."""
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Unexpected model catalog response.")

    models = {}

    for entry in payload["data"]:
        if not isinstance(entry, dict):
            continue

        model_id = entry.get("id")
        if not isinstance(model_id, str) or not model_id.strip():
            continue

        features = entry.get("features")
        features = features if isinstance(features, dict) else {}

        context = _number(entry.get("context_length"))
        vision = features.get("image_input") is True
        reasoning = features.get("reasoning") is True

        fields = dict(_flatten_fields(entry))
        if "model_class" in fields:
            fields[_SIZE_COLUMN] = _parameter_billions(fields["model_class"])
        models[model_id] = ChatModel(
            model_id,
            int(context) if context is not None else None,
            features.get("tool_use") is True,
            vision,
            reasoning,
            fields,
        )

    return sorted(models.values(), key=lambda model: model.id.casefold())


def _search_pattern(query: str, case_sensitive: bool, whole_word: bool,
                    wildcards: bool) -> re.Pattern:
    """Treat all input literally except '*' when wildcard mode is enabled."""
    if wildcards:
        pattern = ".*".join(re.escape(part) for part in query.split("*"))
    else:
        pattern = re.escape(query)
    if whole_word and query:
        pattern = r"(?<!\w)(?:" + pattern + r")(?!\w)"
    return re.compile(pattern, 0 if case_sensitive else re.IGNORECASE)


class ModelPickerDialog(QDialog):
    """
    Usage:
        dialog = ModelPickerDialog(self, current_model=model_id)
        if dialog.exec_() == QDialog.Accepted:
            model_id = dialog.get_selected()

    """

    # Fetch active deployments in one snapshot to avoid changes between pages.
    CATALOG_URL = "https://api.featherless.ai/v1/models?all=true&status=active"
    CACHE_SECONDS = 60 * 60
    _cache: Optional[tuple[float, list[ChatModel], Optional[int]]] = None

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        current_model: Optional[str] = None,
    ):
        super().__init__(parent)
        self.setObjectName("modelPicker")
        self.setWindowFlags(
            Qt.Window
            | Qt.WindowTitleHint
            | Qt.WindowSystemMenuHint
            | Qt.WindowMinMaxButtonsHint
            | Qt.WindowCloseButtonHint
        )
        self.setWindowTitle("Select a model")
        self.resize(960, 600)
        self.setMinimumSize(700, 420)

        self._current_model = current_model
        self._selected_model: Optional[str] = None
        self._models: list[ChatModel] = []
        self._sort_column = 0
        self._descending = False
        self._load_error = ""
        self._download = None
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._poll = QTimer(self)
        self._poll.setInterval(100)
        self._poll.timeout.connect(self._check_download)

        self._build_ui()
        self.search_edit.setFocus()

        cached = self._cache
        self._reported_total = cached[2] if cached else None
        self._set_models(cached[1] if cached else [])
        if cached is None or time.monotonic() - cached[0] >= self.CACHE_SECONDS:
            self.refresh_catalog()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)

        filters = QGridLayout()
        filters.setHorizontalSpacing(10)
        filters.setVerticalSpacing(8)

        self.search_edit = QLineEdit(self)
        self.search_edit.setPlaceholderText("Search models (e.g. llama, Qwen*, *abliterated*)")
        self.search_edit.setClearButtonEnabled(True)
        self.refresh_btn = QPushButton("Refresh", self)
        filters.addWidget(QLabel("Search:", self), 0, 0)
        filters.addWidget(self.search_edit, 0, 1, 1, 5)
        filters.addWidget(self.refresh_btn, 0, 6)

        self.match_case = QCheckBox("Match case", self)
        self.whole_word = QCheckBox("Match whole word", self)
        self.wildcards = QCheckBox("Wildcards (*)", self)
        self.wildcards.setChecked(True)

        filters.addWidget(self.match_case, 1, 1)
        filters.addWidget(self.whole_word, 1, 2)
        filters.addWidget(self.wildcards, 1, 3)

        self.context_spin = QSpinBox(self)
        self.context_spin.setRange(0, 2_147_483_647)
        self.context_spin.setSingleStep(8192)
        self.context_spin.setSpecialValueText("Any")
        filters.addWidget(QLabel("Min. context:", self), 2, 0)
        filters.addWidget(self.context_spin, 2, 1, 1, 2)

        self.vision_check = QCheckBox("Vision", self)
        self.reasoning_check = QCheckBox("Reasoning", self)
        self.tools_check = QCheckBox("Tool calling", self)
        self.reset_btn = QPushButton("Reset filters", self)
        filters.addWidget(QLabel("Capabilities:", self), 3, 0)
        filters.addWidget(self.vision_check, 3, 1)
        filters.addWidget(self.reasoning_check, 3, 2)
        filters.addWidget(self.tools_check, 3, 3)
        filters.addWidget(self.reset_btn, 3, 6)
        layout.addLayout(filters)

        self.status_label = QLabel(self)
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        self._columns = []
        self.table = QTableWidget(0, 0, self)
        self.table.setObjectName("modelTable")
        # Qt can cache child styles before the table has its selector name.
        for widget in (self.table.horizontalHeader(), self.table.verticalHeader(),
                       self.table.verticalScrollBar(), *self.table.findChildren(QAbstractButton)):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self.table.setShowGrid(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        rows = self.table.verticalHeader()
        rows.setDefaultSectionSize(26)
        rows.setSectionResizeMode(QHeaderView.Interactive)
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.Interactive)
        header.setSectionsClickable(True)
        header.setHighlightSections(False)
        header.sectionClicked.connect(self._sort_by_column)
        layout.addWidget(self.table, 1)

        self.note = QLabel(self)
        self.note.setObjectName("priceNote")
        self.note.setWordWrap(True)
        layout.addWidget(self.note)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        self.select_btn = self.buttons.button(QDialogButtonBox.Ok)
        self.select_btn.setObjectName("selectModel")
        self.select_btn.style().unpolish(self.select_btn)
        self.select_btn.style().polish(self.select_btn)
        self.select_btn.setText("Select")
        self.select_btn.setEnabled(False)
        self.select_btn.setAutoDefault(False)
        self.select_btn.setDefault(False)
        self.refresh_btn.setAutoDefault(False)
        self.reset_btn.setAutoDefault(False)
        layout.addWidget(self.buttons)

        self.refresh_btn.clicked.connect(self.refresh_catalog)
        self.reset_btn.clicked.connect(self._reset_filters)
        self.search_edit.textChanged.connect(self._apply_filters)
        for check in (self.match_case, self.whole_word, self.wildcards,
                      self.vision_check, self.reasoning_check, self.tools_check):
            check.toggled.connect(self._apply_filters)
        self.context_spin.valueChanged.connect(self._apply_filters)
        self.table.itemSelectionChanged.connect(self._update_selection)
        self.table.cellDoubleClicked.connect(lambda _row, _column: self.accept())
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

    @classmethod
    def _download_catalog(cls):
        url = cls.CATALOG_URL
        headers = {"Accept": "application/json"}
        with urlopen(Request(url, headers=headers), timeout=20) as response:
            payload = json.load(response)
        models = _parse_featherless_catalog(payload)
        total = _number(payload.get("total"))
        return models, int(total) if total is not None else None

    def _check_download(self) -> None:
        if self._download is None or not self._download.done():
            return
        future = self._download
        self._download = None
        self._poll.stop()
        self.refresh_btn.setEnabled(True)
        try:
            models, self._reported_total = future.result()
            if self._reported_total is None or len(models) >= self._reported_total:
                type(self)._cache = (time.monotonic(), models, self._reported_total)
            self._set_models(models)
        except Exception as error:
            self._load_error = f"Catalog refresh failed: {error}"
            self._apply_filters()

    def refresh_catalog(self) -> None:
        if self._download is not None:
            return
        self._load_error = ""
        self.refresh_btn.setEnabled(False)
        self._download = self._executor.submit(self._download_catalog)
        self._poll.start()
        self.status_label.setText("Loading model catalog from Featherless AI…")

    def _configure_columns(self):
        # Discover optional fields across the entire catalog, not just filtered rows.
        formats = {"id": "{}"}
        for model in self._models:
            for key in model.fields:
                formats.setdefault(key, "{}")
                if key == "model_class":
                    formats[_SIZE_COLUMN] = "{:g}"

        columns = list(formats)
        if columns == self._columns:
            return
        self._columns = columns
        self._formats = list(formats.values())
        self._sort_column = 0
        self._descending = False
        table = self.table
        table.setRowCount(0)
        table.setColumnCount(len(columns))
        table.setHorizontalHeaderLabels(columns)
        # Header size is only available once the catalog has supplied columns.
        table.verticalHeader().setFixedWidth(table.horizontalHeader().sizeHint().height())
        table.setColumnWidth(0, 400)
        for column in range(1, len(columns)):
            table.resizeColumnToContents(column)
            table.setColumnWidth(column, max(120, table.columnWidth(column) + 20))
        table.horizontalScrollBar().setValue(0)
        self.note.setText(
            "Featherless fields are shown as returned. "
            "Not all listed models support chat."
        )

    def _set_models(self, models: list[ChatModel]) -> None:
        previous = self._highlighted_model()
        self._models = models
        self._configure_columns()
        self._apply_filters(previous=previous)

    def _reset_filters(self) -> None:
        self.search_edit.clear()
        self.match_case.setChecked(False)
        self.whole_word.setChecked(False)
        self.wildcards.setChecked(True)
        self.context_spin.setValue(0)
        self.vision_check.setChecked(False)
        self.reasoning_check.setChecked(False)
        self.tools_check.setChecked(False)
        self._sort_column = 0
        self._descending = False
        self._apply_filters()

    def _sort_by_column(self, column: int) -> None:
        self._descending = column == self._sort_column and not self._descending
        self._sort_column = column
        # Reselecting the model after sorting can scroll it into view on both axes.
        vertical = self.table.verticalScrollBar()
        horizontal = self.table.horizontalScrollBar()
        top, left = vertical.value(), horizontal.value()
        self._apply_filters()
        vertical.setValue(top)
        horizontal.setValue(left)

    def _apply_filters(self, *_args, previous=None) -> None:
        previous = previous or self._highlighted_model() or self._current_model

        pattern = _search_pattern(
            self.search_edit.text().strip(),
            self.match_case.isChecked(),
            self.whole_word.isChecked(),
            self.wildcards.isChecked(),
        )

        min_context = self.context_spin.value()
        matches = []

        for model in self._models:
            if not pattern.search(model.id):
                continue
            if self.vision_check.isChecked() and not model.vision:
                continue
            if self.reasoning_check.isChecked() and not model.reasoning:
                continue

            if min_context and (model.context is None or model.context < min_context):
                continue
            if self.tools_check.isChecked() and not model.tools:
                continue
            matches.append(tuple(model.fields.get(key) for key in self._columns))

        column = self._sort_column
        header = self.table.horizontalHeader()
        header.setSortIndicatorShown(True)
        header.setSortIndicator(column, Qt.DescendingOrder if self._descending else Qt.AscendingOrder)

        def sort_value(row):
            return _sort_key(row[column])

        # Sort before formatting numbers, keeping missing values last either way.
        known = [row for row in matches if row[column] is not None]
        known.sort(key=sort_value, reverse=self._descending)
        matches = known + [row for row in matches if row[column] is None]
        self._fill_table(matches, previous)

        count = f"{len(matches):,} of {len(self._models):,} active models"

        if self._download is not None:
            count += "  •  Refreshing catalog…"
        elif self._load_error:
            count += f"  •  {self._load_error}"
            if self._models:
                count += " Showing cached results."
        elif not matches:
            count += "  •  No matching models."

        if self._reported_total and self._reported_total > len(self._models):
            count += f"  •  Partial catalog: API reports {self._reported_total:,} models."
        self.status_label.setText(count)

    def _fill_table(self, matches, previous: Optional[str]) -> None:
        self.table.setUpdatesEnabled(False)
        self.table.blockSignals(True)
        selected_row = None
        try:
            self.table.clearSelection()
            self.table.clearContents()
            self.table.setRowCount(len(matches))
            self.table.setVerticalHeaderLabels([""] * len(matches))
            for row, values in enumerate(matches):
                for col, value in enumerate(values):
                    item = QTableWidgetItem(_cell_text(value, self._formats[col]))
                    if col == 0:
                        item.setData(Qt.UserRole, value)
                    elif type(value) in (int, float):
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.table.setItem(row, col, item)
                if values[0] == previous:
                    selected_row = row
            if selected_row is not None:
                self.table.selectRow(selected_row)
                self.table.scrollToItem(self.table.item(selected_row, 0))
        finally:
            self.table.blockSignals(False)
            self.table.setUpdatesEnabled(True)
        self._update_selection()

    def _highlighted_model(self) -> Optional[str]:
        rows = self.table.selectionModel().selectedRows(0)
        if len(rows) != 1:
            return None
        item = self.table.item(rows[0].row(), 0)
        return item.data(Qt.UserRole) if item is not None else None

    def _update_selection(self) -> None:
        self.select_btn.setEnabled(self._highlighted_model() is not None)

    def accept(self) -> None:
        model_id = self._highlighted_model()
        if model_id is not None:
            self._selected_model = model_id
            super().accept()

    def done(self, result: int) -> None:
        self._poll.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)
        if result != QDialog.Accepted:
            self._selected_model = None
        super().done(result)

    def get_selected(self) -> Optional[str]:
        """Return the confirmed model ID, or None if cancelled."""
        return self._selected_model

    def get_selected_model(self) -> Optional[str]:
        return self.get_selected()
