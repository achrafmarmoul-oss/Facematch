"""Offline unit tests for JsonInputHandler document array parsing (#85)."""

from __future__ import annotations

import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

if "boto3" not in sys.modules:
    _boto3_stub = types.ModuleType("boto3")
    _boto3_stub.client = lambda *args, **kwargs: None  # type: ignore[attr-defined]
    sys.modules["boto3"] = _boto3_stub

if "dotenv" not in sys.modules:
    _dotenv_stub = types.ModuleType("dotenv")
    _dotenv_stub.load_dotenv = lambda *args, **kwargs: False  # type: ignore[attr-defined]
    sys.modules["dotenv"] = _dotenv_stub

from src.input_handlers.json_handler import JsonInputHandler


class _FakeS3Client:
    def download_file(self, bucket: str, key: str, dest: str) -> None:
        Path(dest).write_bytes(b"fake-image-bytes")


class JsonHandlerNullDocumentTests(unittest.TestCase):
    def test_skips_null_entries_in_documents_array_and_reads_remaining_docs(
        self,
    ) -> None:
        manifest = {
            "comparison_matrix": [
                {
                    "role": "Applicant",
                    "primary": "SELFIE",
                    "compare_with": ["NATIONAL_ID"],
                }
            ],
            "applicants": [
                {
                    "key": "applicant",
                    "documents": [
                        {
                            "document_class": "NATIONAL_ID",
                            "file_path": "s3://test-bucket/id.jpg",
                            "original_filename": "id.jpg",
                        },
                        None,
                        {
                            "document_class": "SELFIE",
                            "file_path": "s3://test-bucket/selfie.jpg",
                            "original_filename": "selfie.jpg",
                        },
                    ],
                }
            ],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            manifest_path = Path(tmpdir) / "manifest.json"
            manifest_path.write_text(json.dumps(manifest), encoding="utf-8")
            with mock.patch("boto3.client", return_value=_FakeS3Client()):
                handler = JsonInputHandler(str(manifest_path))
                applicants = list(handler.get_applicants())

            self.assertEqual(len(applicants), 1)
            self.assertEqual(len(applicants[0].primary_docs), 1)
            self.assertEqual(len(applicants[0].comparison_docs), 1)
            self.assertEqual(applicants[0].primary_docs[0].doc_class, "SELFIE")
            self.assertEqual(applicants[0].comparison_docs[0].doc_class, "NATIONAL_ID")


if __name__ == "__main__":
    unittest.main()
