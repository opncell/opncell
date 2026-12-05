import json
from pathlib import Path
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'opncell/src/opnsense/scripts/opncell'))
import dashboard_metrics as d

class SampledCpu(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.directory=Path(temp.name)/'runtime'
        self.running={'mme':{'pids':[12],'starts':{'12':'Fri Dec 4 05:30:46 2026'}}}
    def sample(self,seconds,now,running=None):
        return d.sampled_cpu(self.running if running is None else running,seconds,self.directory,now)
    def test_microsecond_deltas_and_actual_interval(self):
        values,period=self.sample({'12':10},100)
        self.assertIsNone(values['mme']);self.assertIsNone(period)
        values,period=self.sample({'12':10.0015},115)
        self.assertEqual(values['mme'],0.01);self.assertEqual(period,15)
        values,period=self.sample({'12':10.0035},135)
        self.assertEqual(values['mme'],0.01);self.assertEqual(period,20)
        self.assertEqual((self.directory/'dashboard-cpu.json').stat().st_mode & 0o777,0o600)
    def test_idle_zero_and_multicore_cpu(self):
        self.sample({'12':1},10)
        self.assertEqual(self.sample({'12':1},25)[0]['mme'],0)
        self.assertEqual(self.sample({'12':31},40)[0]['mme'],200)
    def test_restart_pid_reuse_and_counter_reset_warm_up(self):
        self.sample({'12':10},100)
        reused={'mme':{'pids':[12],'starts':{'12':'new start'}}}
        self.assertIsNone(self.sample({'12':20},115,reused)[0]['mme'])
        self.assertIsNone(self.sample({'12':1},130,reused)[0]['mme'])
        self.assertEqual(self.sample({'12':2.5},145,reused)[0]['mme'],10)
    def test_new_missing_and_exited_processes(self):
        self.sample({'12':10},100)
        new={'mme':{'pids':[12,13],'starts':{'12':self.running['mme']['starts']['12'],'13':'new'}}}
        self.assertIsNone(self.sample({'12':11,'13':1},115,new)[0]['mme'])
        self.assertIsNone(self.sample({'12':12},130,new)[0]['mme'])
        self.assertEqual(self.sample({'12':13},145)[0]['mme'],6.67)
    def test_stale_or_backward_time_resets_baseline(self):
        self.sample({'12':10},100)
        self.assertIsNone(self.sample({'12':20},300)[0]['mme'])
        self.assertIsNone(self.sample({'12':21},200)[0]['mme'])
    def test_burst_queries_reuse_result_without_changing_baseline(self):
        self.sample({'12':0},100)
        expected=self.sample({'12':1.5},115)
        self.assertEqual(self.sample({'12':1.55},115.1),expected)
        self.assertEqual(self.sample({'12':2},120),expected)
        self.assertEqual(self.sample({'12':3},130)[0]['mme'],10)
    def test_batched_procstat_reads_microseconds_and_checks_command(self):
        def runner(args,**kwargs):
            self.assertEqual(args[-1],'12')
            return json.dumps({'procstat':{'rusage':{'12':{'command':'open5gs-mmed','user time':'01:02:03.000001','system time':'00:00:00.000002'}}}})
        self.assertAlmostEqual(d.read_cpu_usage(self.running,runner)['12'],3723.000003)
        with self.assertRaises(ValueError):d.cpu_seconds('00:00:nan')
    def test_corrupt_state_restarts_sampling(self):
        self.directory.mkdir();(self.directory/'dashboard-cpu.json').write_text('broken')
        self.assertIsNone(self.sample({'12':1},100)[0]['mme'])
