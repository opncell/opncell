import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import yaml
scripts=Path(__file__).resolve().parents[2]/'opncell/src/opnsense/scripts/opncell'
sys.path.insert(0,str(scripts))
spec=importlib.util.spec_from_file_location('service_edit',scripts/'editSingleService.py')
service=importlib.util.module_from_spec(spec);spec.loader.exec_module(service)
from configuration_manager import apply_daemon_logging

class DaemonLogging(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory();self.addCleanup(temp.cleanup);self.root=Path(temp.name)
        self.directory=self.root/'usr/local/etc/open5gs';self.directory.mkdir(parents=True)
        self.original={'logger':{'file':{'path':'/var/log/opncell/mme.log'},'level':'debug'},'mme':{'s1ap':{'server':[{'address':'127.0.0.2'}]}}}
        self.path=self.directory/'mme.yaml';self.path.write_text(yaml.safe_dump(self.original));self.path.chmod(0o640)
    def test_read_save_preserves_bind_and_supports_deferred_restart(self):
        original=self.path.read_bytes();snapshot=service.configure({'server':'mmed','operation':'read'},self.root)
        self.assertTrue(snapshot['debug_logging']);self.assertEqual(original,self.path.read_bytes())
        result=service.configure({'server':'mmed','level':'info','expected':snapshot['state']},self.root)
        self.assertTrue(result['changed'])
        doc=yaml.safe_load(self.path.read_text());self.assertEqual(doc['logger']['level'],'info');self.assertEqual(doc['mme'],self.original['mme'])
        self.assertEqual(self.path.stat().st_mode & 0o777,0o640)
        service.configure({'operation':'rollback','transaction':result['transaction']},self.root)
        self.assertEqual(self.path.read_bytes(),original)
    def test_invalid_daemon_level_address_and_stale_page_do_not_write(self):
        original=self.path.read_bytes()
        for settings in ({'server':'mongod','level':'info'}, {'server':'mmed','level':'trace'}, {'server':'mmed','ip':'invalid'}, {'server':'mmed','expected':'stale','level':'info'}):
            with self.subTest(settings=settings),self.assertRaises((ValueError,KeyError)):service.configure(settings,self.root)
            self.assertEqual(self.path.read_bytes(),original)
    def test_logging_only_daemon_without_bind(self):
        (self.directory/'hss.yaml').write_text('hss: {}\n')
        snapshot=service.configure({'server':'hssd','operation':'read'},self.root)
        self.assertFalse(snapshot['bind_editable'])
        service.configure({'server':'hssd','level':'debug'},self.root)
        self.assertEqual(yaml.safe_load((self.directory/'hss.yaml').read_text())['logger']['level'],'debug')
    def test_persistent_levels_apply_independently(self):
        docs={'mme':{'logger':{'level':'debug'}},'amf':{'logger':{'level':'info'}}}
        apply_daemon_logging(docs,json.dumps({'mme':'info'}))
        self.assertEqual(docs['mme']['logger']['level'],'info')
        self.assertEqual(docs['amf']['logger']['level'],'info')
        with self.assertRaises(ValueError):apply_daemon_logging(docs,'{"mme":"trace"}')
