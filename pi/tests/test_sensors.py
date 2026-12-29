import threading
import time
import unittest
from unittest.mock import Mock

import logger
from components.button import Button
from components.ir import CODES, IRReceiver, decode


def nec_frame(code):
    # impulsi koje simulator vraca za jedan taster: (nivo, trajanje u us)
    frame = [(0, 9000), (1, 4500)]
    for i in range(31, -1, -1):
        bit = code >> i & 1
        frame += [(0, 562), (1, 1687 if bit else 562)]
    return frame + [(0, 562)]


class ButtonTest(unittest.TestCase):
    def setUp(self):
        logger.enabled['DUGME1'] = False
        self.GPIO = Mock(LOW=0, HIGH=1)
        self.GPIO.input.return_value = 1
        self.callback = Mock()
        settings = {'pin': 22, 'period': 0.001, 'debounce': 0.1}
        self.button = Button('DUGME1', settings, self.GPIO, Mock(), 'Ana', self.callback)
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.button.run, args=(self.stop_event,))
        self.thread.start()

    def tearDown(self):
        self.stop_event.set()
        self.thread.join()

    def test_held_button_is_one_press(self):
        self.GPIO.input.return_value = 0
        time.sleep(0.1)
        self.callback.assert_called_once_with('Ana')

    def test_bouncing_contact_is_one_press(self):
        for level in [0, 1, 0, 1, 0]:
            self.GPIO.input.return_value = level
            time.sleep(0.003)
        time.sleep(0.05)
        self.callback.assert_called_once_with('Ana')

    def test_two_presses(self):
        for level in [0, 1, 0, 1]:
            self.GPIO.input.return_value = level
            time.sleep(0.15)
        self.assertEqual(self.callback.call_count, 2)

    def test_press_from_console(self):
        self.button.press()
        time.sleep(0.05)
        self.callback.assert_called_once_with('Ana')


class IrTest(unittest.TestCase):
    def test_decode_all_keys(self):
        for code, key in CODES.items():
            self.assertEqual(decode(nec_frame(code), 1000), key)

    def test_invalid_frames(self):
        self.assertIsNone(decode(None, 1000))
        self.assertIsNone(decode(nec_frame(0x00ff6897)[:20], 1000))
        self.assertIsNone(decode(nec_frame(0x12345678), 1000))

    def test_only_mapped_keys_are_answers(self):
        logger.enabled['IR'] = False
        callback = Mock()
        settings = {'pin': 17, 'period': 0.1, 'threshold_us': 1000, 'keys': {'1': 'A', '2': 'B', '3': 'C', '4': 'D'}}
        ir = IRReceiver('IR', settings, Mock(), Mock(), callback)
        ir.received('2')
        ir.received('OK')
        callback.assert_called_once_with('B')
        # iz konzole moze i slovo, prevodi se u taster
        ir.press('D')
        self.assertEqual(ir.read_key(), '4')
