import json
import threading
import time
import unittest
from unittest.mock import patch

import logger
from publisher import Publisher


class PublisherTest(unittest.TestCase):
    def setUp(self):
        logger.enabled['MQTT'] = False
        self.publisher = Publisher({
            'pi': 'PI1', 'simulated': True,
            'mqtt': {'host': 'localhost', 'port': 1883, 'topic': 'kviz', 'batch_size': 3, 'batch_period': 0.2}
        })
        self.stop_event = threading.Event()
        self.batches = []

    def run_publisher(self, seconds):
        thread = threading.Thread(target=self.publisher.run, args=(self.stop_event,))
        thread.start()
        time.sleep(seconds)
        self.stop_event.set()
        thread.join()

    def test_message_has_topic_and_tags(self):
        self.publisher.send('dugme', 'DUGME1', {'value': 1}, {'igrac': 'Ana'})
        topic, payload, qos, retain = self.publisher.queue.get()
        message = json.loads(payload)
        self.assertEqual(topic, 'kviz/PI1/dugme')
        self.assertEqual(message['tags'], {'simulated': True, 'pi': 'PI1', 'component': 'DUGME1', 'igrac': 'Ana'})
        self.assertEqual(message['fields'], {'value': 1})
        self.assertFalse(retain)

    def test_messages_are_sent_in_batches(self):
        for i in range(7):
            self.publisher.send('buzzer', 'BUZZER', {'value': i})
        with patch('publisher.publish.multiple', side_effect=lambda batch, **_: self.batches.append(batch)):
            self.run_publisher(0.4)
        self.assertEqual([len(batch) for batch in self.batches], [3, 3, 1])

    def test_batch_is_ready_when_period_expires(self):
        for period in [0.2, 0]:
            self.publisher.mqtt['batch_period'] = period
            self.publisher.send('buzzer', 'BUZZER', {'value': 440})
            self.assertEqual(len(self.publisher.collect(self.stop_event)), 1)

    def test_rest_of_queue_is_sent_on_exit(self):
        for i in range(5):
            self.publisher.send('buzzer', 'BUZZER', {'value': i})
        self.stop_event.set()
        with patch('publisher.publish.multiple', side_effect=lambda batch, **_: self.batches.append(batch)):
            self.publisher.run(self.stop_event)
        self.assertEqual([len(batch) for batch in self.batches], [5])

    def test_nothing_is_lost_while_broker_is_down(self):
        for i in range(5):
            self.publisher.send('buzzer', 'BUZZER', {'value': i})
        attempts = []

        def multiple(batch, **_):
            attempts.append(batch)
            if len(attempts) < 3:
                raise ConnectionRefusedError
            self.batches.append(batch)

        with patch('publisher.publish.multiple', side_effect=multiple):
            self.run_publisher(1)
        values = [json.loads(message[1])['fields']['value'] for batch in self.batches for message in batch]
        self.assertEqual(sorted(values), [0, 1, 2, 3, 4])
