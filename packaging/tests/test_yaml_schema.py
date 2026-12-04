import pathlib,sys,unittest
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'opncell/src/opnsense/scripts/opncell'))
import yaml_schema as s

class Schema(unittest.TestCase):
    def test_amf_slice_differentiator_is_known(self):
        result=s.analyze('amf: {amf: {plmn_support: [{s_nssai: [{sst: 1, sd: "000001"}]}]}}')
        self.assertTrue(result['valid'],result)
        self.assertEqual(result['diagnostics'],[])
    def test_multi_daemon_valid_and_delete(self):
        result=s.analyze('smf: {smf: {mtu: 1400, dns: [1.1.1.1, 9.9.9.9]}}\namf: {amf: {network_name: {short: Core}}}\nupf: {logger: {level: info}}')
        self.assertTrue(result['valid'],result);self.assertEqual(result['diagnostics'],[])
        self.assertTrue(s.analyze('smf: {smf: {mtu: null}}')['valid'])
    def test_invalid_types_enum_ranges_and_lines(self):
        for text in ('smf: {smf: {mtu: "1400"}}','upf: {logger: {level: noisy}}','upf: {global: {max: {ue: 0}}}','upf: {global: {max: {ue: true}}}','smf: {smf: {dns: [null]}}'):
            result=s.analyze(text);self.assertFalse(result['valid'],text)
        result=s.analyze('smf:\n  smf:\n    mtu: "bad"\n')
        self.assertEqual(result['diagnostics'][0]['line'],2)
        self.assertEqual(result['diagnostics'][0]['path'],['smf','smf','mtu'])
    def test_legacy_quoted_capacity_limits(self):
        self.assertTrue(s.analyze('mme: {global: {max: {ue: "1024", peer: "64"}}}')['valid'])
        for value in ('"0"', '"bad"', 'true'):
            self.assertFalse(s.analyze('mme: {global: {max: {ue: '+value+'}}}')['valid'])

    def test_misplaced_logger_level_is_rejected(self):
        result=s.analyze('mme: {logger: {file: {level: debug}}}')
        self.assertFalse(result['valid']);self.assertIn('Use logger.level',result['diagnostics'][0]['message'])

    def test_unknown_field_warns_and_preserves(self):
        result=s.analyze('smf: {smf: {future_option: {enabled: true}}}')
        self.assertTrue(result['valid']);self.assertEqual(result['diagnostics'][0]['severity'],'warning')
    def test_syntax_does_not_echo_secrets(self):
        result=s.analyze('smf: [secret-example-that-must-not-appear')
        self.assertFalse(result['valid']);self.assertNotIn('secret-example',str(result['diagnostics']))
    def test_backend_refuses_invalid_known_field(self):
        from test_yaml_configuration import Configuration
        fixture=Configuration();fixture.setUp();self.addCleanup(fixture.doCleanups)
        general={**fixture.general,'yaml_overrides':'smf: {smf: {mtu: wrong}}'}
        with self.assertRaisesRegex(ValueError,'Expected integer'):fixture.manager.plan(general)
    def test_backend_returns_unknown_warnings(self):
        from test_yaml_configuration import Configuration
        fixture=Configuration();fixture.setUp();self.addCleanup(fixture.doCleanups)
        plan=fixture.manager.plan({**fixture.general,'yaml_overrides':'smf: {smf: {future_option: true}}'})
        self.assertEqual(plan['warnings'][0]['severity'],'warning')
        self.assertTrue(plan['documents']['smf']['smf']['future_option'])
