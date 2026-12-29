import logger
from components.buzzer import MELODIES
from components.rgb import COLORS

HELP = f'''
Komande:
  start [n]            nova partija (n je broj pitanja)
  stop                 prekida partiju
  signal               signal za javljanje odmah, bez cekanja
  dugme 1              pritisak na dugme 1
  dugme 1 2            vise dugmadi gotovo istovremeno
  ir B                 taster na daljinskom (A-D, 0-9, OK, UP...)
  tacno / netacno      igrac koji odgovara bira tacan ili pogresan odgovor
  auto on / off        simulirani igraci (auto Ana on samo za jednog)
  rgb zelena           boje: {', '.join(COLORS)}
  buzzer signal        melodije: {', '.join(MELODIES)}
  lcd tekst | tekst    ispis na ekran, | odvaja redove
  log                  koji logovi su ukljuceni
  log LCD off          logovi jedne komponente (log sve on za sve)
  stanje               stanje partije i poeni
  pomoc                ovaj spisak
  kraj                 gasi program
'''


class Console:
    def __init__(self, settings, quiz, buttons, ir, lcd, buzzer, rgb, auto_players):
        self.settings = settings
        self.quiz = quiz
        self.buttons = buttons
        self.ir = ir
        self.lcd = lcd
        self.buzzer = buzzer
        self.rgb = rgb
        self.auto_players = auto_players

    def run(self, stop_event):
        # radi u glavnoj niti i cita komande dok korisnik ne ukuca kraj
        while not stop_event.is_set():
            try:
                command, _, args = input().strip().partition(' ')
                if command == 'kraj':
                    break
                if command:
                    self.execute(command, args.strip())
            except ValueError:
                # npr. start pet, pogresna komanda ne sme da ugasi program
                print('Neispravan unos, ukucaj pomoc')

    def execute(self, command, args):
        if command == 'start':
            self.start(args)
        elif command == 'stop':
            self.quiz.stop_game()
        elif command == 'signal':
            self.quiz.give_signal()
        elif command == 'dugme':
            self.press_buttons(args.split())
        elif command == 'ir' and args:
            self.ir.press(args.upper())
        elif command in ('tacno', 'netacno'):
            self.answer(command == 'tacno')
        elif command == 'auto':
            self.set_auto(args.split())
        elif command == 'rgb' and args in COLORS:
            self.rgb.set_color(args)
        elif command == 'buzzer' and args in MELODIES:
            self.buzzer.play(args)
        elif command == 'lcd':
            line1, _, line2 = args.partition('|')
            self.lcd.show(line1.strip(), line2.strip())
        elif command == 'log':
            self.set_log(args.split())
        elif command == 'stanje':
            self.print_state()
        elif command == 'pomoc':
            print(HELP)
        else:
            print('Nepoznata komanda, ukucaj pomoc')

    def start(self, args):
        count = int(args or self.settings['quiz']['questions_per_game'])
        if 1 <= count <= len(self.quiz.questions):
            self.quiz.start_game(count)
        else:
            print(f'Broj pitanja mora biti od 1 do {len(self.quiz.questions)}')

    def press_buttons(self, numbers):
        if not numbers:
            print('Primer: dugme 1')
        for number in numbers:
            if 1 <= int(number) <= len(self.buttons):
                self.buttons[int(number) - 1].press()
            else:
                print(f'Dugmad su od 1 do {len(self.buttons)}')

    def answer(self, correct):
        if self.quiz.state != 'odgovor':
            print('Sada niko ne odgovara')
            return
        letter = self.quiz.question['tacan']
        if not correct:
            letter = 'A' if letter != 'A' else 'B'
        self.ir.press(letter)

    def set_auto(self, args):
        if args and args[-1] in ('on', 'off'):
            # bez imena se menjaju svi igraci
            name = ' '.join(args[:-1]).lower()
            for player in self.auto_players:
                if name in ('', player.name.lower()):
                    player.enabled = args[-1] == 'on'
        for player in self.auto_players:
            print(f'  {player.name}: {"on" if player.enabled else "off"}')

    def set_log(self, args):
        if len(args) == 2 and args[1] in ('on', 'off'):
            name = args[0].upper()
            for component in logger.enabled:
                if name in ('SVE', component):
                    # menja se samo ispis, komponenta i slanje podataka rade i dalje
                    logger.enabled[component] = args[1] == 'on'
        for component, enabled in logger.enabled.items():
            print(f'  {component}: {"on" if enabled else "off"}')

    def print_state(self):
        print(f'Stanje: {self.quiz.state}, partija: {self.quiz.game}')
        for player, points in self.quiz.ranking():
            print(f'  {player}: {points}')
