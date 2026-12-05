<?php
$fixture = '';
$owner = 'open5gs-upfd';
function shell_safe($command, ...$args) {
    global $fixture, $owner;
    return str_starts_with($command, '/sbin/ifconfig') ? $fixture : $owner;
}
require __DIR__ . '/../../opncell/src/etc/inc/plugins.inc.d/opncell.inc';
$up = "epc0: flags=1008051<UP,POINTOPOINT,RUNNING,MULTICAST,LOWER_UP> metric 0 mtu 1500\n\tOpened by PID 123\n";
$cases = [
    [$up, 'open5gs-upfd', true],
    [str_replace('UP,', '', $up), 'open5gs-upfd', false],
    [str_replace('RUNNING,', '', $up), 'open5gs-upfd', false],
    [str_replace('Opened by PID 123', '', $up), 'open5gs-upfd', false],
    [$up, 'other-process', false],
    [$up, '', false],
    ['', 'open5gs-upfd', false],
];
foreach ($cases as [$fixture, $owner, $expected]) {
    $devices = opncell_devices();
    if ((!empty($devices)) !== $expected) throw new RuntimeException('Incorrect EPC registration');
    if ($expected && ($devices[0]['names'] !== ['epc0'=>['descr'=>'epc0']] || $devices[0]['spoofmac'] !== false)) throw new RuntimeException('Unexpected metadata');
}
echo "PASS: EPC registered only when UP, RUNNING and owned by UPF (7 cases)\n";
