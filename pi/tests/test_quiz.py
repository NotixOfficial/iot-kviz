import threading
import time
import unittest
from unittest.mock import Mock

import logger
from quiz import Quiz

QUESTION = {
    'kategorija': 'Matematika',
    'pitanje': 'Koliko je 2+2?',
    'odgovori': {'A': '3', 'B': '4', 'C': '5', 'D': '6'},
    'tacan': 'B'
}


class SlowQuiz(Quiz):
    # citanje stanja traje duze, pa druga nit stigne da udje izmedju provere i promene
    # stanja; bez lock-a bi tada bilo prihvaceno vise pritisaka
    @property
    def state(self):
        value = self.current_state
        time.sleep(0.0005)
        return value

    @state.setter
    def state(self, value):
        self.current_state = value


class QuizTest(unittest.TestCase):
    def setUp(self):
        logger.enabled['KVIZ'] = False
        # vremena su skracena da testovi ne bi dugo trajali
        settings = {
            'players': ['Ana', 'Marko', 'Sara', 'Luka'],
            'quiz': {
                'signal_delay': [0.1, 0.15], 'buzz_limit': 0.5, 'answer_limit': 0.5, 'pause': 0.05,
                'points_correct': 10, 'points_speed': 10, 'points_wrong': 5
            }
        }
        # umesto pravih komponenti stoje objekti koji samo pamte pozive
        self.lcd, self.buzzer, self.rgb, self.publisher = Mock(), Mock(), Mock(), Mock()
        shown = threading.Event()
        shown.set()    # kao da je ceo tekst odmah prikazan
        self.lcd.show.return_value = shown
        self.quiz = SlowQuiz(settings, [QUESTION], self.lcd, self.buzzer, self.rgb, self.publisher)
        self.stop_event = threading.Event()
        self.thread = threading.Thread(target=self.quiz.run, args=(self.stop_event,))

    def tearDown(self):
        self.quiz.stop_game()
        self.stop_event.set()
        if self.thread.is_alive():
            self.thread.join()

    def start_game(self):
        self.thread.start()
        self.quiz.start_game(1)
        self.wait_state('pitanje')

    def wait_state(self, state):
        end = time.time() + 3
        while self.quiz.state != state:
            self.assertLess(time.time(), end, f'stanje je {self.quiz.state}, a ne {state}')
            time.sleep(0.001)

    def sent(self, measurement):
        # polja svih poruka jednog merenja
        return [call.args[2] for call in self.publisher.send.call_args_list if call.args[0] == measurement]

    def test_only_one_of_simultaneous_presses_is_accepted(self):
        self.quiz.question = QUESTION
        for _ in range(50):
            self.quiz.state = 'javljanje'
            self.publisher.reset_mock()
            barrier = threading.Barrier(4)

            def press(player):
                barrier.wait()    # sve niti krecu u istom trenutku
                self.quiz.button_pressed(player)

            threads = [threading.Thread(target=press, args=(player,)) for player in self.quiz.players]
            for thread in threads:
                thread.start()
            for thread in threads:
                thread.join()
            statuses = [fields['status'] for fields in self.sent('javljanje')]
            self.assertEqual(sorted(statuses), ['prihvaceno'] + 3 * ['zakljucano'])

    def test_signal_command_does_not_wait(self):
        self.quiz.settings.update(signal_delay=[5, 5], buzz_limit=5, answer_limit=5)
        self.lcd.show.return_value = threading.Event()    # pitanje se jos ispisuje
        self.start_game()
        self.quiz.give_signal()
        self.wait_state('javljanje')
        self.quiz.button_pressed('Ana')
        self.quiz.answer_received('A')
        self.wait_state('pitanje')
        time.sleep(0.1)
        self.assertEqual(self.quiz.state, 'pitanje')    # komanda je vazila samo za prvi signal

    def test_press_before_signal_loses_the_question(self):
        self.start_game()
        self.quiz.button_pressed('Ana')
        self.wait_state('javljanje')
        self.quiz.button_pressed('Ana')
        self.assertEqual(self.quiz.state, 'javljanje')
        self.quiz.button_pressed('Marko')
        self.assertEqual(self.quiz.player, 'Marko')
        self.assertEqual([f['status'] for f in self.sent('javljanje')], ['prerano', 'zakljucano', 'prihvaceno'])

    def test_no_signal_when_everyone_pressed_early(self):
        self.start_game()
        for player in self.quiz.players:
            self.quiz.button_pressed(player)
        self.wait_state('kraj')
        self.buzzer.play.assert_called_once_with('pobeda')    # signala nije bilo

    def test_remote_is_ignored_until_someone_buzzes(self):
        self.start_game()
        self.quiz.answer_received('B')
        self.wait_state('javljanje')
        self.quiz.answer_received('B')
        self.assertEqual(self.quiz.state, 'javljanje')

    def test_after_wrong_answer_others_can_buzz(self):
        self.start_game()
        self.wait_state('javljanje')
        self.quiz.button_pressed('Ana')
        self.quiz.answer_received('A')
        self.wait_state('javljanje')
        self.quiz.button_pressed('Ana')
        self.quiz.button_pressed('Marko')
        self.quiz.answer_received('B')
        self.wait_state('kraj')
        self.assertEqual(self.quiz.points['Ana'], -5)
        points = self.quiz.points['Marko']
        self.assertGreater(points, 10)
        self.assertEqual([f['tacan'] for f in self.sent('odgovor')], [0, 1])
        self.lcd.show.assert_any_call('Pobednik: Marko', f'1.Marko {points} 2.Sara 0 3.Luka 0 4.Ana -5')
        self.rgb.play_victory.assert_called_once()
        self.buzzer.play.assert_called_with('pobeda')

    def test_expired_time_is_wrong_answer(self):
        self.start_game()
        self.wait_state('javljanje')
        self.quiz.button_pressed('Ana')
        self.wait_state('pauza')
        self.quiz.answer_received('B')    # tacno, ali kasno
        self.wait_state('javljanje')
        self.assertEqual(self.quiz.points['Ana'], -5)
        self.assertEqual(self.sent('odgovor')[0]['izabrani'], '-')
        self.buzzer.play.assert_any_call('kraj_vremena')

    def test_nobody_buzzes(self):
        self.start_game()
        self.wait_state('kraj')
        self.lcd.show.assert_any_call('Tacan odgovor:', 'B: 4')
        self.assertEqual(self.sent('odgovor'), [])

    def test_faster_answer_gives_more_points(self):
        self.quiz.answer_time = 0.05
        fast = self.quiz.count_points(True)
        self.quiz.answer_time = 0.45
        slow = self.quiz.count_points(True)
        self.assertEqual((fast, slow), (19, 11))

    def test_second_start_is_ignored(self):
        self.start_game()
        self.quiz.start_game(2)
        self.assertEqual(self.quiz.count, 1)
        self.wait_state('kraj')
        time.sleep(0.05)
        self.assertEqual(self.quiz.state, 'kraj')

    def test_stop_game(self):
        self.start_game()
        self.wait_state('javljanje')
        self.quiz.stop_game()
        self.wait_state('kraj')
        self.lcd.show.assert_called_with('Partija je', 'prekinuta')
        time.sleep(0.05)
        self.quiz.start_game(1)
        self.wait_state('javljanje')    # posle prekida moze nova partija
