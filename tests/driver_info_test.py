"""Test that discovery configs name the Control4 driver behind each device.

Run from the project directory with: python tests/driver_info_test.py
Requires lupa, like the other Python tests.
"""
import json
import unittest
from pathlib import Path

from lupa import LuaRuntime

DRIVER = Path(__file__).resolve().parent.parent / "driver.lua"

# Dimmer 10 (proxy 11), switch 20 (21), thermostat 30 (31), contact sensor 40, outlet proxies 51, 52 of 50
MOCK = r'''
Properties = {["Debug Mode"] = "Off", ["Enable Advanced Dimmer Controls"] = "Enabled",
    ["Enable LED Color Control"] = "Enabled", ["Contact Sensor Binding Map"] = "40:300:Front Door"}
mock = {
    names = {[11] = "Dimmer", [10] = "Dimmer", [21] = "Switch", [20] = "Switch", [31] = "Thermostat",
        [30] = "Thermostat", [40] = "Contact", [51] = "Outlet A", [52] = "Outlet B"},
    proxies = {[10] = "11", [20] = "21", [30] = "31", [50] = "51,52"},
    devices = {
        [10] = {driverFileName = "dimmer.c4z", proxies = {[11] = "Dimmer"}},
        [20] = {driverFileName = "switch.c4z", proxies = {["21"] = "Switch"}},
        [30] = {driverFileName = "thermostat.c4z", proxies = {[31] = "Thermostat"}},
        [40] = {driverFileName = "contact.c4z"},
        [50] = {driverFileName = "outlet.c4z", proxies = {[51] = "A", [52] = "B"}},
        [11] = {driverFileName = "light_v2.c4i"},
        [60] = {driverFileName = "light_v2.c4i", protocol = {[59] = {driverFileName = "hue.c4z"}}},
        [70] = {}
    },
    published = {}, reads = 0
}
C4 = setmetatable({}, {__index = function() return function() end end})
function C4:GetDevices() mock.reads = mock.reads + 1; return mock.devices end
function C4:GetDevicesByC4iName() return {} end
function C4:GetProxyDevicesById(id) return mock.proxies[id] end
function C4:GetDeviceDisplayName(id) return mock.names[id] end
function C4:GetDeviceVariable() return "50" end
function C4:GetDeviceVariables(id)
    if id == 10 then return {[2000] = {name = "CURRENT_POWER"}} end
    return {}
end
'''


class DriverInfoTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(MOCK)
        self.lua.execute(DRIVER.read_text(encoding="utf-8")
                         + "\nfunction testConnect() gMQTTConnected = true end")
        self.lua.execute("""
            function PublishMQTT(topic, payload) mock.published[topic] = payload; return true end
            testConnect()
        """)
        self.g = self.lua.globals()
        self.mock = self.g.mock

    def published_drivers(self):
        """The model_id of every config published, by topic."""
        return {topic: json.loads(payload)["device"].get("model_id")
                for topic, payload in self.mock.published.items()
                if topic.endswith("/config") and payload}

    def assert_every_config_names(self, driver, *components):
        drivers = self.published_drivers()
        for component in components:
            self.assertTrue(any(f"/{component}/" in topic for topic in drivers), component)
        self.assertEqual(set(drivers.values()), {driver}, drivers)

    def test_light_and_its_settings(self):
        self.lua.execute("gEnergyVars[10] = {[2000] = ENERGY_SENSORS[1]}")
        self.g.PublishLightDiscovery(10)
        self.g.PublishLEDDiscovery(10, "LIGHT")
        self.g.PublishDimmerAdvancedControlDiscovery(10)
        self.lua.execute(
            "PublishDeviceFlagDiscovery(10, 'Dimmer', {flags = {rocker_as_keypad = true}})")
        self.assert_every_config_names(
            "dimmer.c4z", "light", "text", "number", "sensor", "binary_sensor")

    def test_switch(self):
        self.g.PublishSwitchDiscovery(20)
        self.assert_every_config_names("switch.c4z", "switch")

    def test_outlets_are_named_by_their_device(self):
        self.g.PublishOutletDiscovery(51)
        self.g.PublishOutletDiscovery(52)
        self.assert_every_config_names("outlet.c4z", "switch")

    def test_thermostat_and_its_led(self):
        self.g.PublishThermostatDiscovery(30)
        self.assert_every_config_names("thermostat.c4z", "climate", "text")

    def test_contact_sensor(self):
        self.g.LoadContactSensorBindingMap()
        self.g.PublishContactSensorDiscovery(40)
        self.assert_every_config_names("contact.c4z", "binary_sensor", "sensor")

    def test_protocol_driver_counts_not_the_proxy(self):
        self.assertEqual(self.g.GetDriverFile(11), "dimmer.c4z")
        self.assertEqual(self.g.GetDriverFile(60), "hue.c4z")

    def test_unknown_driver_is_left_out(self):
        self.mock.devices = self.lua.table_from({70: self.lua.table_from({})})
        self.g.PublishSwitchDiscovery(20)
        self.g.PublishThermostatDiscovery(30)
        self.assert_every_config_names(None, "switch", "climate")

    def test_unreadable_project_is_asked_again(self):
        self.lua.execute("""
            local getDevices = C4.GetDevices
            function C4:GetDevices() error("not ready") end
            assert(GetDriverFile(10) == nil)
            C4.GetDevices = getDevices
        """)
        self.assertEqual(self.g.GetDriverFile(10), "dimmer.c4z")

    def test_project_is_read_once_until_the_next_discovery(self):
        self.g.GetDriverFile(10)
        reads = self.mock.reads
        for device in (10, 20, 31):
            self.g.GetDriverFile(device)
        self.assertEqual(self.mock.reads, reads)
        for device in (70, 80, 70, 80):  # Without a known driver: looked for once each
            self.g.GetDriverFile(device)
        self.assertEqual(self.mock.reads, reads + 2)
        self.mock.devices[10].driverFileName = "new_dimmer.c4z"
        self.assertEqual(self.g.GetDriverFile(10), "dimmer.c4z")
        self.g.DiscoverAllDevices("LIGHT")
        self.assertEqual(self.g.GetDriverFile(10), "new_dimmer.c4z")


if __name__ == "__main__":
    unittest.main(verbosity=2)
