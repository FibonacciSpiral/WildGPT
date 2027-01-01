import json
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from src.model_picker_dialog import ModelPickerDialog


class CatalogRequestTests(TestCase):
    @patch("src.model_picker_dialog.urlopen")
    def test_featherless_requests_one_active_snapshot_without_hf_token(self, open_url):
        entries = [{"id": f"org/model-{i}"} for i in range(1001)]
        payload = {"data": entries, "total": len(entries)}
        open_url.return_value = BytesIO(json.dumps(payload).encode())

        models, total = ModelPickerDialog._download_catalog()

        open_url.assert_called_once()
        request = open_url.call_args.args[0]
        url = urlsplit(request.full_url)
        self.assertEqual(url.hostname, "api.featherless.ai")
        self.assertEqual(parse_qs(url.query), {"all": ["true"], "status": ["active"]})
        self.assertFalse(request.has_header("Authorization"))
        self.assertEqual(total, len(entries))
        self.assertEqual({m.id for m in models}, {entry["id"] for entry in entries})


class CatalogTableTests(TestCase):
    @patch.object(ModelPickerDialog, "refresh_catalog")
    @patch.object(ModelPickerDialog, "_cache", None)
    def test_dynamic_fields_sort_filter(self, _refresh):
        import os
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PyQt5.QtWidgets import QApplication
        from src.model_picker_dialog import _parse_featherless_catalog

        self.app = QApplication.instance() or QApplication([])
        dialog = ModelPickerDialog()
        self.addCleanup(dialog.reject)
        _refresh.assert_called_once_with()
        self.assertFalse(hasattr(dialog, "catalog_combo"))
        dialog._set_models(_parse_featherless_catalog({"data": [
            {"id": "a", "nested": {"cost": "10"}},
            {"id": "b", "nested": {"cost": "2"}, "extra": ["x", "y"]},
            {"id": "c"},
        ]}))
        dialog.show()
        self.app.processEvents()
        table = dialog.table
        header = table.horizontalHeader()
        self.assertEqual(table.verticalHeader().width(), header.height())
        self.assertEqual([table.horizontalHeaderItem(i).text() for i in range(table.columnCount())],
                         ["id", "nested.cost", "extra"])
        self.assertEqual(table.item(1, 2).text(), '["x", "y"]')
        table.selectRow(0)
        for expected in (["b", "a", "c"], ["a", "b", "c"]):
            header.sectionClicked.emit(1)
            self.assertEqual([table.item(i, 0).text() for i in range(3)], expected)
            self.assertEqual(dialog._highlighted_model(), "a")
        dialog.search_edit.setText("a")
        self.assertEqual(table.rowCount(), 1)
        self.assertEqual(table.item(0, 2).text(), "—")
        dialog.search_edit.clear()
        dialog._set_models(_parse_featherless_catalog({"data": [
            {"id": name, "model_class": name, "created": 1}
            for name in ("tiny-270m", "solar-10b7", "large-1.6t", "glm-54", "qwen4-35ba3b")
        ]}))
        self.assertEqual(table.horizontalHeaderItem(1).text(), "model_class")
        self.assertEqual(table.horizontalHeaderItem(2).text(), "Est. parameters (B)")
        for expected in (["0.27", "10.7", "35", "1600", "—"], ["1600", "35", "10.7", "0.27", "—"]):
            header.sectionClicked.emit(2)
            self.assertEqual([table.item(i, 2).text() for i in range(5)], expected)
