import random
import time


def generate_times(initial, step, low, high):
    # vreme se menja malo po malo i ostaje u granicama koje su realne za coveka
    value = initial
    while True:
        value = value + random.uniform(-step, step)
        value = max(low, min(value, high))
        yield value


class AutoPlayer:
    # igrac koga vodi racunar: posle signala pritisne dugme, pa daljinskim posalje odgovor

    def __init__(self, player, settings, quiz, button, ir):
        self.name = player
        self.enabled = player in settings['auto_players']
        self.knowledge = settings['auto_knowledge']
        self.quiz = quiz
        self.button = button
        self.ir = ir

    def run(self, stop_event):
        reactions = generate_times(0.7, 0.2, 0.4, 1.0)
        answer_times = generate_times(4, 1, 1.5, 11)
        last_signal = 0
        while not stop_event.is_set():
            # svaki signal se obradi samo jednom
            if not self.enabled or self.quiz.state != 'javljanje' or self.quiz.signal_time == last_signal:
                time.sleep(0.02)
                continue
            last_signal = self.quiz.signal_time

            stop_event.wait(next(reactions))
            if not self.enabled or self.quiz.state == 'pitanje' or self.name in self.quiz.blocked:
                continue    # iskljucen je, pocelo je novo pitanje ili je vec pogresio
            # pritiska i ako ga je neko pretekao, tada je dugme zakljucano
            self.button.press()
            time.sleep(self.button.period + 0.1)    # dok nit dugmeta ne obradi pritisak

            if self.is_answering():
                stop_event.wait(next(answer_times))
                # dok je razmisljao, vreme je moglo da istekne ili partija da se prekine
                if self.is_answering() and self.quiz.signal_time == last_signal:
                    self.ir.press(self.choose_letter())

    def is_answering(self):
        return self.enabled and self.quiz.state == 'odgovor' and self.quiz.player == self.name

    def choose_letter(self):
        # knowledge je verovatnoca da igrac zna odgovor
        correct = self.quiz.question['tacan']
        if random.random() < self.knowledge:
            return correct
        return random.choice([letter for letter in 'ABCD' if letter != correct])
