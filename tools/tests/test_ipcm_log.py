import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import types
import unittest
from unittest.mock import Mock, patch


def load_tool():
    class Scenario:
        def __init__(self, *args, **kwargs):
            self.is_tool = kwargs.get("scenario") is not None

    core = types.ModuleType("core")
    app_scenario = types.ModuleType("core.app_scenario")
    app_scenario.Scenario = Scenario
    parameters = types.ModuleType("core.parameters")
    parameters.Params = Mock()
    source = Path(__file__).resolve().parents[1] / "ipcm_log.py"
    spec = importlib.util.spec_from_file_location("ipcm_log_under_test", source)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        "core": core,
        "core.app_scenario": app_scenario,
        "core.parameters": parameters,
    }):
        spec.loader.exec_module(module)
    return module


ipcm = load_tool()


class IpcmDeviceSelectionTests(unittest.TestCase):
    def parameters(self, name):
        values = {
            ("global", "dut_name"): name,
            (ipcm.Tool.module, "duration"): "0",
            (ipcm.Tool.module, "sample_period"): "500",
            (ipcm.Tool.module, "transfer_to_console"): "false",
            ("global", "tools"): "power_light auto_recharge ipcm_log",
        }
        return patch.object(ipcm.Params, "get", side_effect=lambda section, key: values[section, key])

    def test_non_gpt_skips_all_ipcm_side_effects_and_callbacks(self):
        for name in ("MEDUSA-AMD-02", "ITL-PTL-MAA-IDL-07", "HOST-GPT-01", " other-device "):
            with (
                self.subTest(name=name),
                self.parameters(name),
                patch.object(ipcm.ctypes, "windll", create=True) as windows,
                patch.object(ipcm.os, "makedirs") as mkdir,
                patch.object(ipcm.subprocess, "run") as run,
                patch.object(ipcm.subprocess, "Popen") as popen,
                patch.object(ipcm.os.path, "exists") as exists,
                self.assertLogs(level="INFO") as logs,
            ):
                tool = ipcm.Tool(scenario=types.SimpleNamespace(result_dir="unused"))
                tool.initCallback(None)
                tool.testBeginCallback()
                tool.testEndCallback()
                tool.testScenarioFailed()
                tool.testTimeoutCallback()
                tool.cleanup()
                self.assertTrue(tool.skipped)
                self.assertFalse(tool.started)
                self.assertTrue(any("IPCM skipped for non-GPT DUT" in line for line in logs.output))
                self.assertEqual(windows.mock_calls, [])
                mkdir.assert_not_called()
                run.assert_not_called()
                popen.assert_not_called()
                exists.assert_not_called()

    def test_missing_device_name_fails_without_ipcm_setup(self):
        for name in ("", "   "):
            with (
                self.subTest(name=name),
                self.parameters(name),
                patch.object(ipcm.ctypes, "windll", create=True) as windows,
                patch.object(ipcm.os, "makedirs") as mkdir,
                patch.object(ipcm.subprocess, "run") as run,
                self.assertLogs(level="ERROR") as logs,
            ):
                with self.assertRaisesRegex(RuntimeError, "global:dut_name must be set"):
                    ipcm.Tool(scenario=types.SimpleNamespace(result_dir="unused"))
                self.assertEqual(windows.mock_calls, [])
                mkdir.assert_not_called()
                run.assert_not_called()
                self.assertFalse(any("cleanup failed" in line for line in logs.output))

    def test_gpt_still_starts_once_and_preserves_retry_marker(self):
        for name in ("GPT-LEN-IDL-01", " gpt-device "):
            with (
                self.subTest(name=name),
                tempfile.TemporaryDirectory() as directory,
                self.parameters(name),
                patch.object(ipcm.ctypes, "windll", create=True) as windows,
                patch.object(ipcm, "_get_session_connect_state", return_value=0),
                patch.object(ipcm.os.path, "exists", return_value=True),
                patch.object(ipcm.Tool, "_run_script") as run_script,
            ):
                def resolve_session(pid, output):
                    output._obj.value = 1
                    return 1

                windows.kernel32.ProcessIdToSessionId.side_effect = resolve_session
                windows.kernel32.WTSGetActiveConsoleSessionId.return_value = 1
                windows.shell32.IsUserAnAdmin.return_value = 1
                scenario = types.SimpleNamespace(result_dir=directory)
                tool = ipcm.Tool(scenario=scenario)
                self.assertFalse(tool.skipped)
                self.assertTrue(tool.started)
                run_script.assert_called_once_with(
                    tool.start_script,
                    ["-Duration", "0", "-SamplePeriod", "500", "-TransferToConsole", "false"],
                    timeout=90,
                )
                marker = Path(directory) / "IPCM" / ".ipcm-attempted.json"
                original_marker = json.loads(marker.read_text())
                tool.initCallback(scenario)
                tool.testBeginCallback()
                self.assertEqual(run_script.call_count, 1)
                retry = ipcm.Tool(scenario=scenario)
                self.assertTrue(retry.skipped)
                self.assertFalse(retry.started)
                self.assertEqual(json.loads(marker.read_text()), original_marker)
                self.assertEqual(run_script.call_count, 1)
                tool.testEndCallback()
                self.assertFalse(tool.started)
                self.assertEqual(run_script.call_count, 2)


if __name__ == "__main__":
    unittest.main()
