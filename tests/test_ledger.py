import tempfile
import unittest
from pathlib import Path
from desk.__main__ import dispatch
from desk.ledger import Ledger, initialize, durable, restore
from desk.market import D
from desk.fixtures import collect, event, encode


class Replay(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)/'test'
        initialize(self.home,"operator-test")
        self.start()

    def start(self):
        self.l = Ledger(self.home)
        self.addCleanup(self.l.close)

    def advance(self,n):
        while self.l.state['cursor']<n:
            self.l.commit('next')

    def test_demo(self):
        self.advance(len(self.l.stream))
        self.l.snapshot()
        self.assertEqual(self.l.verify()[1],self.l.head)
        books = self.l.report()['books']
        self.assertEqual(books['2000']['cash'],D('1984.72166219'))
        self.assertEqual(books['1000']['cash'],D('992.36583109'))
        self.assertEqual(books['reserve']['equity'],books['2000']['cash'])
        self.assertEqual(books['reserve']['withheld'],D('1.23259604'))
        self.assertEqual(books['2000']['skipped'],[['two','occupied']])
        evidence = self.l.evidence()
        self.assertEqual(len(evidence['intelligence']['claims']['BTC/INR transfer']),2)
        self.assertTrue(evidence['intelligence']['queue'][-1]['conflicts'])
        before = encode(self.l.state['books'])
        dispatch(self.l,'research')
        self.assertEqual(before,encode(self.l.state['books']))
        self.assertEqual(len(evidence['trades']),1)
        self.assertEqual(evidence['trades'][0]['causes'],['stop','scheduled'])

    def test_restart_and_halt(self):
        with self.assertRaises(BlockingIOError):
            Ledger(self.home)
        dispatch(self.l,'pause')
        self.l.close()
        self.start()
        for cmd in ('resume','sql','resume confirmed','withdraw','https://api.example/private'):
            self.assertIn('denied', dispatch(self.l,cmd))
        self.advance(11)
        s=self.l.state['books']['2000']
        self.assertTrue(s['manual'])
        self.assertIsNone(s['position'])
        self.assertIn(['one','entries halted'],s['skipped'])

    def test_crash_at_commit(self):
        self.advance(15)
        # Durable input written, process exits before SQLite transaction.
        _,raw,_,_=self.l.stage('next')
        durable(self.l.path(self.l.count),raw)
        self.l.close()
        self.start()
        self.assertEqual(self.l.state['cursor'],16)
        self.l.close()
        self.start()
        self.advance(18)
        self.assertEqual(len(self.l.evidence()['trades']),1)
        self.assertEqual(self.l.report()['books']['2000']['fees'],D('1.53554581'))

    def test_corruption(self):
        self.l.commit('pause')
        with self.l.db:
            self.l.db.execute("UPDATE events SET result='{}'")
        self.l.close()
        with self.assertRaises(ValueError):
            Ledger(self.home)

    def test_input_drift(self):
        self.l.close()
        p=next((self.home/'raw').glob('*-0-*.json'))
        p.chmod(0o600)
        p.write_text('{}')
        with self.assertRaises(ValueError):
            Ledger(self.home)

    def test_private_route(self):
        with self.assertRaises(ValueError):
            collect(self.home/'bad',[event('book',source='https://example.org/private')])

    def test_restore(self):
        self.assertFalse(self.l.authorize('wrong'))
        self.assertTrue(self.l.authorize('operator-test'))
        self.l.commit('next')
        self.l.snapshot()
        self.l.commit('next')
        self.l.commit('next')
        self.l.close()
        dest=self.home.parent/'recovered'
        result=restore(self.home,dest)
        self.assertEqual(result['cursor'],3)
        self.assertTrue(result['books']['2000']['manual'])
        with self.assertRaises(FileExistsError):
            restore(self.home,dest)

    def test_service(self):
        import subprocess
        import sys
        import json
        self.l.close()
        base=[sys.executable,'-m','desk','--home',str(self.home)]
        for attempt in range(2):
            with subprocess.Popen(base+['serve'],stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE,text=True) as child:
                try:
                    self.assertIn('ready',child.stdout.readline())
                    def call(name):
                        return json.loads(subprocess.check_output(base+[name],timeout=10))
                    if not attempt:
                        call('pause')
                    self.assertTrue(call('status')['books']['2000']['manual'])
                    self.assertIn('denied',call('resume'))
                    self.assertEqual(call('replay')['verified'],1)
                finally:
                    child.terminate()
