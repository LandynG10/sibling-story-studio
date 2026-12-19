import io
import json
import pathlib
import sys
import tempfile
import unittest
import wave

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'engine'))
import narrator


def fake_wav(seconds=1.0, rate=24000):
    buf = io.BytesIO()
    with wave.open(buf, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b'\x00\x00' * int(rate * seconds))
    return buf.getvalue()


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class Narrator(unittest.TestCase):
    def test_locked_adam_settings(self):
        self.assertEqual(narrator.VOICE, 'am_adam')
        self.assertEqual(narrator.SPEED, 0.88)

    def test_narrate_measures_timing_and_retimes(self):
        episode = {
            'id': 'test',
            'title': 'Test',
            'target_seconds': 300,
            'chapters': [
                {'age': 1, 'seconds': 150, 'narration': 'You are born on Christmas morning.'},
                {'age': 21, 'seconds': 150, 'narration': 'He finally says the words.'},
            ],
        }
        seen = []

        def opener(req, timeout=None):
            seen.append(json.loads(req.data.decode()))
            return FakeResponse(fake_wav(2.0))

        with tempfile.TemporaryDirectory() as tmp:
            result = narrator.narrate(episode, tmp, opener=opener)
            self.assertEqual(result['voice'], 'am_adam')
            self.assertAlmostEqual(result['total_seconds'], 4.35, places=2)
            self.assertTrue(all(s['voice'] == 'am_adam' and s['speed'] == 0.88 for s in seen))
            timing = json.loads((pathlib.Path(tmp) / 'timing.json').read_text())
            self.assertEqual(len(timing['chapters']), 2)
            self.assertAlmostEqual(timing['chapters'][1]['start'], 2.35, places=2)
            retimed = json.loads((pathlib.Path(tmp) / 'episode-retimed.json').read_text())
            self.assertAlmostEqual(sum(c['seconds'] for c in retimed['chapters']),
                                   retimed['target_seconds'], places=2)
            self.assertIn('adam', retimed['voice'])
            self.assertTrue((pathlib.Path(tmp) / 'adam.srt').read_text().strip())

    def test_missing_server_fails_loud(self):
        def opener(req, timeout=None):
            raise OSError('connection refused')

        with self.assertRaises(RuntimeError):
            narrator.synth('hello', opener=opener)


if __name__ == '__main__':
    unittest.main()
