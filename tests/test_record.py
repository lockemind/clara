"""The recorder's device list: what `clara devices` lists and `clara doctor` checks."""
import contextlib
import io
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import record  # noqa: E402

DEVICES = [
    {"name": "Insta360 Link", "max_input_channels": 1},
    {"name": "BlackHole 2ch", "max_input_channels": 2},
    {"name": "DELL U2518D", "max_input_channels": 0},          # output only
    {"name": "MacBook Pro Microphone", "max_input_channels": 1},
]


class FakeSD:
    class default:
        device = (3, 2)

    @staticmethod
    def query_devices(index=None):
        return DEVICES if index is None else DEVICES[index]


class DeviceListTest(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(record, "sd", FakeSD)
        patcher.start()
        self.addCleanup(patcher.stop)

    def run_cli(self, fn, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = fn(*args)
        return rc, out.getvalue()

    def test_exact_names_open(self):
        self.assertEqual(record.input_index("BlackHole 2ch"), 1)
        self.assertEqual(record.input_index("MacBook Pro Microphone"), 3)

    def test_part_of_a_name_does_not(self):
        self.assertIsNone(record.input_index("MacBook Pro"))
        self.assertIsNone(record.input_index("BlackHole"))
        self.assertIsNone(record.input_index("blackhole 2ch"))

    def test_output_only_device_is_not_an_input(self):
        self.assertIsNone(record.input_index("DELL U2518D"))

    def test_default_is_the_system_input(self):
        self.assertEqual(record.input_index("default"), 3)

    def test_list_in_order_with_the_default_marked(self):
        rc, out = self.run_cli(record.list_inputs)
        self.assertEqual((rc, out), (0, "Insta360 Link\nBlackHole 2ch\nMacBook Pro Microphone (default)\n"))

    def test_check(self):
        self.assertEqual(self.run_cli(record.check_inputs, ["BlackHole 2ch", "default"]), (0, ""))
        self.assertEqual(self.run_cli(record.check_inputs, ["MacBook Pro", "BlackHole 2ch", "Nope"]),
                         (1, "not found: MacBook Pro\nnot found: Nope\n"))

    def test_recorder_stops_on_a_partial_name(self):
        with self.assertRaises(SystemExit) as cm:
            record.find_input("MacBook Pro")
        self.assertEqual(str(cm.exception), "input device not found: 'MacBook Pro'")


if __name__ == "__main__":
    unittest.main()
