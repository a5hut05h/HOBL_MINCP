import csv
import importlib.util
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


def load_tool():
    app_scenario = types.ModuleType("core.app_scenario")
    app_scenario.Scenario = object
    parameters = types.ModuleType("core.parameters")
    parameters.Params = Mock()
    source = Path(__file__).resolve().parents[1] / "powercfg.py"
    spec = importlib.util.spec_from_file_location("powercfg_under_test", source)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        "core.app_scenario": app_scenario,
        "core.parameters": parameters,
    }):
        spec.loader.exec_module(module)
    return module


powercfg = load_tool()


class BatteryReportIntegrationTests(unittest.TestCase):
    def test_battery_capacity_uses_tool_output_directory_and_registers_rollup(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "powercfg"
            output.mkdir()
            (output / "sleepstudy-report.xml").write_text(
                '<SleepStudy xmlns="urn:test"/>', encoding="utf-8"
            )
            (output / "battery-report.xml").write_text(
                '<BatteryReport xmlns="urn:test"><Batteries><Battery>'
                '<DesignCapacity>50000</DesignCapacity>'
                '<FullChargeCapacity>45000</FullChargeCapacity>'
                '<CycleCount>12</CycleCount>'
                '</Battery></Batteries></BatteryReport>', encoding="utf-8"
            )
            tool = powercfg.Tool()
            tool.platform = "Windows"
            tool.battery_report = "1"
            tool.host_output_path = str(output)
            tool.scenario = types.SimpleNamespace(
                result_dir=directory, _register_roll_up_files=Mock(),
            )
            tool.dataReadyCallback()
            with (output / "battery_fcc.csv").open(newline="") as file:
                self.assertEqual(list(csv.reader(file)), [
                    ["design_capacity_mwh", "50000"],
                    ["full_charge_capacity_mwh", "45000"],
                    ["cycle_count", "12"],
                ])
            tool.scenario._register_roll_up_files.assert_any_call([
                str(Path("powercfg") / "battery_fcc.csv"),
            ])


if __name__ == "__main__":
    unittest.main()
