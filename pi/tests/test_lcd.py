import queue
import threading
import unittest
from unittest.mock import Mock

import logger
from components.lcd import HOLD, LCD, visible_part
from questions import answers_text, load_questions

TEXT = 'Koji je glavni grad Australije?'


class LcdTest(unittest.TestCase):
    def start_lcd(self, period):
        logger.enabled['LCD'] = False
        lcd = LCD('LCD', {'period': period}, None, Mock())
        stop_event = threading.Event()
        thread = threading.Thread(target=lcd.run, args=(stop_event,))
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(stop_event.set)
        return lcd

    def test_short_text_does_not_move(self):
        for step in range(50):
            self.assertEqual(visible_part('Tacno!', step), 'Tacno!          ')

    def test_long_text_scrolls_to_the_end(self):
        parts = [visible_part(TEXT, step) for step in range(HOLD + len(TEXT) - 16 + 1)]
        self.assertEqual(parts[0], TEXT[:16])
        self.assertEqual(parts[-1], TEXT[-16:])
        # tekst se pomera znak po znak i uvek popunjava ceo red
        self.assertEqual(parts[HOLD + 1], TEXT[1:17])
        self.assertTrue(all(len(part) == 16 for part in parts))

    def test_all_questions_can_be_displayed(self):
        logger.enabled['LCD'] = False
        lcd = LCD('LCD', {'period': 0.2}, None, Mock())
        for question in load_questions('questions.json'):
            lcd.show(question['pitanje'], answers_text(question))
            lines, _ = lcd.queue.get()
            # LCD prikazuje samo ASCII znakove, pa nasa slova moraju da budu zamenjena
            self.assertTrue(all(line.isascii() for line in lines), lines)

    def test_shown_is_set_after_whole_text(self):
        lcd = self.start_lcd(period=0.02)
        shown = lcd.show(TEXT, 'A:1 B:2 C:3 D:4')
        self.assertFalse(shown.wait(0.1))
        self.assertTrue(shown.wait(3))

    def test_nobody_waits_for_replaced_text(self):
        # ceo tekst bi se ispisivao oko 4 sekunde
        lcd = self.start_lcd(period=0.2)
        shown = lcd.show(TEXT)
        lcd.show('Novi tekst')
        self.assertTrue(shown.wait(0.5))
