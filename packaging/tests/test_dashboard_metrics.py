import json
import io
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'opncell/src/opnsense/scripts/opncell'))
import dashboard_metrics as d

class DashboardMetrics(unittest.TestCase):
    def test_failed_daemons_match_deployment_and_do_not_include_unused(self):
        running={scope:{} for scope in d.NETWORKS['enablefour']}
        running['mongod']={}
        self.assertEqual(d.daemon_health('enablefour',running),(0,[]))
        del running['mme']
        self.assertEqual(d.daemon_health('enablefour',running),(1,['open5gs-mmed']))
        self.assertEqual(d.daemon_health('enableupf',{'upf':{},'mongod':{}}),(0,[]))
        self.assertEqual(d.daemon_health(None,running),(None,[]))

    def test_memory_snapshot_groups_processes_and_ignores_zombies(self):
        data=d.processes('12 Is 1024 4096 Fri Dec 4 05:30:46 2026 /usr/local/bin/open5gs-mmed\n13 S 256 512 Fri Dec 4 05:30:46 2026 open5gs-mmed\n14 Z 999 999 Fri Dec 4 05:30:46 2026 mongod\n15 S 50 100 Fri Dec 4 05:30:46 2026 unrelated\n16 S 20 30 Fri Dec 4 05:30:46 2026 mongod')
        self.assertEqual(data['mme']['rss_bytes'],1280*1024)
        self.assertEqual(data['mme']['pids'],[12,13])
        self.assertIsNone(data['mme']['cpu_percent'])
        self.assertEqual(set(data),{'mme','mongod'})
        self.assertEqual(data['mongod']['rss_bytes'],20*1024)
    def test_only_wanted_finite_nonnegative_gauges(self):
        data=d.parse_metrics('# HELP enb count\nenb 0\nenb_ue 2\nother 9\n',{'enb','enb_ue'})
        self.assertEqual(data['enb'][0]['value'],0)
        self.assertNotIn('other',data)
        for value in ('NaN','+Inf','-1','1.5'):
            with self.assertRaises(ValueError):d.parse_metrics('enb '+value,{'enb'})
        with self.assertRaises(ValueError):d.parse_metrics('enb 1\nenb 2',{'enb'})
    def test_slice_series_stay_separate(self):
        name='fivegs_amffunction_rm_registeredsubnbr'
        rows=d.parse_metrics(name+'{plmnid="00101",snssai="1-000001"} 2\n'+name+'{plmnid="00101",snssai="1-000002"} 2',{name})[name]
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]['labels']['plmnid'],'00101')
    def test_bad_gauge_does_not_hide_other_metrics(self):
        with tempfile.TemporaryDirectory() as temp:
            directory=Path(temp)
            (directory/'smf.yaml').write_text('smf: {metrics: {server: [{address: 127.0.0.4, port: 9090}]}}')
            opener=Mock()
            opener.open.return_value=io.BytesIO(b'ues_active 2\ngtp2_sessions_active -1\n')
            with patch.object(d.urllib.request,'build_opener',return_value=opener):
                result=d.collect_scope(directory,'smf')
            self.assertEqual(result['status'],'ok')
            self.assertEqual(result['gauges']['ues_active'][0]['value'],2)
            self.assertEqual(result['invalid_gauges'],['gtp2_sessions_active'])
    def test_upf_session_gauge_is_selected(self):
        rows=d.parse_metrics('fivegs_upffunction_upf_sessionnbr 2',d.NAMES['upf'])
        self.assertEqual(rows['fivegs_upffunction_upf_sessionnbr'][0]['value'],2)

    def test_metrics_targets_must_be_loopback_literals(self):
        def doc(addr,port=9090):return {'mme':{'metrics':{'server':[{'address':addr,'port':port}]}}}
        self.assertEqual(d.metrics_url(doc('127.0.0.2'),'mme'),'http://127.0.0.2:9090/metrics')
        self.assertEqual(d.metrics_url(doc('::1'),'mme'),'http://[::1]:9090/metrics')
        for address in ('192.0.2.1','localhost','127.0.0.1.example.com','http://example.com'):
            self.assertIsNone(d.metrics_url(doc(address),'mme'))
        self.assertIsNone(d.metrics_url(doc('127.0.0.1',0),'mme'))
    def test_collection_preserves_unavailable_vs_zero(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'conf').mkdir()
            (root/'conf/config.xml').write_text('<opnsense><OPNsense><opncell><general><enablefour>1</enablefour></general></opncell></OPNsense></opnsense>')
            with patch.object(d,'collect_scope',return_value={'status':'unavailable','gauges':{}}):
                result=d.collect(root,'12 S 100 200 Fri Dec 4 05:30:46 2026 open5gs-mmed')
            self.assertEqual(result['network'],'enablefour')
            self.assertIsNone(result['cpu_sum_percent'])
            self.assertEqual(result['metrics']['mme']['status'],'unavailable')
            self.assertEqual(result['metrics']['smf']['status'],'stopped')
            self.assertIsNone(next(row for row in result['daemons'] if row['scope']=='smf')['rss_bytes'])
            self.assertTrue(result['collected_at'].endswith('+00:00'))
            json.dumps(result,allow_nan=False)
