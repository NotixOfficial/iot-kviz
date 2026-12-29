import json

import paho.mqtt.client as mqtt
from flask import Flask, jsonify
from influxdb_client import InfluxDBClient, Point, WritePrecision
from influxdb_client.client.write_api import SYNCHRONOUS

app = Flask(__name__)

# InfluxDB, podaci su isti kao u docker-compose.yml (baza je dostupna samo lokalno)
URL = 'http://localhost:8086'
TOKEN = 'kviz-token'
ORG = 'FTN'
BUCKET = 'kviz'
influxdb_client = InfluxDBClient(url=URL, token=TOKEN, org=ORG)
write_api = influxdb_client.write_api(write_options=SYNCHRONOUS)


def on_connect(client, userdata, flags, rc):
    # pretplata je ovde da bi vazila i kad se veza prekine pa ponovo uspostavi
    print('Povezan na MQTT broker')
    client.subscribe('kviz/#', qos=1)


def on_message(client, userdata, msg):
    try:
        data = json.loads(msg.payload.decode('utf-8'))
        save_to_db(data)
        print(msg.topic, data['tags']['component'], data['fields'])
    except Exception as e:
        # neispravna poruka ili nedostupna baza ne sme da ugasi MQTT nit
        print(f'Poruka sa {msg.topic} nije sacuvana: {e}')


def save_to_db(data):
    # poruka vec sadrzi naziv merenja, vreme, tagove i polja, pa je upis isti za sve komponente
    point = Point(data['measurement']).time(data['time'], WritePrecision.NS)
    for name, value in data['tags'].items():
        point.tag(name, value)
    for name, value in data['fields'].items():
        point.field(name, value)
    write_api.write(bucket=BUCKET, record=point)


# zbog clean_session=False broker cuva poruke i dok je server ugasen
mqtt_client = mqtt.Client(client_id='kviz-server', clean_session=False)
mqtt_client.on_connect = on_connect
mqtt_client.on_message = on_message
# ako broker padne, novi pokusaj povezivanja je najkasnije posle 5 s
mqtt_client.reconnect_delay_set(max_delay=5)
# server moze da se pokrene i pre brokera, pa se poveze kad broker proradi
mqtt_client.connect_async('localhost', 1883, 60)
mqtt_client.loop_start()


def run_query(query):
    records = []
    for table in influxdb_client.query_api().query(query):
        for record in table.records:
            records.append(record.values)
    return records


@app.route('/status', methods=['GET'])
def status():
    return jsonify({'mqtt': mqtt_client.is_connected(), 'influxdb': influxdb_client.ping()})


@app.route('/rang_lista', methods=['GET'])
def ranking():
    records = run_query(f'''from(bucket: "{BUCKET}")
        |> range(start: -30d)
        |> filter(fn: (r) => r._measurement == "poeni")
        |> last()''')
    if not records:
        return jsonify({'partija': None, 'rang_lista': []})
    # naziv partije je vreme pocetka, pa je najveci naziv poslednja partija
    game = max(record['partija'] for record in records)
    players = [{'igrac': r['igrac'], 'poeni': r['_value']} for r in records if r['partija'] == game]
    players.sort(key=lambda player: player['poeni'], reverse=True)
    return jsonify({'partija': game, 'rang_lista': players})


if __name__ == '__main__':
    # debug je iskljucen, jer bi pokrenuo jos jednog MQTT klijenta
    app.run(port=5001, debug=False)
