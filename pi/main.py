import os
import threading

import logger
from components.button import Button
from components.buzzer import Buzzer
from components.ir import IRReceiver
from components.lcd import LCD, open_display
from components.rgb import RGB
from console import HELP, Console
from publisher import Publisher
from questions import load_questions
from quiz import Quiz
from settings import load_settings
from simulators.player import AutoPlayer


def load_gpio(settings):
    if not settings['gpio']:
        # bez simulatora, umesto RPi.GPIO ide prazna zamena
        import simulators.fake_gpio as GPIO
        return GPIO
    # port na kome slusa rpi-sim kad se program pokrece iz terminala
    os.environ.setdefault('RPI_SIM_PORT', str(settings['simulator_port']))
    import RPi.GPIO as GPIO
    GPIO.setmode(GPIO.BCM)
    return GPIO


def run_component(component, stop_event):
    try:
        component.run(stop_event)
    except (RuntimeError, OSError) as e:
        # simulator je zatvoren dok program radi, pa se gase i ostale niti
        if not stop_event.is_set():
            stop_event.set()
            print(f'{component.name}: {e}, pritisni Enter za izlaz')


def main():
    settings = load_settings()
    questions = load_questions(settings['quiz']['questions_file'])
    config = settings['components']
    for name in config:
        logger.enabled[name] = config[name]['log']

    try:
        GPIO = load_gpio(settings)
        display = open_display(int(config['LCD']['address'], 16)) if settings['gpio'] else None
    except (RuntimeError, OSError) as e:
        print(f'Nema veze sa simulatorom: {e}')
        print('Proveri da li je rpi-sim pokrenut i da li je u njemu otvorena sema iz foldera layout')
        return

    publisher = Publisher(settings)
    lcd = LCD('LCD', config['LCD'], display, publisher)
    buzzer = Buzzer('BUZZER', config['BUZZER'], GPIO, publisher)
    rgb = RGB('BRGB', config['BRGB'], GPIO, publisher)
    quiz = Quiz(settings, questions, lcd, buzzer, rgb, publisher)
    ir = IRReceiver('IR', config['IR'], GPIO, publisher, quiz.answer_received)
    buttons = []
    auto_players = []
    for number, player in enumerate(settings['players'], start=1):
        name = f'DUGME{number}'
        button = Button(name, config[name], GPIO, publisher, player, quiz.button_pressed)
        buttons.append(button)
        auto_players.append(AutoPlayer(player, settings, quiz, button, ir))

    print(HELP)
    # svaka komponenta radi u svojoj niti, a daemon znaci da nit ne sprecava gasenje programa
    mqtt_stop = threading.Event()
    mqtt_thread = threading.Thread(target=publisher.run, args=(mqtt_stop,), daemon=True)
    mqtt_thread.start()
    stop_event = threading.Event()
    threads = []
    for component in [lcd, buzzer, rgb, ir, quiz] + buttons + auto_players:
        thread = threading.Thread(target=run_component, args=(component, stop_event), daemon=True)
        thread.start()
        threads.append(thread)

    console = Console(settings, quiz, buttons, ir, lcd, buzzer, rgb, auto_players)
    try:
        console.run(stop_event)
    except (KeyboardInterrupt, EOFError):
        pass

    print('Gasenje programa')
    quiz.stop_game()
    stop_event.set()
    for thread in threads:
        thread.join(timeout=2)
    # MQTT nit se gasi poslednja, da bi poslala i poslednje poruke ostalih niti
    mqtt_stop.set()
    mqtt_thread.join(timeout=2)
    try:
        GPIO.cleanup()
    except RuntimeError:
        pass    # simulator je vec zatvoren


if __name__ == '__main__':
    main()
