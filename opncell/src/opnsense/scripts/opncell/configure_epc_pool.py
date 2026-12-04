#!/usr/local/bin/python3
"""Synchronize the UPF-created EPC endpoint with the saved managed UE pool."""
import ipaddress
import json
from pathlib import Path
import subprocess
import xml.etree.ElementTree as ET
import yaml
from configuration_manager import pool_network, session_row

def configure(root=Path('/'), run=subprocess.run):
    config=ET.parse(root/'conf/config.xml').getroot()
    pool=config.findtext('./OPNsense/opncell/general/ue_pool','').strip()
    if not pool:return {'result':'ok','message':'Existing unmanaged EPC address retained'}
    network=pool_network(pool);gateway=str(network.network_address+1)
    epc=[node for node in config.find('interfaces') if node.findtext('if')=='epc0']
    if len(epc)!=1 or epc[0].findtext('ipaddr')!=gateway or epc[0].findtext('subnet')!='32':
        raise ValueError('Saved EPC endpoint does not match the managed UE pool')
    doc=yaml.safe_load((root/'usr/local/etc/open5gs/upf.yaml').read_text())
    row=session_row(doc,'upf')
    if row.get('gateway')!=gateway or row.get('subnet')!=str(network):
        raise ValueError('UPF session settings do not match the managed UE pool')
    def command(args):
        result=run(args,capture_output=True,text=True,timeout=15)
        if result.returncode:raise ValueError('EPC configuration command failed: '+args[0])
        return result.stdout
    command(['/sbin/ifconfig','epc0','inet',gateway,gateway,'netmask','255.255.255.255'])
    routes=command(['/usr/bin/netstat','-rn','-f','inet'])
    found=False
    for line in routes.splitlines():
        fields=line.split()
        if not fields:continue
        try:destination=ipaddress.ip_network(fields[0],strict=False)
        except ValueError:continue
        if destination==network:
            if 'epc0' not in fields:raise ValueError('UE pool route belongs to another interface')
            found=True
    if not found:command(['/sbin/route','add','-net',str(network),'-iface','epc0'])
    return {'result':'ok','pool':str(network),'endpoint':gateway+'/32'}

if __name__=='__main__':
    try:print(json.dumps(configure()))
    except Exception as error:print(json.dumps({'result':'failed','message':str(error)}));raise SystemExit(1)
