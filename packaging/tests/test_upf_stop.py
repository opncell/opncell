from pathlib import Path
import subprocess,unittest
SCRIPT=Path(__file__).resolve().parents[2]/'opncell/src/etc/rc.d/epcupfd'
class UpfStop(unittest.TestCase):
    def stop(self, mocks):
        body=SCRIPT.read_text().split('epcupfd_stop(){',1)[1].split('\nrun_rc_command',1)[0]
        script='service_name=upfd\nepcupfd_refresh_interfaces(){ echo refreshed-interface-status; };\n'+mocks+'\nepcupfd_stop(){'+body+'\nepcupfd_stop\n'
        return subprocess.check_output(['sh'],input=script,text=True)
    def test_stopped_service_has_no_kill_and_safe_cleanup(self):
        output=self.stop('pgrep(){ return 1; }; kill(){ echo unsafe-kill; }; rm(){ echo cleanup "$@"; }')
        self.assertNotIn('unsafe-kill',output);self.assertIn('Stopping',output);self.assertIn('cleanup -f',output)
        self.assertEqual(output.count('refreshed-interface-status'),1)
    def test_graceful_term_without_force(self):
        output=self.stop('pgrep(){ echo 123; }; kill(){ case "$1" in -TERM) echo term;; -0) return 1;; *) echo force;; esac; }; sleep(){ :; }; rm(){ :; }; grep(){ return 1; }')
        self.assertIn('term',output);self.assertNotIn('force',output)
    def test_stubborn_process_has_bounded_wait(self):
        output=self.stop('pgrep(){ echo 123; }; kill(){ echo "signal $1 $2"; }; sleep(){ echo waited; }; rm(){ :; }')
        self.assertEqual(output.count('waited'),10);self.assertIn('signal -KILL 123',output)
