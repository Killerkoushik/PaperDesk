import unittest
from unittest.mock import patch
from pathlib import Path
from dashboard.__main__ import snapshot, status


class DashboardTests(unittest.TestCase):
    def test_snapshot(self):
        data = snapshot()
        self.assertEqual(len(data['rules']), 3)
        self.assertEqual(len(data['screens']), 144)
        for rule in data['rules']:
            self.assertEqual(len(rule['equity']), data['edges'][-1]+1)
            self.assertEqual(sum(t['net'] for t in rule['trades']), rule['equity'][-1]-2000)
        self.assertEqual(len(data['markets']), 3)

    def test_status_only(self):
        with patch('dashboard.__main__.socket.socket') as sock:
            client = sock.return_value.__enter__.return_value
            client.makefile.return_value.__enter__.return_value.read.return_value = '{}'
            self.assertIsNone(status(Path('.desk')))
            client.sendall.assert_called_once_with(b'status')

