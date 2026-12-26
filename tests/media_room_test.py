"""Test volume for media rooms.

Run from the project directory with: python tests/media_room_test.py
Requires lupa, like the other Python tests.
"""
import json
import unittest
from pathlib import Path

from lupa import LuaRuntime

DRIVER = Path(__file__).resolve().parent.parent / "driver.lua"
ROOM_TOPIC = "homeassistant/media_player/control4_room_5"

MOCK = r'''
Properties = {["Debug Mode"] = "Off"}
mock = {commands = {}}
C4 = setmetatable({}, {__index = function() return function() end end})
function C4:GetDeviceDisplayName(id) return id == 5 and "Den" or nil end
function C4:SendToDevice(id, command, params)
    table.insert(mock.commands, {id = id, command = command, level = params.LEVEL})
end
'''


class MediaRoomTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.execute(MOCK)
        self.lua.execute(DRIVER.read_text(encoding="utf-8") + "\ngMonitoredMediaRooms = {5}")
        self.g = self.lua.globals()
        self.mock = self.g.mock

    def send(self, payload):
        if isinstance(payload, dict):
            payload = json.dumps(payload)
        self.g.HandleMQTTCommand(ROOM_TOPIC + "/set", payload)

    def test_volume_is_set_to_the_nearest_level(self):
        for level in range(101):
            self.send(str(level / 100))
        self.assertEqual([c.level for c in self.mock.commands.values()], list(range(101)))

    def test_volume_steps(self):
        self.send({"command": "volume_up"})
        self.send({"command": "volume_down"})
        self.assertEqual([c.command for c in self.mock.commands.values()], ["PULSE_VOL_UP", "PULSE_VOL_DOWN"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
