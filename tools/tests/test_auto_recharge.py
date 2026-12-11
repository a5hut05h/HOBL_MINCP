import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


def load_tool():
    app_scenario = types.ModuleType("core.app_scenario")
    app_scenario.Scenario = object
    parameters = types.ModuleType("core.parameters")
    parameters.Params = Mock()
    source = Path(__file__).resolve().parents[1] / "auto_recharge.py"
    spec = importlib.util.spec_from_file_location("auto_recharge_under_test", source)
    module = importlib.util.module_from_spec(spec)
    with patch.dict(sys.modules, {
        "core.app_scenario": app_scenario,
        "core.parameters": parameters,
    }):
        spec.loader.exec_module(module)
    return module


auto_recharge = load_tool()


class ChargerCompatibilityTests(unittest.TestCase):
    def test_profile_and_legacy_commands_remain_supported(self):
        for action in ("on", "off"):
            for section in ("global", f"charge_{action}", auto_recharge.Tool.module):
                with self.subTest(action=action, section=section):
                    tool = auto_recharge.Tool()
                    tool._host_call = Mock()
                    tool._wait_for_power_line_status = Mock()
                    key = f"charge_{action}_call"
                    values = {(section, key): "charger.exe " + action}
                    with patch.object(
                        auto_recharge.Params, "get",
                        side_effect=lambda module, name: values.get((module, name), ""),
                    ):
                        getattr(tool, f"charge{action.title()}")()
                    tool._host_call.assert_called_once_with("charger.exe " + action)
                    tool._wait_for_power_line_status.assert_called_once_with(
                        target="AC" if action == "on" else "DC"
                    )

    def test_detected_windows_power_states_finish_without_delay(self):
        for target, status in (("AC", "Online"), ("DC", "Offline")):
            with self.subTest(target=target):
                tool = auto_recharge.Tool()
                tool._call = Mock(return_value=status)
                with patch.object(auto_recharge.time, "sleep") as sleep:
                    tool._wait_for_power_line_status(target)
                sleep.assert_not_called()
                tool._call.assert_called_once()

    def test_unconfirmed_power_state_is_an_explicit_failure(self):
        tool = auto_recharge.Tool()
        tool._call = Mock(return_value="Unknown")
        with patch.object(auto_recharge.time, "sleep"):
            with self.assertRaisesRegex(RuntimeError, "did not reach AC"):
                tool._wait_for_power_line_status("AC", poll_interval=1, max_wait=1)


if __name__ == "__main__":
    unittest.main()
