import json
import queue
import time

import paho.mqtt.publish as publish

from logger import log


class Publisher:
    # skuplja poruke svih komponenti i iz svoje niti ih salje u batch-evima

    def __init__(self, settings):
        self.name = 'MQTT'
        self.pi = settings['pi']
        self.simulated = settings['simulated']
        self.mqtt = settings['mqtt']
        self.queue = queue.Queue()

    def send(self, measurement, component, fields, tags={}):
        # samo ostavlja poruku u red, pa komponenta nikad ne ceka mrezu
        message = {
            'measurement': measurement,
            'time': time.time_ns(),
            'tags': {
                'simulated': self.simulated,
                'pi': self.pi,
                'component': component,
                **tags
            },
            'fields': fields
        }
        topic = f'{self.mqtt["topic"]}/{self.pi}/{measurement}'
        # qos 1: broker potvrdjuje prijem, retain False: u bazu idu samo nove poruke
        self.queue.put((topic, json.dumps(message), 1, False))

    def run(self, stop_event):
        while not stop_event.is_set():
            batch = self.collect(stop_event)
            if batch and not self.publish(batch):
                # broker ne radi, pa poruke vracamo u red do sledeceg pokusaja
                for message in batch:
                    self.queue.put(message)
                log(self.name, f'poruka na cekanju: {self.queue.qsize()}')
                # pauza pre novog pokusaja, bar 0.1 s
                stop_event.wait(max(0.1, self.mqtt['batch_period']))
        # pre gasenja saljemo i ono sto je ostalo u redu
        rest = []
        while not self.queue.empty():
            rest.append(self.queue.get())
        if rest:
            self.publish(rest)

    def collect(self, stop_event):
        # batch je gotov kad se napuni ili kad istekne batch_period
        batch = []
        deadline = time.time() + self.mqtt['batch_period']
        while len(batch) < self.mqtt['batch_size'] and not stop_event.is_set():
            try:
                batch.append(self.queue.get(timeout=0.1))
            except queue.Empty:
                pass
            if time.time() >= deadline:
                break
        return batch

    def publish(self, batch):
        try:
            publish.multiple(batch, hostname=self.mqtt['host'], port=self.mqtt['port'])
            log(self.name, f'poslatih poruka: {len(batch)}')
            return True
        except OSError:
            log(self.name, f'broker nije dostupan, neposlatih poruka: {len(batch)}')
            return False
