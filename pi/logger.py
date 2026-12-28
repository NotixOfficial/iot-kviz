from datetime import datetime

# naziv komponente -> da li se ispisuju njeni logovi
# pocetne vrednosti su iz settings.json, a menjaju se komandom log
enabled = {}


def log(component, text):
    if enabled.get(component, True):
        now = datetime.now().strftime('%H:%M:%S.%f')[:-3]
        # novi red je deo teksta, da se ispisi iz vise niti ne bi izmesali
        print(f'[{now}] {component}: {text}\n', end='')
