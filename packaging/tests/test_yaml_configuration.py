import copy,importlib.util,json,pathlib,sys,tempfile,unittest,xml.etree.ElementTree as ET
from unittest.mock import Mock
ROOT=pathlib.Path(__file__).resolve().parents[2]
SCRIPTS=ROOT/'opncell/src/opnsense/scripts/opncell'
sys.path.insert(0,str(SCRIPTS))
import configuration_manager as c
import configure_epc_pool as epc
import yaml

class Overrides(unittest.TestCase):
    def test_mapping_delete_list_and_restore(self):
        base={'smf':{'mtu':1400,'dns':['a'],'keep':True}}
        patch=c.parse_overrides('smf:\n  smf:\n    mtu: null\n    dns: [b, c]\n')['smf']
        after=c.merge(base,patch)
        self.assertNotIn('mtu',after['smf']);self.assertEqual(after['smf']['dns'],['b','c'])
        changed=copy.deepcopy(after);changed['smf']['keep']=False
        restored=c.undo(base,after,changed)
        self.assertEqual(restored['smf']['mtu'],1400);self.assertFalse(restored['smf']['keep'])
        changed['smf']['dns']=['external']
        with self.assertRaises(ValueError):c.undo(base,after,changed)

    def test_rejects_unsafe_and_ambiguous_yaml(self):
        for text in ('bad: {}','smf: []','smf: {}\nsmf: {}','smf: !!python/object:x {}','smf: &x {smf: *x}','udm: {udm: {hnet: []}}'):
            with self.subTest(text=text),self.assertRaises((ValueError,yaml.YAMLError)):c.parse_overrides(text)

class Configuration(unittest.TestCase):
    def test_quoted_capacities_normalize_without_changing_other_fields(self):
        from reconfigure import normalize_capacities
        doc={'global':{'max':{'ue':'1024','peer':'64','other':'007'}},'mnc':'01'}
        normalize_capacities(doc)
        self.assertEqual(doc,{'global':{'max':{'ue':1024,'peer':64,'other':'007'}},'mnc':'01'})
        path=self.manager.directory/'upf.yaml'
        original=yaml.safe_load(path.read_text());original['global']['max']={'ue':'1024','peer':'64'}
        path.write_text(yaml.safe_dump(original))
        snapshot=self.manager.editor_snapshot(scopes=['upf'])
        self.assertEqual(self.manager.editor_changes(snapshot['text'],snapshot['state'],scopes=['upf']), '')
        plan=self.manager.plan({**self.general,'ue_pool':'','yaml_overrides':''})
        self.assertEqual(plan['documents']['upf']['global']['max'],{'ue':1024,'peer':64})
    def test_capacities_accept_non_powers_of_two_and_reject_invalid_counts(self):
        from reconfigure import render
        self.assertEqual(render({**self.general, 'ue':'1500', 'peer':'75'}, self.manager.read())['upf']['global']['max'], {'ue':1500, 'peer':75})
        for key in ('ue', 'peer'):
            for value in ('0', '-1', '1.5', '1e3', '', ' 64', True, 1.5):
                with self.subTest(key=key,value=value), self.assertRaisesRegex(ValueError, 'positive whole number'):
                    render({**self.general,key:value}, self.manager.read())
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=pathlib.Path(self.temp.name);self.manager=c.ConfigurationManager(self.root)
        self.manager.directory.mkdir(parents=True);self.manager.config.parent.mkdir()
        self.manager.config.write_text('<opnsense><interfaces><wan><if>igb0</if><ipaddr>192.0.2.2</ipaddr><subnet>24</subnet></wan><opt1><if>epc0</if><ipaddr>10.45.0.1</ipaddr><subnet>16</subnet></opt1></interfaces></opnsense>')
        for name in ('smf','upf'):
            (self.manager.directory/(name+'.yaml')).write_bytes((ROOT/'packaging/defaults/open5gs'/(name+'.yaml')).read_bytes())
        self.general={'network':'enableupf','mcc':'999','mnc':'70','tac':'1','network_name':'Test','ue':'1024','peer':'64','ue_pool':'10.46.0.0/16','yaml_overrides':'smf: {smf: {mtu: 1350}}'}
    def test_logger_repair_preserves_explicit_severity_and_other_settings(self):
        from reconfigure import repair_logging, render
        doc={'logger':{'level':'info','file':{'path':'/keep/log','timestamp':True,'level':'debug'}}}
        self.assertTrue(repair_logging(doc));self.assertEqual(doc['logger']['level'],'info')
        self.assertEqual(doc['logger']['file'],{'path':'/keep/log','timestamp':True})
        self.assertFalse(repair_logging(doc))
        docs=self.manager.read();docs['upf']['logger']['file']['level']='debug'
        rendered=render(self.general,docs)['upf']
        self.assertEqual(rendered['logger']['level'],'debug');self.assertNotIn('level',rendered['logger']['file'])
        rendered['logger']['level']='warn'
        self.assertEqual(render(self.general,{'upf':rendered})['upf']['logger']['level'],'warn')

    def test_radio_bind_defaults_and_explicit_overrides_by_topology(self):
        from reconfigure import render
        defaults = ROOT / 'packaging/ports/net-mgmt/os-cellular/files/defaults/open5gs'
        docs = {path.stem: yaml.safe_load(path.read_text()) for path in defaults.glob('*.yaml')}
        settings = {**self.general, 's1ap': '', 'ngap': '', 'sgwu_gtpu': '', 'upf_gtpu': ''}
        expected = {
            'enablefour': {'mme': ('s1ap', '127.0.0.2'), 'sgwu': ('gtpu', '127.0.0.6'), 'upf': ('gtpu', '127.0.0.7')},
            'enablefiveNSA': {'mme': ('s1ap', '127.0.0.2'), 'sgwu': ('gtpu', '127.0.0.6'), 'upf': ('gtpu', '127.0.0.7')},
            'enablefiveSA': {'amf': ('ngap', '127.0.0.5'), 'upf': ('gtpu', '127.0.0.7')},
            'enableupf': {'upf': ('gtpu', '127.0.0.7')},
        }
        for network, listeners in expected.items():
            with self.subTest(network=network):
                rendered = render({**settings, 'network': network}, docs)
                for daemon, (protocol, address) in listeners.items():
                    self.assertEqual(rendered[daemon][daemon][protocol]['server'][0]['address'], address)
                c.validate_radio_binds(network, rendered, False)
        rendered = render({**settings, 'network': 'enablefiveSA', 'ngap': '192.0.2.4',
                           'upf_gtpu': '192.0.2.5'}, docs)
        self.assertEqual(rendered['amf']['amf']['ngap']['server'][0]['address'], '192.0.2.4')
        self.assertEqual(rendered['upf']['upf']['gtpu']['server'][0]['address'], '192.0.2.5')

    def test_radio_bind_preflight_rejects_unavailable_addresses_and_port_collisions(self):
        from unittest.mock import patch
        from reconfigure import render
        docs = self.manager.read()
        with patch('socket.getaddrinfo', side_effect=OSError):
            with self.assertRaisesRegex(ValueError, 'UPF GTPU.*cannot bind locally'):
                c.validate_radio_binds('enableupf', docs, True)
        defaults = ROOT / 'packaging/ports/net-mgmt/os-cellular/files/defaults/open5gs'
        docs = {path.stem: yaml.safe_load(path.read_text()) for path in defaults.glob('*.yaml')}
        rendered = render({**self.general, 'network': 'enablefour'}, docs)
        rendered['upf']['upf']['gtpu']['server'][0]['address'] = '0.0.0.0'
        with self.assertRaisesRegex(ValueError, 'overlap on UDP port 2152'):
            c.validate_radio_binds('enablefour', rendered, False)
        rendered['upf']['upf']['gtpu']['server'][0]['port'] = 2153
        c.validate_radio_binds('enablefour', rendered, False)

    def test_editor_deployment_matches_boot_daemons_without_process_lookup(self):
        from verify_boot import NETWORKS
        from unittest.mock import patch
        for name in set().union(*map(set, NETWORKS.values())):
            (self.manager.directory/(name+'.yaml')).write_bytes((ROOT/'packaging/defaults/open5gs'/(name+'.yaml')).read_bytes())
        with patch('active_logs.active_logs',side_effect=AssertionError('Must not inspect processes')):
            for network,names in NETWORKS.items():
                with self.subTest(network=network):
                    snap=self.manager.editor_snapshot(network=network)
                    self.assertEqual(set(snap['daemons']),set(names))
                    self.assertEqual(set(yaml.safe_load(snap['text'])),set(names))
                    self.assertEqual(self.manager.editor_changes(snap['text'],snap['state'],network=network),'')
        self.assertEqual(self.manager.editor_snapshot(network='enableupf')['daemons'],['upf'])

    def test_editor_rejects_invalid_missing_and_cross_deployment_requests(self):
        with self.assertRaisesRegex(ValueError,'Unknown'):self.manager.editor_snapshot(network='invalid')
        with self.assertRaisesRegex(ValueError,'Missing'):self.manager.editor_snapshot(network='enablefour')
        snap=self.manager.editor_snapshot(network='enableupf')
        doc=yaml.safe_load(snap['text']);doc['smf']={'smf':{}}
        with self.assertRaisesRegex(ValueError,'Keep every'):self.manager.editor_changes(yaml.safe_dump(doc),snap['state'],network='enableupf')
        self.assertEqual(self.manager.editor_changes(snap['text'],snap['state'],network='enableupf'),'')

    def test_editor_shows_active_only_and_unchanged_creates_no_patch(self):
        snap=self.manager.editor_snapshot(['smf'])
        self.assertEqual(snap['daemons'],['smf'])
        self.assertEqual(self.manager.editor_changes(snap['text'],snap['state'],['smf']),'')
        self.assertIn('mtu:',snap['text'])

    def test_editor_tracks_deletion_array_changes_and_preserves_inactive_patch(self):
        xml=ET.parse(self.manager.config);model=ET.SubElement(ET.SubElement(ET.SubElement(xml.getroot(),'OPNsense'),'opncell'),'general')
        ET.SubElement(model,'yaml_overrides').text='upf: {logger: {level: debug}}'
        xml.write(self.manager.config)
        snap=self.manager.editor_snapshot(['smf']);doc=yaml.safe_load(snap['text'])
        del doc['smf']['smf']['mtu'];doc['smf']['smf']['dns']=['1.1.1.1']
        patch=c.parse_overrides(self.manager.editor_changes(yaml.safe_dump(doc),snap['state'],['smf']))
        self.assertEqual(patch['smf']['smf'],{'mtu':None,'dns':['1.1.1.1']})
        self.assertEqual(patch['upf'],{'logger':{'level':'debug'}})

    def test_editor_refuses_stale_and_removed_daemon_sections(self):
        snap=self.manager.editor_snapshot(['smf'])
        with self.assertRaisesRegex(ValueError,'Keep every'):self.manager.editor_changes('{}',snap['state'],['smf'])
        p=self.manager.directory/'smf.yaml';doc=yaml.safe_load(p.read_text());doc['smf']['mtu']=1500;p.write_text(yaml.safe_dump(doc))
        with self.assertRaisesRegex(ValueError,'changed'):self.manager.editor_changes(snap['text'],snap['state'],['smf'])

    def test_editor_hnet_references_visible_but_not_editable(self):
        p=self.manager.directory/'udm.yaml';p.write_text('udm: {hnet: [{id: 1, scheme: 2, key: /private/key}]}')
        snap=self.manager.editor_snapshot(['udm'])
        self.assertIn('/private/key',snap['text'])
        self.assertEqual(self.manager.editor_changes(snap['text'],snap['state'],['udm']),'')
        with self.assertRaisesRegex(ValueError,'Hnet'):self.manager.editor_changes(snap['text'].replace('id: 1','id: 2'),snap['state'],['udm'])

    def test_preview_pool_diff_preserves_ipv6_and_no_writes(self):
        before=(self.manager.directory/'upf.yaml').read_bytes()
        plan=self.manager.plan(self.general)
        self.assertEqual(plan['gateway'],'10.46.0.1');self.assertEqual(plan['interface'],'opt1')
        self.assertIn('10.46.0.1/32',plan['diff'])
        self.assertEqual(plan['documents']['smf']['smf']['mtu'],1350)
        self.assertEqual(plan['documents']['upf']['upf']['session'][1]['subnet'],'2001:db8:cafe::/48')
        self.assertEqual(before,(self.manager.directory/'upf.yaml').read_bytes())
    def test_apply_repeat_remove_override_rollback(self):
        first=self.manager.apply(self.general,self.manager.plan(self.general)['state'])
        self.assertEqual(first['result'],'rendered')
        second=self.manager.plan(self.general)
        self.assertEqual(second['documents'],{})
        general={**self.general,'yaml_overrides':''}
        self.manager.apply(general,self.manager.plan(general)['state'])
        smf=yaml.safe_load((self.manager.directory/'smf.yaml').read_text())
        self.assertEqual(smf['smf']['mtu'],1400)
    def test_stale_preview_and_invalid_pool_write_nothing(self):
        state=self.manager.plan(self.general)['state']
        p=self.manager.directory/'smf.yaml';data=yaml.safe_load(p.read_text());data['smf']['mtu']=1300;p.write_text(yaml.safe_dump(data))
        with self.assertRaisesRegex(ValueError,'changed since preview'):self.manager.apply(self.general,state)
        for pool in ('10.1.1.1/16','127.0.0.0/8','192.0.2.0/24','224.0.0.0/4','10.1.0.0/31','::/0'):
            with self.subTest(pool=pool),self.assertRaises(ValueError):self.manager.plan({**self.general,'ue_pool':pool})
    def test_reject_session_override_and_multiple_pools(self):
        with self.assertRaisesRegex(ValueError,'UE address pool'):self.manager.plan({**self.general,'yaml_overrides':'upf: {upf: {session: []}}'})
        p=self.manager.directory/'smf.yaml';doc=yaml.safe_load(p.read_text());doc['smf']['session'].append({'subnet':'10.99.0.0/16'});p.write_text(yaml.safe_dump(doc))
        with self.assertRaisesRegex(ValueError,'exactly one'):self.manager.plan(self.general)
    def test_file_write_failure_rolls_back(self):
        originals={p:p.read_bytes() for p in self.manager.directory.glob('*.yaml')}
        from unittest.mock import patch
        real=c.replace_yaml;calls=[]
        def fail_once(path,data):
            calls.append(path)
            if len(calls)==2:raise OSError('simulated disk write failure')
            return real(path,data)
        with patch.object(c,'replace_yaml',side_effect=fail_once),self.assertRaises(OSError):self.manager.apply(self.general)
        for path,data in originals.items():self.assertEqual(yaml.safe_load(path.read_text()),yaml.safe_load(data))
    def test_epc_command_and_pool_route(self):
        self.manager.apply(self.general)
        doc=ET.parse(self.manager.config);node=doc.getroot().find('interfaces/opt1');node.find('ipaddr').text='10.46.0.1';node.find('subnet').text='32'
        model=ET.SubElement(ET.SubElement(ET.SubElement(doc.getroot(),'OPNsense'),'opncell'),'general');ET.SubElement(model,'ue_pool').text='10.46.0.0/16';doc.write(self.manager.config)
        calls=[]
        def run(args,**kwargs):calls.append(args);return Mock(returncode=0,stdout='')
        self.assertEqual(epc.configure(self.root,run)['endpoint'],'10.46.0.1/32')
        self.assertEqual(calls[0],['/sbin/ifconfig','epc0','inet','10.46.0.1','10.46.0.1','netmask','255.255.255.255'])
        self.assertEqual(calls[-1],['/sbin/route','add','-net','10.46.0.0/16','-iface','epc0'])

if __name__=='__main__':unittest.main()
