# IoT kviz

Projekat iz predmeta Inženjerstvo softvera za Internet / Web of Things, FTN Novi Sad.

Kviz za dva do četiri igrača na simuliranom Raspberry Pi uređaju. Pitanje i odgovori se ispisuju na LCD ekranu, buzzer označava kada igrači mogu da se jave, a prvi koji pritisne svoje dugme odgovara IR daljinskim. RGB sijalica pokazuje da li je odgovor tačan. Svi događaji se preko MQTT-a šalju serveru, koji ih upisuje u InfluxDB, a prikazuju se u Grafani.

Autori: Dragan Gavrić ([NotixOfficial](https://github.com/NotixOfficial)) i Stefan Nalčić ([stefann124](https://github.com/stefann124)).

```
pi/main.py  --MQTT-->  mosquitto  -->  server/server.py  -->  InfluxDB  -->  Grafana
(uređaj)               (broker)        (Flask)
```

![Šema u simulatoru](docs/simulator.png)

Dashboard u Grafani posle nekoliko partija sa simuliranim igračima:

![Dashboard u Grafani](docs/dashboard.png)

## Instalacija

Potrebni su Python 3.10+, Docker i simulator [rpi-sim](https://github.com/bandjeo/rpi-sim), koji treba da stoji pored ovog foldera.

```sh
git clone https://github.com/NotixOfficial/iot-kviz
git clone https://github.com/bandjeo/rpi-sim
cd iot-kviz
python3 -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r ../rpi-sim/requirements.txt ../rpi-sim
```

## Pokretanje

Svaki korak ide u svoj terminal, iz foldera `iot-kviz` i sa aktiviranim okruženjem.

1. Broker, baza i Grafana:

   ```sh
   docker compose -f server/docker-compose.yml up -d
   ```

2. Server:

   ```sh
   python server/server.py
   ```

3. Simulator (Wiring Lab), a zatim u njemu *Project → Open…* i `pi/layout/kviz.wiring.json`:

   ```sh
   cd ../rpi-sim
   RPI_SIM_PORT=8770 python -m rpi_sim.wiring
   ```

   U PowerShell-u: `$env:RPI_SIM_PORT=8770; python -m rpi_sim.wiring`

   Dugmad su poređana sleva nadesno, za igrače od 1 do 4, a daljinski se otvara u desnom panelu kad se klikne na IR prijemnik.

   Simulator inače sluša na portu 8765, a ovde se koristi 8770. Isti broj mora da stoji i u `pi/settings.json` (`simulator_port`).

4. Uređaj:

   ```sh
   python pi/main.py
   ```

Vizualizacija je na http://localhost:3000, a baza na http://localhost:8086 (admin / kviz-lozinka). Server odgovara na http://localhost:5001/status i http://localhost:5001/rang_lista.

Umesto koraka 4, program može da se pokrene i iz samog simulatora: *Browse…*, `pi/main.py`, pa *Run*. Komande se tada kucaju u polje ispod konzole.

Može da se koristi i glavni prozor simulatora: `RPI_SIM_PORT=8770 python -m rpi_sim`, pa *Layout → Open layout…* i `pi/layout/kviz.json`. Dugme tamo ostaje pritisnuto dok se ne klikne ponovo, pa je za igru zgodniji Wiring Lab, gde se dugme drži mišem.

Za rad bez simulatora dovoljno je `"gpio": false` u `pi/settings.json`. Tada se dugmad i daljinski koriste iz konzole ili ih pritiskaju simulirani igrači.

## Komande

| Komanda | Šta radi |
| --- | --- |
| `start [n]` | nova partija, `n` je broj pitanja |
| `stop` | prekida partiju |
| `signal` | signal za javljanje odmah, bez čekanja |
| `dugme 1` | pritisak na dugme 1 |
| `dugme 1 2` | više dugmadi gotovo istovremeno |
| `ir B` | taster na daljinskom (A do D, 0 do 9, OK, UP...) |
| `tacno`, `netacno` | igrač koji odgovara bira tačan ili pogrešan odgovor |
| `auto on`, `auto Ana off` | simulirani igrači, svi ili jedan |
| `rgb zelena` | boja RGB sijalice |
| `buzzer pobeda` | melodija na buzzeru |
| `lcd tekst \| tekst` | ispis na ekran |
| `log`, `log LCD off`, `log sve on` | pregled i uključivanje logova po komponenti |
| `stanje` | stanje partije i poeni |
| `pomoc`, `kraj` | spisak komandi, gašenje programa |

Na daljinskom tasteri 1, 2, 3 i 4 znače odgovore A, B, C i D (podešava se u `settings.json`).

## Kako radi

Partija prolazi kroz stanja `pitanje → javljanje → odgovor → pauza`:

- **pitanje**: tekst se skroluje, a ko tada pritisne dugme, gubi pravo na to pitanje
- **javljanje**: posle signala prvi pritisak prebacuje partiju u stanje `odgovor`, pa su ostala dugmad zaključana. Ako se niko ne javi za 10 sekundi, prikazuje se tačan odgovor i prelazi se na sledeće pitanje
- **odgovor**: igrač ima 10 sekundi da izabere odgovor daljinskim
- **pauza**: prikazuje se rezultat. Posle netačnog odgovora ili isteka vremena ostali dobijaju novi signal

Tačan odgovor donosi 10 poena i do 10 dodatnih za brzinu, a netačan oduzima 5.

Svaka komponenta radi u svojoj niti (`run`). Aktuatori imaju red (`queue.Queue`): ostale niti u njega samo ostave naredbu i nastavljaju dalje, a izvršava je nit aktuatora. Isto radi i MQTT nit, koja poruke iz reda šalje u batch-evima.

Stanje partije menja više niti, pa ga u klasi `Quiz` štiti `lock`, jedini u programu. Pod njim su samo provera i promena stanja, a ispis i slanje poruka su van njega. Zato od dva istovremena pritiska prolazi samo jedan, a deadlock nije moguć, jer nit ne čeka ni na šta drugo dok drži lock.

## Podešavanja

Sve je u `pi/settings.json`:

| Podešavanje | Značenje |
| --- | --- |
| `pi`, `players` | naziv Raspberry Pi uređaja i imena igrača (2 do 4) |
| `gpio`, `simulator_port` | da li se koristi rpi-sim i na kom portu sluša |
| `simulated` | tag koji se šalje uz svaku poruku, označava da podaci nisu sa pravog uređaja |
| `auto_players`, `auto_knowledge` | igrači koje od početka vodi računar i verovatnoća da znaju odgovor |
| `mqtt` | broker, početak topica i batch: šalje se kad se skupi `batch_size` poruka ili istekne `batch_period` sekundi |
| `quiz` | broj pitanja, vremena u sekundama i poeni |
| `components` | za svaku komponentu pinovi, period, pragovi i da li se ispisuju logovi (`log`) |

Značenje perioda (`period`, u sekundama) zavisi od komponente: za dugmad i IR to je vreme između dva čitanja ulaza, za LCD vreme između dva koraka skrolovanja, za RGB trajanje jedne boje u pobedničkoj sekvenci, a za buzzer vreme između dve provere da li se program gasi. Pragovi su `debounce` (najmanji razmak između dve promene dugmeta, u sekundama) i `threshold_us` (granica između nule i jedinice u IR signalu, u mikrosekundama).

U `pi/questions.json` je 30 pitanja iz 6 kategorija. Mogu da se menjaju i dodaju, a program pri pokretanju proverava da ih ima najmanje 20.

## Podaci

Poruke idu na topic `kviz/<PI>/<merenje>`. Svaka ima vreme nastanka, pa slanje u batch-evima ne menja redosled u bazi:

```json
{
  "measurement": "odgovor",
  "time": 1798560030000000000,
  "tags": {"simulated": true, "pi": "PI1", "component": "KVIZ", "partija": "2026-12-29 17:00:01",
           "igrac": "Ana", "pitanje": "Koliko žica ima violina?", "kategorija": "Muzika i film"},
  "fields": {"izabrani": "A", "tacan": 1, "vreme_reakcije": 0.64, "vreme_odgovora": 2.31, "poeni": 18}
}
```

| Merenje | Komponenta | Polja |
| --- | --- | --- |
| `dugme` | DUGME1 do DUGME4 | `value`: 1 pritisnuto, 0 pušteno |
| `ir` | IR | `value`: taster |
| `lcd` | LCD | `value`: tekst oba reda |
| `buzzer` | BUZZER | `value`: frekvencija u Hz, 0 kad je isključen |
| `rgb` | BRGB | `value`: boja |
| `javljanje` | KVIZ | `status` (prihvaceno, prerano, zakljucano), `vreme_reakcije` |
| `odgovor` | KVIZ | `izabrani`, `tacan`, `vreme_reakcije`, `vreme_odgovora`, `poeni` |
| `poeni` | KVIZ | `value`: ukupni poeni igrača |

Merenja `javljanje`, `odgovor` i `poeni` imaju i tagove `partija` i `igrac`, a prva dva još `pitanje` i `kategorija`.

Dok broker nije dostupan, poruke čekaju u redu i šalju se kad ponovo proradi.

## Šta može da se isproba

Da ispis bude pregledniji, prvo `log sve off`, pa `log KVIZ on`. Logovi ostalih komponenti mogu da se uključe po potrebi.

| Šta se vidi | Komande |
| --- | --- |
| Skrolovanje pitanja i signal za javljanje | `start 5` |
| Pritisak pre signala | `dugme 1` dok se pitanje ispisuje, pa opet posle signala |
| Prihvata se samo jedan od istovremenih pritisaka | posle signala `dugme 2 3 4` |
| Netačan odgovor, ostali mogu da se jave | `netacno`, sačekati novi signal, pa dugme jednog od preostala dva igrača |
| Istek vremena | taj igrač ne odgovara 10 sekundi |
| Tačan odgovor | novi signal, dugme poslednjeg igrača, posle 5 sekundi `tacno` (oko 15 poena) |
| Brži odgovor nosi više poena, pobednička sekvenca, rang lista | `stop`, `start 1`, `signal`, `dugme 1`, odmah `tacno` (oko 19 poena) |
| Aktuatori i senzori iz konzole | `log sve on`, `rgb plava`, `buzzer pobeda`, `lcd Zdravo \| svima`, `ir OK`, pa opet `log sve off` i `log KVIZ on` |
| Logovi u toku rada | `log`, `log DUGME1 on`, `dugme 1`, `log DUGME1 off` |
| Batch-evi i rad bez brokera | `log MQTT on`, u drugom terminalu `docker stop kviz-mosquitto`, u konzoli `buzzer pobeda`, pa u drugom terminalu `docker start kviz-mosquitto` |
| Simulirani igrači | `auto on`, `start 5` |
| Podaci i vizualizacija | u toku te partije http://localhost:3000 (rang lista, kretanje poena, reakcija po igraču, tačnost po kategoriji, najteža pitanja, svaka komponenta) i http://localhost:5001/rang_lista |

## Testovi

```sh
cd pi
python -m unittest
```

## Podela posla

| | Dragan Gavrić | Stefan Nalčić |
| --- | --- | --- |
| Uređaj | podešavanja, logovi, konzola i glavni program (`settings`, `logger`, `console`, `main`) | logika kviza (`quiz`), pitanja (`questions`) |
| Komponente | dugmad, IR prijemnik, `fake_gpio` | LCD, buzzer, RGB |
| Simulacija | raspored i šema za simulator | simulirani igrači (`simulators/player`) |
| Server | MQTT nit (`publisher`), Flask server, docker-compose | Grafana dashboard |
| Testovi | `test_sensors`, `test_publisher` | `test_quiz`, `test_lcd`, `test_player` |

Drajveri u `pi/lcd1602` su preuzeti sa vežbi.
