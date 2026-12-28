import json
import os

FOLDER = os.path.dirname(os.path.abspath(__file__))


def load_json(file_name):
    # putanja je u odnosu na folder pi, pa program moze da se pokrene odakle god
    with open(os.path.join(FOLDER, file_name), 'r', encoding='utf-8') as f:
        return json.load(f)


def load_settings(file_name='settings.json'):
    settings = load_json(file_name)
    players = settings['players']
    if not 2 <= len(players) <= 4:
        raise ValueError('U settings.json mora biti od 2 do 4 igraca')
    if len(set(players)) != len(players):
        raise ValueError('Imena igraca moraju da budu razlicita')
    return settings
