#!/usr/bin/python3
"""Tests without a lamp: a small stand-in answers on this computer the way the real one does (software 2.2.6).
Run: python3 -m unittest discover tests"""
import datetime as dt, importlib.machinery, importlib.util, json, os, socket, struct, sys, tempfile, threading, time, unittest
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
home = tempfile.TemporaryDirectory()
os.environ['LAMP_HOME'] = home.name
path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lamp')
loader = importlib.machinery.SourceFileLoader('lamp', path)
L = importlib.util.module_from_spec(importlib.util.spec_from_loader('lamp', loader))
loader.exec_module(L)


class FakeLamp:
    """on, brightness, colour; brightness and colour switch it on; colours are cut to 100 K."""

    def __init__(self):
        self.state, self.orders, self.on_order, self.say = [True, 70, 2600], [], None, None
        self.sock = socket.create_server(('127.0.0.1', 0))
        self.port = self.sock.getsockname()[1]
        self.thread = threading.Thread(target=self.serve, daemon=True)
        self.thread.start()

    def close(self):
        self.sock.shutdown(socket.SHUT_RDWR)  # wakes the thread; a plain close would leave it on a number the next lamp gets
        self.thread.join()
        self.sock.close()

    def serve(self):
        while True:
            try:
                c, _ = self.sock.accept()
            except OSError:
                return
            with c:
                m = json.loads(c.recv(4096))
                r = {'commandId': m['commandId'], 'deviceId': m['deviceId'], 'status': 'SUCCESS' if m['deviceId'] == 'TESTLAMP' else 'FAILED'}
                if m['commandType'] == 'EXECUTE':
                    self.orders.append(m['commands'])
                    for o in m['commands']:
                        if 'on' in o:
                            self.state[0] = o['on']
                        if 'brightness' in o:
                            self.state[:2] = True, o['brightness']
                        if 'color' in o:
                            self.state[0], self.state[2] = True, o['color']['temperature'] // 100 * 100
                    if self.on_order:
                        self.on_order(self)
                elif m['commandType'] == 'QUERY_DEVICE_STATES':
                    r['states'] = {'on': self.state[0], 'brightness': self.state[1], 'color': {'temperature': self.state[2]}}
                b = self.say or json.dumps(r).encode()
                c.sendall(struct.pack('>I', len(b)) + b)


def at(text, zone='Europe/London'):
    return dt.datetime.fromisoformat(text).replace(tzinfo=ZoneInfo(zone)).timestamp()


class Base(unittest.TestCase):
    def setUp(self):
        for f in os.listdir(home.name):
            os.remove(os.path.join(home.name, f))
        self.fake = FakeLamp()
        self.addCleanup(self.fake.close)
        L.save(home.name, 'lamp.json', {'id': 'TESTLAMP', 'host': '127.0.0.1', 'port': self.fake.port})
        self.found = {}
        real = L.find
        L.find = lambda name=None, wait=0: self.found
        self.addCleanup(setattr, L, 'find', real)

    def schedule(self, text, changed='2026-01-01 00:00'):
        p = os.path.join(home.name, 'schedule.txt')
        with open(p, 'w') as f:
            f.write('zone Europe/London\nplace 51.48 0\n' + text)
        os.utime(p, (at(changed),) * 2)

    def files(self):
        return set(os.listdir(home.name))


class Words(Base):
    def test_words(self):
        for words, state in ((['off'], [False, 70, 2600]), (['on'], [True, 70, 2600]), (['bright', '5'], [True, 5, 2600]),
                             (['warm', '0'], [True, 5, 6000]), (['warm', '50'], [True, 5, 4300]), (['warm', '2700'], [True, 5, 2700]),
                             (['toggle'], [False, 5, 2700]), (['toggle'], [True, 5, 2700])):
            L.main(words)
            self.assertEqual(self.fake.state, state, words)

    def test_wrong_words(self):
        for w in (['bright', '0'], ['bright', '101'], ['bright', 'x'], ['warm', '101'], ['warm', '6001'], ['on', 'bright'], ['frob'],
                  ['on', 'bright', '5', 'bright', '6'], ['attention'], ['toggle', 'x']):
            with self.assertRaises(L.LampError, msg=w):
                L.main(w)
        self.assertEqual(self.fake.orders, [])

    def test_lamp_refuses(self):
        L.save(home.name, 'lamp.json', {'id': 'OTHER', 'host': '127.0.0.1', 'port': self.fake.port})
        with self.assertRaisesRegex(L.LampError, 'FAILED'):
            L.main(['on'])

    def test_new_address(self):
        L.save(home.name, 'lamp.json', {'id': 'TESTLAMP', 'host': '127.0.0.9', 'port': self.fake.port})
        self.found = {'TESTLAMP': '127.0.0.1', 'OTHER': '127.0.0.8'}
        L.main(['off'])
        self.assertEqual(self.fake.state[0], False)
        self.assertEqual(L.load(home.name, 'lamp.json')['host'], '127.0.0.1')

    def test_something_else_answers_at_the_address(self):
        self.fake.say = b'<html>'
        with self.assertRaisesRegex(L.LampError, 'does not answer'):
            L.main(['on'])

    def test_mdns_answer(self):
        service, name = b'\x05_ged7\x04_tcp\x05local\0', b'\x0eGLAMP_TESTLAMP\xc0\x0c'
        d = struct.pack('>6H', 0, 0x8400, 0, 1, 0, 0) + service + struct.pack('>HHIH', 12, 1, 9, len(name)) + name
        self.assertEqual(L.lamps_in(d, '192.0.2.7'), {'TESTLAMP': '192.0.2.7'})
        for cut in range(len(d)):
            L.lamps_in(d[:cut], '192.0.2.7')
        self.assertEqual(L.lamps_in(b'\0' * 5 + b'\x01' + b'\0' * 6 + b'\xc0\x0c', 'x'), {})


class Fade(Base):
    def test_fade(self):
        L.fade(20, 0.3, 4000)
        self.assertEqual(self.fake.state, [True, 20, 4000])
        self.assertGreater(len(self.fake.orders), 3)

    def test_to_zero_and_back(self):
        L.fade(0, 0.2)
        self.assertEqual(self.fake.state, [False, 1, 2600])
        L.main(['on'])
        self.assertEqual(self.fake.state, [True, 70, 2600])

    def test_from_off(self):
        self.fake.state = [False, 70, 3000]
        L.fade(40, 0.2)
        self.assertEqual(self.fake.orders[0], [{'on': True}, {'brightness': 1}])
        self.assertEqual(self.fake.state, [True, 40, 3000])

    def test_hand_wins(self):
        self.fake.on_order = lambda f: f.state.__setitem__(1, 33) if len(f.orders) == 2 else None
        with self.assertRaisesRegex(L.LampError, 'by hand'):
            L.fade(1, 0.5)
        self.assertEqual(self.fake.state[1], 33)

    def test_odd_colour_is_left_alone(self):
        self.fake.state = [True, 70, 2634]
        L.fade(50, 0.2)
        self.assertEqual(self.fake.state, [True, 50, 2634])


class Attention(Base):
    def test_on_and_off(self):
        self.assertEqual(L.attention_on(0.2), 'signal on')
        self.assertEqual(self.fake.state, [True, 100, 6000])
        self.assertEqual(L.attention_off(0.2), 'signal off, lamp as before')
        self.assertEqual(self.fake.state, [True, 70, 2600])
        self.assertNotIn('attention.json', self.files())

    def test_cool_lamp_turns_warm(self):
        self.fake.state = [True, 100, 6000]
        L.attention_on(0)
        self.assertEqual(self.fake.state, [True, 100, 2600])

    def test_twice_keeps_the_first_state(self):
        L.attention_on(0)
        L.attention_on(0)
        L.attention_off(0)
        self.assertEqual(self.fake.state, [True, 70, 2600])

    def test_nothing_when_off(self):
        self.fake.state[0] = False
        self.assertIn('off, no signal', L.attention_on(0))
        self.assertEqual(self.fake.orders, [])

    def test_quiet_hours(self):
        self.schedule('quiet 23:00 07:00\n')
        for t, quiet in (('22:59', False), ('23:00', True), ('03:00', True), ('06:59', True), ('07:00', False)):
            self.assertEqual('quiet' in L.attention_on(0, now=at(f'2026-03-01 {t}')), quiet, t)

    def test_touch_wins(self):
        L.attention_on(0)
        self.fake.state = [True, 45, 3000]
        self.assertIn('by hand', L.attention_off(0))
        self.assertEqual(self.fake.state, [True, 45, 3000])

    def test_touch_while_coming_on(self):
        self.fake.on_order = lambda f: f.state.__setitem__(1, 33) if len(f.orders) == 2 else None
        self.assertIn('by hand', L.attention_on(0.5))
        self.assertEqual(self.fake.state[1], 33)

    def test_key_switches_off_and_brings_the_old_light_back(self):
        L.attention_on(0)
        L.main(['toggle'])
        self.assertEqual(self.fake.state, [False, 70, 2600])
        self.assertEqual(L.attention_off(0), 'no signal is on')
        L.main(['toggle'])
        self.assertEqual(self.fake.state, [True, 70, 2600])

    def test_key_while_coming_on(self):
        t = threading.Thread(target=L.attention_on, args=(1,))
        t.start()
        time.sleep(0.4)
        L.main(['toggle'])
        t.join()
        self.assertEqual(self.fake.state, [False, 70, 2600])

    def test_answered_while_coming_on(self):
        t = threading.Thread(target=L.attention_on, args=(1,))
        t.start()
        time.sleep(0.4)
        self.assertEqual(L.attention_off(0.3), 'signal off, lamp as before')
        t.join()
        self.assertEqual(self.fake.state, [True, 70, 2600])
        self.assertNotIn('attention.json', self.files())

    def test_switched_off_by_hand_then_key(self):
        L.attention_on(0)
        self.fake.state[0] = False
        L.main(['toggle'])
        self.assertEqual(self.fake.state, [True, 70, 2600])

    def test_switched_off_by_hand_then_answered_then_on(self):
        L.attention_on(0)
        self.fake.state[0] = False
        L.attention_off(0)
        self.assertEqual(self.fake.state[0], False)
        L.main(['on'])
        self.assertEqual(self.fake.state, [True, 70, 2600])

    def test_ends_by_itself(self):
        now = at('2026-03-01 12:00')
        L.tick(now=now - 60)
        L.attention_on(0, now=now)
        self.assertIsNone(L.tick(now=now + 29 * 60))
        self.assertEqual(self.fake.state[2], 6000)
        self.assertIn('signal off', L.tick(now=now + 30 * 60))
        self.assertEqual(self.fake.state, [True, 70, 2600])

    def test_ends_with_the_day(self):
        self.schedule('quiet 23:00 07:00\n07:00 on\n23:00 off\n')
        now = at('2026-03-01 22:50')
        L.tick(now=now)
        L.attention_on(0, now=now)
        self.assertEqual(L.tick(now=now + 600), 'done: Sun 23:00 off')
        self.assertEqual(self.fake.state, [False, 70, 2600])
        self.assertNotIn('attention.json', self.files())


class Schedule(Base):
    def setUp(self):
        super().setUp()
        self.schedule('07:00 on\n23:00 off\n')

    def test_a_day(self):
        L.tick(now=at('2026-03-01 06:00'))
        self.assertEqual(self.fake.orders, [])
        self.assertIsNone(L.tick(now=at('2026-03-01 06:59')))
        self.fake.state[0] = False
        self.assertEqual(L.tick(now=at('2026-03-01 07:00')), 'done: Sun 07:00 on')
        self.assertEqual(self.fake.state, [True, 70, 2600])
        self.fake.state = [False, 10, 3000]  # a hand
        n = len(self.fake.orders)
        for m in range(1, 60 * 15, 7):
            self.assertIsNone(L.tick(now=at('2026-03-01 07:00') + 60 * m))
        self.assertEqual(len(self.fake.orders), n)
        self.fake.state[0] = True
        self.assertEqual(L.tick(now=at('2026-03-01 23:00') + 5), 'done: Sun 23:00 off')
        self.assertEqual(self.fake.state, [False, 10, 3000])

    def test_after_a_break(self):
        for back, said in (('2026-03-02 09:00', 'done: Mon 07:00 on'), ('2026-03-02 23:30', 'done: Mon 23:00 off'),
                           ('2026-03-03 05:00', 'done: Mon 23:00 off'), ('2026-03-01 22:59', None)):
            L.save(home.name, 'schedule.json', {'done': at('2026-03-01 07:00')})
            self.assertEqual(L.tick(now=at(back)), said, back)

    def test_first_run_changes_nothing(self):
        self.assertIn('started', L.tick(now=at('2026-03-01 12:00')))
        self.assertIsNone(L.tick(now=at('2026-03-01 12:01')))
        self.assertEqual(self.fake.orders, [])

    def test_clock_was_wrong(self):
        L.save(home.name, 'schedule.json', {'done': at('2030-01-01 00:00')})
        L.tick(now=at('2026-03-01 06:00'))
        self.assertEqual(L.tick(now=at('2026-03-01 07:00')), 'done: Sun 07:00 on')

    def test_time_written_after_it_passed(self):
        L.tick(now=at('2026-03-01 06:00'))
        self.schedule('08:00 off\n', changed='2026-03-01 08:30')
        self.assertIsNone(L.tick(now=at('2026-03-01 08:31')))
        self.assertEqual(L.tick(now=at('2026-03-02 08:00')), 'done: Mon 08:00 off')

    def test_no_answer(self):
        seven = at('2026-03-01 07:00')
        L.tick(now=seven - 60)
        self.fake.state[0] = False
        L.save(home.name, 'lamp.json', {'id': 'TESTLAMP', 'host': '127.0.0.9', 'port': self.fake.port})
        self.assertIn('trying again', L.tick(now=seven))
        self.assertIn('trying again', L.tick(now=seven + 540))
        self.found = {'TESTLAMP': '127.0.0.1'}
        self.assertEqual(L.tick(now=seven + 541), 'done: Sun 07:00 on')
        self.assertEqual(self.fake.state[0], True)

    def test_gives_up(self):
        seven = at('2026-03-01 07:00')
        L.tick(now=seven - 60)
        L.save(home.name, 'lamp.json', {'id': 'TESTLAMP', 'host': '127.0.0.9', 'port': self.fake.port})
        said = [L.tick(now=seven + 60 * m) for m in range(12)]
        self.assertEqual([bool(s and 'trying' in s) for s in said], [True] * 10 + [False] * 2)
        self.assertIn('GAVE UP', said[10])
        self.assertIsNone(said[11])

    def test_dry(self):
        L.tick(now=at('2026-03-01 06:00'))
        self.assertEqual(L.tick(dry=True, now=at('2026-03-01 07:00')), 'would do: Sun 07:00 on')
        self.assertEqual(self.fake.orders, [])

    def test_summer_time(self):
        for day in ('2026-03-28', '2026-03-29', '2026-10-25'):
            t = L.times(at(f'{day} 00:00'), at(f'{day} 23:59'))
            self.assertEqual([dt.datetime.fromtimestamp(x[0], ZoneInfo('Europe/London')).hour for x in t], [7, 23], day)

    def test_lines(self):
        self.schedule('weekdays 7:30 on bright 80 warm 20 # up\nWeekends 09:00 on\nsunset-30 on warm 90\n')
        t = L.times(at('2026-03-06 00:00'), at('2026-03-07 23:59'))
        self.assertEqual([x[1][0:3] for x in t], [['on', 'bright', '80'], ['on', 'warm', '90'], ['on'], ['on', 'warm', '90']])
        for bad in ('25:00 on', '07:00', '07:00 frob', 'sunset+x on', 'sunset-999 on', 'zone Mars/Base', 'place x', 'quiet 23:00', '07:00 bright 0'):
            self.schedule(bad + '\n')
            with self.assertRaisesRegex(L.LampError, 'line 3', msg=bad):
                L.read_schedule()

    def test_sunset_needs_a_place(self):
        with open(os.path.join(home.name, 'schedule.txt'), 'w') as f:
            f.write('sunset on\n')
        with self.assertRaisesRegex(L.LampError, 'place'):
            L.read_schedule()

    def test_sun(self):
        # Published times for London (UTC), to the minute.
        for day, up, down in (((2026, 6, 21), '03:43', '20:21'), ((2026, 12, 21), '08:04', '15:53'), ((2026, 3, 20), '06:03', '18:14')):
            for setting, want in ((False, up), (True, down)):
                got = L.sun(dt.date(*day), 51.507, -0.128, setting)
                want = dt.datetime.combine(dt.date(*day), dt.time.fromisoformat(want), dt.timezone.utc)
                self.assertLess(abs((got - want).total_seconds()), 90, (day, setting, got))
        self.assertIsNone(L.sun(dt.date(2026, 6, 21), 78, 15))  # the sun does not set


if __name__ == '__main__':
    unittest.main()
