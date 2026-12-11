import csv
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from utilities.extractor.json_builder import extract_run


class IpcmPowerMetricsTests(unittest.TestCase):
    def test_current_branch_tool_subdirectories_are_extracted(self):
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            (run_dir / ".PASS").touch()
            (run_dir / "Config.csv").write_text("Device Name,OTHER-01\n", encoding="utf-8")
            (run_dir / "power_light").mkdir()
            (run_dir / "power_light" / "test_power_light.csv").write_text(
                "existing_rail,2.5\n", encoding="utf-8"
            )
            (run_dir / "perf_utc").mkdir()
            (run_dir / "perf_utc" / "test_PerfUtcMetrics.csv").write_text(
                "Launch,125\n", encoding="utf-8"
            )
            result = extract_run(run_dir)
            self.assertEqual(
                result["power_metrics"],
                [{"name": "existing_rail", "value": 2.5, "unit": "W"}],
            )
            self.assertEqual(
                result["perf_metrics"],
                [{"name": "Launch_1", "value": 125.0, "unit": "ms"}],
            )

    def extract(self, device_name, include_ipcm=True):
        with tempfile.TemporaryDirectory() as directory:
            run_dir = Path(directory)
            (run_dir / ".PASS").touch()
            with (run_dir / "Config.csv").open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                if device_name is not None:
                    writer.writerow(["Device Name", device_name])
            (run_dir / "test_power_light.csv").write_text(
                "existing_rail,2.5\n", encoding="utf-8"
            )
            if include_ipcm:
                ipcm_dir = run_dir / "IPCM"
                ipcm_dir.mkdir()
                (ipcm_dir / "ipcmview-sum-test.csv").write_text(
                    "Channel Name,Power Average (mW)\nIPCM rail,1250\n",
                    encoding="utf-8",
                )
            calculation_inputs = []

            def calculate_power(metrics, **kwargs):
                calculation_inputs.append(list(metrics))
                return []

            with (
                patch("utilities.extractor.json_builder.calculate_power_metrics",
                      side_effect=calculate_power),
                patch("utilities.extractor.json_builder.calculate_record_time_min",
                      return_value=None),
                patch("utilities.extractor.json_builder.calculate_battery_life_hr",
                      return_value=None),
            ):
                result = extract_run(run_dir)
                self.assertIsNotNone(result)
                self.assertEqual(
                    calculation_inputs,
                    [[{"name": "existing_rail", "value": 2.5, "unit": "W"}]],
                )
            return result

    def test_gpt_devices_include_ipcm_in_both_power_fields(self):
        for device_name in ("GPT-LEN-IDL-01", "GPT-OTHER-02", " gpt-device "):
            with self.subTest(device_name=device_name):
                result = self.extract(device_name)
                ipcm = [{"name": "IPCM rail", "value": 1250.0, "unit": "mW"}]
                self.assertEqual(result["ipcm_power_metrics"], ipcm)
                self.assertEqual(
                    result["power_metrics"],
                    [{"name": "existing_rail", "value": 2.5, "unit": "W"}] + ipcm,
                )
                self.assertEqual(result["perf_metrics"], [])
                self.assertEqual(result["power_calculation"], [])

    def test_other_or_missing_device_names_keep_power_metrics_unchanged(self):
        for device_name in ("MEDUSA-AMD-02", "OTHER-01", "HOST-GPT-01", "", None):
            with self.subTest(device_name=device_name):
                result = self.extract(device_name)
                self.assertEqual(
                    result["power_metrics"],
                    [{"name": "existing_rail", "value": 2.5, "unit": "W"}],
                )
                self.assertEqual(
                    result["ipcm_power_metrics"],
                    [{"name": "IPCM rail", "value": 1250.0, "unit": "mW"}],
                )

    def test_gpt_device_without_ipcm_keeps_existing_power_metrics(self):
        result = self.extract("GPT-LEN-IDL-01", include_ipcm=False)
        self.assertEqual(
            result["power_metrics"],
            [{"name": "existing_rail", "value": 2.5, "unit": "W"}],
        )
        self.assertNotIn("ipcm_power_metrics", result)


if __name__ == "__main__":
    unittest.main()
