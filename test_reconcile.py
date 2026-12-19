import shutil
import tempfile
import unittest
from pathlib import Path

from reconcile import ROOT, read, run


class Campaign(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root/'sample'
        shutil.copytree(ROOT/'data/sample', self.src)
        self.a, self.b = self.src/'batch_01', self.src/'batch_02'
        self.out = self.root/'runs'

    def test_cases(self):
        first = run(self.a,self.out)
        second = run(self.b,self.out,first)
        for folder, suffix, total in [(first,'','40'),(second,'_2','70')]:
            actual = {x['user_id']:x for x in read(folder/'eligibility_detail.csv')}
            for row in read(ROOT/'tests/expected/cases.csv'):
                for key in ('status','reason','reward_usdt'):
                    self.assertEqual(actual[row['user_id']][key],row[key+suffix])
            self.assertEqual(read(folder/'overview.csv')[0]['total_usdt'],total)
            self.assertEqual(len(read(folder/'review.csv')),2)
            self.assertEqual(actual['U003']['first_fill_id'],'F003')
            self.assertEqual(actual['U004']['eligible_volume'],'8000')
        self.assertEqual([(x['changed_ids'],x['delta_usdt']) for x in read(second/'changes.csv')],
                         [('F106','10'),('D017','20')])
        before = {p:p.read_bytes() for p in second.iterdir()}
        run(self.b,self.out,first)
        self.assertEqual(before,{p:p.read_bytes() for p in second.iterdir()})

    def test_missing(self):
        first = run(self.a,self.out)
        before = (first/'overview.csv').read_bytes()
        (self.b/'trades.csv').unlink()
        with self.assertRaises(FileNotFoundError):
            run(self.b,self.out,first)
        self.assertFalse((self.out/self.b.name/'COMPLETE').exists())
        self.assertEqual(before,(first/'overview.csv').read_bytes())

    def test_empty(self):
        f = self.a/'trades.csv'
        f.write_text(f.read_text().splitlines()[0]+'\n')
        m = self.a/'batch_manifest.csv'
        m.write_text(m.read_text().replace('trades.csv,success,7','trades.csv,success,0'))
        self.assertEqual(read(run(self.a,self.out)/'approvals.csv'),[])

    def test_cutoff(self):
        f = self.b/'deposits.csv'
        f.write_text(f.read_text().replace('04T10:01','05T10:01'))
        self.assertEqual(read(run(self.b,self.out)/'eligibility_detail.csv')[-1]['reason'],'await_deposit')

    def test_window(self):
        m = self.a/'batch_manifest.csv'
        m.write_text(m.read_text().replace('03T18','08T18'))
        f = self.a/'trades.csv'
        f.write_text(f.read_text().replace('03T11','08T09'))
        rows = read(run(self.a,self.out)/'eligibility_detail.csv')
        self.assertEqual(rows[0]['reason'],'fill_window')
        self.assertEqual(rows[-2]['reason'],'no_fill')
        self.assertEqual(rows[-1]['reason'],'no_deposit')

    def test_start_and_strict_order(self):
        f = self.a/'deposits.csv'
        f.write_text(f.read_text().replace('03T10:00','01T09:00',1))
        self.assertEqual(read(run(self.a,self.out)/'eligibility_detail.csv')[0]['reason'],'top')
        f.write_text(f.read_text().replace('01T09:00','03T11:00',1).replace('03T10:01','03T11:01',1))
        self.assertEqual(read(run(self.a,self.out)/'eligibility_detail.csv')[0]['reason'],'fill_order')
