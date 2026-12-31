"""Search Hugging Face's hosted chat models in a standalone PyQt5 dialog."""
from __future__ import annotations

import hashlib
import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.request import Request, urlopen
from dataclasses import dataclass
from typing import Optional

from PyQt5.QtCore import Qt, QTimer, QUrl
from PyQt5.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest, QSslSocket
from PyQt5.QtWidgets import (
    QAbstractItemView, QCheckBox, QComboBox, QDialog, QDialogButtonBox,
    QGridLayout, QHeaderView, QLabel, QLineEdit, QPushButton, QSpinBox,
    QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget,
)


@dataclass(frozen=True)
class Provider:
    id: str
    name: str
    context: Optional[int]
    input_price: Optional[float]
    output_price: Optional[float]
    tools: bool


@dataclass(frozen=True)
class ChatModel:
    id: str
    providers: tuple[Provider, ...]
    vision: bool
    reasoning: bool


def _number(value) -> Optional[float]:
    if isinstance(value, bool):
        return None
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return result if math.isfinite(result) and result >= 0 else None


def _parse_catalog(payload: dict) -> list[ChatModel]:
    """Validate the documented router response; tolerate missing metadata."""
    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Unexpected model catalog response.")

    models = {}
    for entry in payload["data"]:
        if not isinstance(entry, dict):
            continue
        model_id = entry.get("id")
        if not isinstance(model_id, str) or not model_id.strip():
            continue
        architecture = entry.get("architecture")
        architecture = architecture if isinstance(architecture, dict) else {}
        outputs = architecture.get("output_modalities")
        if isinstance(outputs, list) and outputs and "text" not in outputs:
            continue
        inputs = architecture.get("input_modalities")
        vision = isinstance(inputs, list) and "image" in inputs
        reasoning = isinstance(entry.get("reasoning"), dict) and bool(entry["reasoning"])

        providers = []
        raw_providers = entry.get("providers")
        if isinstance(raw_providers, list):
            for item in raw_providers:
                if not isinstance(item, dict):
                    continue
                if item.get("status") not in (None, "live"):
                    continue
                provider_id = item.get("provider")
                if not isinstance(provider_id, str) or not provider_id:
                    continue
                pricing = item.get("pricing")
                pricing = pricing if isinstance(pricing, dict) else {}
                context = _number(item.get("context_length"))
                providers.append(Provider(
                    id=provider_id,
                    name=str(item.get("provider_name") or provider_id),
                    context=int(context) if context is not None else None,
                    input_price=_number(pricing.get("input")),
                    output_price=_number(pricing.get("output")),
                    tools=item.get("supports_tools") is True,
                ))
            # Don't advertise models whose reported providers are all unavailable.
            if raw_providers and not providers:
                continue

        models[model_id] = ChatModel(model_id, tuple(providers), vision, reasoning)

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


def _max_context(providers: tuple[Provider, ...]) -> Optional[int]:
    return max((p.context for p in providers if p.context is not None), default=None)


def _min_price(providers: tuple[Provider, ...], field: str) -> Optional[float]:
    return min((getattr(p, field) for p in providers if getattr(p, field) is not None),
               default=None)


class ModelPickerDialog(QDialog):
    """
    Usage:
        dialog = ModelPickerDialog(self, token=HF_TOKEN, current_model=model_id)
        if dialog.exec_() == QDialog.Accepted:
            model_id = dialog.get_selected()

    token is optional; the public catalog can be retrieved without a CLI login.
    The return value is the original model ID, never a display name or a provider
    suffix. Provider filters describe availability, not your inference routing.
    """

    CATALOG_URL = "https://router.huggingface.co/v1/models"
    CACHE_SECONDS = 60 * 60
    TIMEOUT_MS = 20000
    # Separate authenticated and public catalogs; never store raw tokens here.
    _cache: dict[str, tuple[float, list[ChatModel]]] = {}

    def __init__(
        self,
        parent: Optional[QWidget] = None,
        *,
        token: Optional[str] = None,
        current_model: Optional[str] = None,
    ):
        super().__init__(parent)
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

        self._token = token
        self._cache_key = hashlib.sha256(token.encode()).hexdigest() if token else "public"
        self._current_model = current_model
        self._selected_model: Optional[str] = None
        self._models: list[ChatModel] = []
        self._reply: Optional[QNetworkReply] = None
        self._timed_out = False
        self._load_error = ""
        self._download = None
        self._executor = ThreadPoolExecutor(max_workers=1)
        self._poll = QTimer(self)
        self._poll.setInterval(100)
        self._poll.timeout.connect(self._check_download)

        self._network = QNetworkAccessManager(self)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._on_timeout)

        self._build_ui()
        self.adjustSize()
        cached = self._cache.get(self._cache_key)
        if cached is not None:
            self._set_models(cached[1])
        if cached is None or time.monotonic() - cached[0] >= self.CACHE_SECONDS:
            self.refresh_catalog()
        self.search_edit.setFocus()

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
        filters.addWidget(self.search_edit, 0, 1, 1, 2)
        filters.addWidget(self.refresh_btn, 0, 6)

        self.match_case = QCheckBox("Match case", self)
        self.whole_word = QCheckBox("Match whole word", self)
        self.wildcards = QCheckBox("Wildcards (*)", self)
        self.wildcards.setChecked(True)

        filters.addWidget(self.match_case, 1, 1)
        filters.addWidget(self.whole_word, 1, 2)
        filters.addWidget(self.wildcards, 1, 3)

        self.provider_combo = QComboBox(self)
        self.provider_combo.addItem("All providers", None)
        self.context_spin = QSpinBox(self)
        self.context_spin.setRange(0, 2_147_483_647)
        self.context_spin.setSingleStep(8192)
        self.context_spin.setSpecialValueText("Any")
        self.context_spin.setToolTip("Minimum context length, in tokens.")
        self.sort_combo = QComboBox(self)
        self.sort_combo.addItems([
            "Model name (A–Z)", "Model ID (A–Z)", "Context length (largest)",
            "Input price (lowest)", "Output price (lowest)",
        ])
        filters.addWidget(QLabel("Provider:", self), 2, 0)
        filters.addWidget(self.provider_combo, 2, 1)
        filters.addWidget(QLabel("Min. context:", self), 2, 3)
        filters.addWidget(self.context_spin, 2, 4)
        filters.addWidget(QLabel("Sort:", self), 2, 5, alignment=Qt.AlignRight)
        filters.addWidget(self.sort_combo, 2, 6)

        self.vision_check = QCheckBox("Vision", self)
        self.reasoning_check = QCheckBox("Reasoning", self)
        self.tools_check = QCheckBox("Tool calling", self)
        for check in (self.vision_check, self.reasoning_check, self.tools_check):
            check.setToolTip("Only include models with this capability reported by the catalog.")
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

        self.table = QTableWidget(0, 5, self)
        self.table.setHorizontalHeaderLabels([
            "Model ID", "Providers", "Max context",
            "Min input $/1M", "Min output $/1M",
        ])
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.verticalHeader().hide()
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.Stretch)
        header.setSectionResizeMode(1, QHeaderView.Interactive)
        self.table.setColumnWidth(1, 170)
        for column in (2, 3, 4):
            header.setSectionResizeMode(column, QHeaderView.ResizeToContents)
        layout.addWidget(self.table, 1)

        note = QLabel(
            "Prices are USD per million tokens. Maximum context and minimum prices "
            "are reported across matching providers and may be from different providers. "
            "Provider filtering does not change inference routing.",
            self,
        )
        note.setWordWrap(True)
        layout.addWidget(note)

        self.buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel, self)
        self.select_btn = self.buttons.button(QDialogButtonBox.Ok)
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
        for combo in (self.provider_combo, self.sort_combo):
            combo.currentIndexChanged.connect(self._apply_filters)
        self.context_spin.valueChanged.connect(self._apply_filters)
        self.table.itemSelectionChanged.connect(self._update_selection)
        self.table.cellDoubleClicked.connect(lambda _row, _column: self.accept())
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

    @staticmethod
    def _download_catalog(token):
        headers = {"Accept": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        request = Request(ModelPickerDialog.CATALOG_URL, headers=headers)
        with urlopen(request, timeout=20) as response:
            return _parse_catalog(json.load(response))

    def _check_download(self) -> None:
        if self._download is None or not self._download.done():
            return
        future = self._download
        self._download = None
        self._poll.stop()
        self.refresh_btn.setEnabled(True)
        try:
            models = future.result()
            self._cache[self._cache_key] = (time.monotonic(), models)
            self._set_models(models)
        except Exception as error:
            self._load_error = f"Catalog refresh failed: {error}"
            self._apply_filters()

    def refresh_catalog(self) -> None:
        """Fetch asynchronously with Qt's network stack, without blocking the GUI."""
        if self._reply is not None or self._download is not None:
            return
        self._load_error = ""
        self._timed_out = False
        if not QSslSocket.supportsSsl():
            self._download = self._executor.submit(self._download_catalog, self._token)
            self._poll.start()
            self.refresh_btn.setEnabled(False)
            self.status_label.setText("Loading model catalog from Hugging Face…")
            return
        request = QNetworkRequest(QUrl(self.CATALOG_URL))
        request.setRawHeader(b"Accept", b"application/json")
        # Do not forward optional credentials to a different redirect target.
        request.setAttribute(QNetworkRequest.RedirectPolicyAttribute,
                             QNetworkRequest.ManualRedirectPolicy)
        if self._token:
            request.setRawHeader(b"Authorization", ("Bearer " + self._token).encode("utf-8"))

        self._reply = self._network.get(request)
        self._reply.finished.connect(self._on_catalog_finished)
        self._timer.start(self.TIMEOUT_MS)
        self.refresh_btn.setEnabled(False)
        self.status_label.setText("Loading model catalog from Hugging Face…")

    def _on_timeout(self) -> None:
        if self._reply is not None:
            self._timed_out = True
            self._reply.abort()

    def _on_catalog_finished(self) -> None:
        reply = self._reply
        if reply is None:
            return
        self._reply = None
        self._timer.stop()
        self.refresh_btn.setEnabled(True)

        try:
            status = reply.attribute(QNetworkRequest.HttpStatusCodeAttribute)
            if self._timed_out:
                raise ValueError("Request timed out.")
            if status is not None and not 200 <= int(status) < 300:
                raise ValueError(f"Hugging Face returned HTTP {status}.")
            if reply.error() != QNetworkReply.NoError:
                raise ValueError(reply.errorString())
            models = _parse_catalog(json.loads(bytes(reply.readAll())))
            self._cache[self._cache_key] = (time.monotonic(), models)
            self._set_models(models)
        except (ValueError, UnicodeError, TypeError) as error:
            self._load_error = f"Catalog refresh failed: {error}"
            self._apply_filters()
        finally:
            reply.deleteLater()

    def _set_models(self, models: list[ChatModel]) -> None:
        self._models = models
        current_provider = self.provider_combo.currentData()
        providers = {p.id: p.name for model in models for p in model.providers}
        self.provider_combo.blockSignals(True)
        try:
            self.provider_combo.clear()
            self.provider_combo.addItem("All providers", None)
            for provider_id, name in sorted(providers.items(), key=lambda item: item[1].casefold()):
                self.provider_combo.addItem(name, provider_id)
            index = self.provider_combo.findData(current_provider)
            self.provider_combo.setCurrentIndex(max(0, index))
        finally:
            self.provider_combo.blockSignals(False)
        self._apply_filters()

    def _reset_filters(self) -> None:
        self.search_edit.clear()
        self.match_case.setChecked(False)
        self.whole_word.setChecked(False)
        self.wildcards.setChecked(True)
        self.provider_combo.setCurrentIndex(0)
        self.context_spin.setValue(0)
        self.sort_combo.setCurrentIndex(0)
        self.vision_check.setChecked(False)
        self.reasoning_check.setChecked(False)
        self.tools_check.setChecked(False)

    def _apply_filters(self, *_args) -> None:
        previous = self._highlighted_model() or self._current_model

        pattern = _search_pattern(
            self.search_edit.text().strip(),
            self.match_case.isChecked(),
            self.whole_word.isChecked(),
            self.wildcards.isChecked(),
        )

        provider_id = self.provider_combo.currentData()
        min_context = self.context_spin.value()
        matches = []

        for model in self._models:
            if not pattern.search(model.id):
                continue
            if self.vision_check.isChecked() and not model.vision:
                continue
            if self.reasoning_check.isChecked() and not model.reasoning:
                continue

            providers = tuple(
                p for p in model.providers
                if (provider_id is None or p.id == provider_id)
                and (not min_context or (
                    p.context is not None and p.context >= min_context
                ))
                and (not self.tools_check.isChecked() or p.tools)
            )

            if (provider_id is not None
                or min_context
                or self.tools_check.isChecked()) and not providers:
                continue

            matches.append((model, providers))

        def sort_key(row):
            model, providers = row
            mode = self.sort_combo.currentIndex()

            if mode == 0:
                return (
                    model.id.rsplit("/", 1)[-1].casefold(),
                    model.id.casefold()
                )
            if mode == 1:
                return (model.id.casefold(),)
            if mode == 2:
                context = _max_context(providers)
                return (
                    context is None,
                    -(context or 0),
                    model.id.casefold()
                )

            price = _min_price(
                providers,
                "input_price" if mode == 3 else "output_price"
            )
            return (
                price is None,
                price or 0,
                model.id.casefold()
            )

        matches.sort(key=sort_key)
        self._fill_table(matches, previous)

        count = f"{len(matches):,} of {len(self._models):,} models"

        if self._reply is not None or self._download is not None:
            count += "  •  Refreshing catalog…"
        elif self._load_error:
            count += f"  •  {self._load_error}"
            if self._models:
                count += " Showing cached results."
        elif not matches:
            count += "  •  No matching models."

        self.status_label.setText(count)

    def _fill_table(self, matches, previous: Optional[str]) -> None:
        self.table.setUpdatesEnabled(False)
        self.table.blockSignals(True)
        selected_row = None
        try:
            self.table.clearSelection()
            self.table.clearContents()
            self.table.setRowCount(len(matches))
            for row, (model, providers) in enumerate(matches):
                context = _max_context(providers)
                input_price = _min_price(providers, "input_price")
                output_price = _min_price(providers, "output_price")
                values = (
                    model.id,
                    ", ".join(p.name for p in providers) or "—",
                    f"{context:,}" if context is not None else "—",
                    f"${input_price:.6g}" if input_price is not None else "—",
                    f"${output_price:.6g}" if output_price is not None else "—",
                )
                details = "\n".join(
                    f"{p.name}: {p.context:,} tokens" if p.context is not None
                    else f"{p.name}: context unknown" for p in providers
                )
                for col, value in enumerate(values):
                    item = QTableWidgetItem(value)
                    item.setToolTip(details if col == 1 and details else value)
                    if col == 0:
                        item.setData(Qt.UserRole, model.id)
                    elif col >= 2:
                        item.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                    self.table.setItem(row, col, item)
                if model.id == previous:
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
        if not rows:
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
        # Cancellation must also cancel the active network request.
        self._timer.stop()
        self._poll.stop()
        self._executor.shutdown(wait=False, cancel_futures=True)
        if self._reply is not None:
            reply = self._reply
            self._reply = None
            reply.finished.disconnect(self._on_catalog_finished)
            reply.abort()
            reply.deleteLater()
        if result != QDialog.Accepted:
            self._selected_model = None
        super().done(result)

    def get_selected(self) -> Optional[str]:
        """Return the confirmed model ID, or None if cancelled."""
        return self._selected_model

    def get_selected_model(self) -> Optional[str]:
        return self.get_selected()
