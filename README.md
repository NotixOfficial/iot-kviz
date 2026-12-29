# IoT kviz

Projekat iz predmeta Inženjerstvo softvera za Internet / Web of Things, FTN Novi Sad.

Kviz za dva do četiri igrača na simuliranom Raspberry Pi uređaju. Pitanje i odgovori se ispisuju na LCD ekranu, buzzer označava kada igrači mogu da se jave, a prvi koji pritisne svoje dugme odgovara IR daljinskim. RGB sijalica pokazuje da li je odgovor tačan. Svi događaji se preko MQTT-a šalju serveru, koji ih upisuje u InfluxDB, a prikazuju se u Grafani.

Autori: Dragan Gavrić ([NotixOfficial](https://github.com/NotixOfficial)) i Stefan Nalčić ([stefann124](https://github.com/stefann124)).

```
pi/main.py  --MQTT-->  mosquitto  -->  server/server.py  -->  InfluxDB  -->  Grafana
(uređaj)               (broker)        (Flask)
```

![Šema u simulatoru](docs/simulator.png)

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
