import ast
import logging
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch


def load_functions(path, names, namespace):
    tree = ast.parse(path.read_text(encoding="utf-8-sig"))
    functions = [
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


class PostRunIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.source = Path(__file__).resolve().parents[1] / "hobl.py"
        self.params = Mock()
        self.namespace = load_functions(
            self.source, {"_post_run_extract_and_upload"},
            {"params": self.params, "Path": Path, "logging": logging,
             "subprocess": subprocess, "__file__": str(self.source)},
        )
        self.upload = self.namespace["_post_run_extract_and_upload"]

    def test_disabled_upload_or_collection_has_no_side_effects(self):
        for upload, collection in (("0", "1"), ("1", "0")):
            with self.subTest(upload=upload, collection=collection):
                self.params.get.side_effect = lambda section, key: {
                    "fungates_upload_enabled": upload, "collection_enabled": collection,
                }[key]
                with (
                    patch("utilities.extractor.json_builder.extract_run") as extract,
                    patch.object(subprocess, "run") as run,
                ):
                    self.upload("unused")
                extract.assert_not_called()
                run.assert_not_called()

    def test_passing_run_saves_json_and_passes_custom_uploader(self):
        self.params.get.side_effect = lambda section, key: {
            "fungates_upload_enabled": "1", "collection_enabled": "1",
            "fungates_cse_uploader_path": "custom uploader.exe",
        }[key]
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch("utilities.extractor.json_builder.extract_run",
                      return_value={"run_info": {"status": "PASS"}}),
                patch.object(subprocess, "run",
                             return_value=Mock(returncode=0, stdout="", stderr="")) as run,
            ):
                self.upload(directory)
            self.assertTrue((Path(directory) / "hobl_result.json").is_file())
            command = run.call_args.args[0]
            self.assertEqual(command[-4:], [
                "-InputFolder", directory, "-CSEUploaderPath", "custom uploader.exe",
            ])

    def test_upload_failure_is_logged_without_failing_the_workload(self):
        self.params.get.side_effect = lambda section, key: {
            "fungates_upload_enabled": "1", "collection_enabled": "1",
            "fungates_cse_uploader_path": "",
        }[key]
        with tempfile.TemporaryDirectory() as directory:
            with (
                patch("utilities.extractor.json_builder.extract_run", return_value={}),
                patch.object(subprocess, "run",
                             return_value=Mock(returncode=9, stdout="", stderr="upload failed")),
                self.assertLogs(level="ERROR") as logs,
            ):
                self.upload(directory)
            self.assertIn("Fungates upload failed (exit 9): upload failed", logs.output[0])


if __name__ == "__main__":
    unittest.main()
