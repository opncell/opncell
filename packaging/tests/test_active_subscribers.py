from pathlib import Path
import sys,tempfile,unittest,json
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'opncell/src/opnsense/scripts/opncell'))
import active_subscribers as a

class ActiveSubscribers(unittest.TestCase):
    def test_live_identity_states_and_whitelisted_output(self):
        items=[{'supi':'imsi-001010000000001','mm_state':'registered','cm_state':'idle','enb':{'enb_id':1},'pdn':[{'apn':'internet'}],'security':{'secret':'never expose'}},
               {'supi':'001010000000002','mm_state':'registered','cm_state':'connected','pdn':[]},
               {'supi':'suci-unknown','cm_state':'connected'}]
        rows=a.normalize(items,'mme')
        self.assertEqual([r['imsi'] for r in rows],['001010000000001','001010000000002'])
        self.assertEqual(rows[0]['connection'],'idle');self.assertEqual(rows[0]['registration'],'registered')
        self.assertEqual(rows[0]['networks'],'internet');self.assertEqual(rows[0]['sessions'],1)
        self.assertNotIn('secret',json.dumps(rows));self.assertNotIn('security',json.dumps(rows))
    def test_connection_is_not_assumed_to_mean_registration(self):
        rows=a.normalize([{'supi':'001010000000001','cm_state':'connected'}],'amf')
        self.assertEqual(rows[0]['registration'],'unknown')
    def test_paging_and_dedup_keep_connected_context(self):
        item={'supi':'001010000000001','mm_state':'registered','cm_state':'idle'}
        responses=[{'items':[item],'pager':{'next':'/ue-info?page=1'}},{'items':[{**item,'cm_state':'connected'}],'pager':{}}]
        urls=[]
        def fetch(url):urls.append(url);return responses.pop(0)
        rows=a.normalize(a.fetch_pages('http://127.0.0.2:9090',fetch),'mme')
        self.assertEqual(len(rows),1);self.assertEqual(rows[0]['connection'],'connected')
        self.assertIn('page=1',urls[1]);self.assertIn('page_size=100',urls[1])
    def test_repeat_page_and_bad_response_are_refused(self):
        payload={'items':[{'supi':'001010000000001'}],'pager':{'next':'yes'}}
        with self.assertRaises(ValueError):a.fetch_pages('http://127.0.0.2',lambda url:payload)
        with self.assertRaises(ValueError):a.fetch_pages('http://127.0.0.2',lambda url:{'wrong':[]})
    def test_real_source_selection_and_idle_registration(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);(root/'conf').mkdir();directory=root/'usr/local/etc/open5gs';directory.mkdir(parents=True)
            (root/'conf/config.xml').write_text('<opnsense><OPNsense><opncell><general><enablefour>1</enablefour></general></opncell></OPNsense></opnsense>')
            (directory/'mme.yaml').write_text('mme: {metrics: {server: [{address: 127.0.0.2, port: 9090}]}}')
            result=a.collect(root,lambda url:{'items':[{'supi':'001010000000001','mm_state':'registered','cm_state':'idle'}],'pager':{}})
            self.assertEqual(result['registered'],1);self.assertEqual(result['connected'],0);self.assertEqual(result['source'],'MME')
            self.assertTrue(result['observed_at'].endswith('+00:00'))
