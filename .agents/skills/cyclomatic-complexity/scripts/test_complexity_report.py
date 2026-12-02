"""Testes do baseline de complexity_report.py (rode: python -m unittest discover -s <este diretório>)."""

import argparse
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import complexity_report


def block(file: str, complexity: int, name: str = "legacy") -> dict:
    return {
        "file": file,
        "name": name,
        "lineno": 1,
        "endline": 2,
        "type": "function",
        "complexity": complexity,
        "rank": complexity_report.rank_of(complexity),
    }


class BaselineKeysTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def violations(self, blocks: list[dict], baseline_blocks: dict) -> list[dict]:
        path = Path(self.tmp.name) / "baseline.json"
        path.write_text(json.dumps({"blocks": baseline_blocks}))
        args = argparse.Namespace(
            min_rank="C", fail_on="D", baseline=str(path), mi_threshold=20.0, top=25
        )
        _, found = complexity_report.build_report(blocks, {}, args, [])
        return found

    def test_key_uses_forward_slash_whatever_the_os_separator(self) -> None:
        self.assertEqual(
            complexity_report.key_of(block("backend\\app\\x.py", 25)),
            "backend/app/x.py::legacy",
        )

    def test_windows_path_matches_portable_baseline(self) -> None:
        found = self.violations([block("backend\\app\\x.py", 25)], {"backend/app/x.py::legacy": 25})
        self.assertEqual(found, [])

    def test_posix_path_matches_legacy_windows_baseline(self) -> None:
        found = self.violations([block("backend/app/x.py", 25)], {"backend\\app\\x.py::legacy": 25})
        self.assertEqual(found, [])

    def test_block_that_got_worse_is_still_a_violation(self) -> None:
        found = self.violations([block("backend/app/x.py", 26)], {"backend\\app\\x.py::legacy": 25})
        self.assertEqual([b["complexity"] for b in found], [26])

    def test_new_rank_d_block_is_a_violation(self) -> None:
        found = self.violations([block("backend/app/y.py", 21)], {"backend/app/x.py::legacy": 25})
        self.assertEqual([b["file"] for b in found], ["backend/app/y.py"])


class DuplicateBaselineKeysTest(unittest.TestCase):
    def load(self, raw_json: str) -> tuple[dict, str]:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "baseline.json"
            path.write_text(raw_json)
            stderr = io.StringIO()
            with contextlib.redirect_stderr(stderr):
                loaded = complexity_report.load_baseline(str(path))
        return loaded, stderr.getvalue()

    def test_collision_keeps_lowest_value_and_warns(self) -> None:
        for raw in (
            '{"blocks": {"backend/app/x.py::f": 25, "backend\\\\app\\\\x.py::f": 30}}',
            '{"blocks": {"backend\\\\app\\\\x.py::f": 25, "backend/app/x.py::f": 30}}',
            '{"blocks": {"backend/app/x.py::f": 30, "backend\\\\app\\\\x.py::f": 25}}',
            '{"blocks": {"backend\\\\app\\\\x.py::f": 30, "backend/app/x.py::f": 25}}',
        ):
            with self.subTest(raw=raw):
                loaded, warning = self.load(raw)
                self.assertEqual(loaded, {"backend/app/x.py::f": 25})
                self.assertIn("backend/app/x.py::f", warning)
                self.assertIn("25", warning)
                self.assertIn("30", warning)

    def test_without_collision_there_is_no_warning(self) -> None:
        loaded, warning = self.load('{"blocks": {"backend\\\\app\\\\x.py::f": 25, "backend/app/y.py::g": 3}}')
        self.assertEqual(loaded, {"backend/app/x.py::f": 25, "backend/app/y.py::g": 3})
        self.assertEqual(warning, "")


if __name__ == "__main__":
    unittest.main()
