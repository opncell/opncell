import importlib.util
from pathlib import Path
import sys
import types
import unittest

class Base:
    def __init__(self, filename):
        self._filename = filename
        self._line = ''
    def set_line(self, line):
        self._line = line

class ContinuationTests(unittest.TestCase):
    def test_short_and_empty_lines_are_preserved_without_crashing(self):
        package = types.ModuleType('cellular_logformat_fixture')
        package.NewBaseLogFormat = Base
        sys.modules[package.__name__] = package
        self.addCleanup(sys.modules.pop, package.__name__, None)
        path = Path(__file__).resolve().parents[2] / 'opncell/src/opnsense/scripts/syslog/logformats/opncell.py'
        spec = importlib.util.spec_from_file_location(package.__name__+'.opncell', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        parsers = [c for c in vars(module).values() if isinstance(c,type) and c is not Base and issubclass(c,Base)]
        self.assertGreater(len(parsers), 10)
        for cls in parsers:
            parser = cls('/var/log/opncell/mme.log')
            for text in ('', ' ', 'one', ' ((null):0)', 'two words', 'three short words'):
                with self.subTest(parser=cls.__name__,text=text):
                    parser.set_line(text)
                    self.assertEqual(parser.line, text.strip())
        for cls in parsers:
            if cls.__name__ == 'OpncoreMongoLogFormat':
                continue
            parser = cls('/var/log/opncell/mme.log')
            for level, severity in {'INFO':6, 'ERROR':3, 'FATAL':2, 'WARN':4, 'WARNING':4, 'DEBUG':7, 'TRACE':7}.items():
                with self.subTest(parser=cls.__name__,level=level):
                    parser.set_line('12/04 05:33:47.056: [diam] '+level+': message')
                    self.assertEqual(parser.severity, severity)
            parser.set_line(' ((null):0)')
            self.assertIsNone(parser.severity)
        mme = module.OpncoreMMELogFormat('/var/log/opncell/mme.log')
        mme.set_line('12/04 05:33:47.056: [mme] INFO: message remains intact')
        self.assertEqual(mme.line, 'message remains intact')
