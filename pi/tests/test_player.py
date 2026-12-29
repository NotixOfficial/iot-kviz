import threading
import time
import unittest
from itertools import repeat
from unittest.mock import Mock, patch

from simulators.player import AutoPlayer


class AutoPlayerTest(unittest.TestCase):
    def setUp(self):
        # reakcija i razmisljanje traju 0.1 s, da testovi ne bi dugo trajali
        patcher = patch('simulators.player.generate_times', return_value=repeat(0.1))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.quiz = Mock(state='pitanje', player='Ana', blocked=[], signal_time=1, question={'tacan': 'C'})
        self.button, self.ir = Mock(period=0.01), Mock()
        # auto_knowledge 1: igrac uvek zna odgovor
        settings = {'auto_players': ['Ana'], 'auto_knowledge': 1}
        self.player = AutoPlayer('Ana', settings, self.quiz, self.button, self.ir)
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.player.run, args=(self.stop_event,))
        self.thread.start()

    def tearDown(self):
        self.stop_event.set()
        self.thread.join()

    def test_presses_once_and_only_after_signal(self):
        time.sleep(0.1)
        self.button.press.assert_not_called()
        self.quiz.state = 'javljanje'
        time.sleep(0.5)
        self.button.press.assert_called_once()

    def test_does_not_press_after_auto_off(self):
        self.quiz.state = 'javljanje'
        time.sleep(0.03)
        self.player.enabled = False    # iskljucen je pre nego sto je stigao da pritisne
        time.sleep(0.3)
        self.button.press.assert_not_called()

    def test_answers_when_press_is_accepted(self):
        self.button.press.side_effect = lambda: setattr(self.quiz, 'state', 'odgovor')
        self.quiz.state = 'javljanje'
        time.sleep(0.6)
        self.ir.press.assert_called_once_with('C')
