#!/usr/local/bin/python3
"""Preview and transactionally apply persistent YAML overrides and the default UE pool."""
import copy
import difflib
import fcntl
import hashlib
import ipaddress
import json
import math
import socket
import subprocess
import tempfile
import os
from pathlib import Path
import re
import stat
import sys
import time
import uuid
import xml.etree.ElementTree as ET
import yaml
from atomic_yaml import replace_yaml

DAEMONS = ('amf','ausf','bsf','hss','mme','nrf','nssf','pcf','pcrf','scp','sepp1','sepp2','sgwc','sgwu','smf','udm','udr','upf')
MISSING = object()

class StrictLoader(yaml.SafeLoader):
    def compose_node(self, parent, index):
        if self.check_event(yaml.AliasEvent):
            raise ValueError('YAML aliases are not supported in overrides')
        return super().compose_node(parent, index)

def mapping(loader, node):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node)
        if not isinstance(key, str) or key in result:
            raise ValueError('Override keys must be unique strings')
        result[key] = loader.construct_object(value_node)
    return result
StrictLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, mapping)

def parse_overrides(text, full_document=False):
    if not isinstance(text, str) or len(text.encode()) > 131072:
        raise ValueError('YAML overrides must be at most 128 KiB')
    value = yaml.load(text, Loader=StrictLoader) if text.strip() else {}
    if not isinstance(value, dict) or set(value) - set(DAEMONS):
        raise ValueError('Overrides must map supported daemon names to YAML mappings')
    def validate(node, depth=0):
        if depth > 24: raise ValueError('Overrides are nested too deeply')
        if isinstance(node, dict):
            for child in node.values(): validate(child, depth+1)
        elif isinstance(node, list):
            for child in node: validate(child, depth+1)
        elif isinstance(node,float) and not math.isfinite(node):
            raise ValueError('Non-finite numbers are not supported')
        elif node is not None and type(node) not in (str, int, float, bool):
            raise ValueError('Unsupported YAML value')
    validate(value)
    for daemon, patch in value.items():
        if not isinstance(patch, dict): raise ValueError('Each daemon override must be a mapping')
        if not full_document and isinstance(patch.get('udm'), dict) and 'hnet' in patch['udm']:
            raise ValueError('Manage Hnet keys through the Hnet page')
    return value

def merge(base, patch):
    """Mappings merge; lists/scalars replace; mapping null removes a key."""
    result = copy.deepcopy(base) if isinstance(base, dict) else {}
    for key, value in patch.items():
        if value is None: result.pop(key, None)
        elif isinstance(value, dict): result[key] = merge(result.get(key), value)
        else: result[key] = copy.deepcopy(value)
    return result

def differences(before, after):
    """Return the minimal merge patch; omitted mapping keys become deletions."""
    result = {}
    for key in before.keys() | after.keys():
        if key not in after: result[key] = None
        elif key not in before: result[key] = copy.deepcopy(after[key])
        elif before[key] != after[key]:
            result[key] = differences(before[key], after[key]) if isinstance(before[key], dict) and isinstance(after[key], dict) else copy.deepcopy(after[key])
    return result

def compose_patch(previous, delta):
    result = copy.deepcopy(previous)
    for key, value in delta.items():
        result[key] = compose_patch(result.get(key, {}) if isinstance(result.get(key), dict) else {}, value) if isinstance(value, dict) else copy.deepcopy(value)
    return result

def undo(before, after, current):
    """Remove the previous overlay, preserving unrelated external edits."""
    if before == after: return copy.deepcopy(current)
    if current == after: return copy.deepcopy(before)
    if all(isinstance(v, dict) for v in (before, after, current)):
        result = copy.deepcopy(current)
        for key in set(before) | set(after):
            b,a,c = before.get(key,MISSING),after.get(key,MISSING),current.get(key,MISSING)
            if b == a: continue
            if c == a:
                if b is MISSING: result.pop(key,None)
                else: result[key] = copy.deepcopy(b)
            elif all(isinstance(v,dict) for v in (b,a,c)):
                result[key] = undo(b,a,c)
            else: raise ValueError('An overridden setting was edited outside OPNcell; restore it before applying')
        return result
    raise ValueError('An overridden setting was edited outside OPNcell; restore it before applying')

def validate_radio_binds(network, documents, check_local):
    """Validate the effective listeners after applying advanced YAML overrides."""
    listeners = {
        'enablefour': (('mme', 's1ap'), ('sgwu', 'gtpu'), ('upf', 'gtpu')),
        'enablefiveNSA': (('mme', 's1ap'), ('sgwu', 'gtpu'), ('upf', 'gtpu')),
        'enablefiveSA': (('amf', 'ngap'), ('upf', 'gtpu')),
        'enableupf': (('upf', 'gtpu'),),
    }
    gtpu_binds = []
    for daemon, protocol in listeners[network]:
        label = daemon.upper() + ' ' + protocol.upper()
        for server in documents[daemon][daemon][protocol]['server']:
            addresses = server.get('address', [])
            if isinstance(addresses, str):
                addresses = [addresses]
            if not addresses and server.get('dev'):
                if check_local:
                    try:
                        socket.if_nametoindex(server['dev'])
                    except OSError as error:
                        raise ValueError(f"{label} interface {server['dev']} is unavailable") from error
                continue
            if not addresses:
                raise ValueError(f'{label} requires a bind address or interface')
            for address in addresses:
                try:
                    if check_local:
                        for family, kind, proto, _, endpoint in socket.getaddrinfo(address, 0, type=socket.SOCK_DGRAM):
                            with socket.socket(family, kind, proto) as probe:
                                probe.bind(endpoint)
                    ip = ipaddress.ip_address(address)
                except OSError as error:
                    raise ValueError(f'{label} address {address} cannot bind locally') from error
                except ValueError:
                    # Open5GS also accepts hostnames and resolves them at startup.
                    continue
                if protocol == 'gtpu':
                    port = server.get('port', 2152)
                    for other_daemon, other_ip, other_port in gtpu_binds:
                        if (daemon != other_daemon and port == other_port and ip.version == other_ip.version
                                and (ip == other_ip or ip.is_unspecified or other_ip.is_unspecified)):
                            raise ValueError(f'SGW-U and UPF GTP-U binds overlap on UDP port {port}')
                    gtpu_binds.append((daemon, ip, port))


def pool_network(value):
    try: network = ipaddress.IPv4Network(value, strict=True)
    except ValueError: raise ValueError('UE pool must be a canonical IPv4 CIDR, for example 10.45.0.0/16') from None
    if network.prefixlen > 30 or network.overlaps(ipaddress.ip_network('127.0.0.0/8')) or network.overlaps(ipaddress.ip_network('169.254.0.0/16')) or int(network.network_address) < 16777216 or int(network.broadcast_address) >= 3758096384:
        raise ValueError('UE pool must be a usable unicast IPv4 network with at least two host addresses')
    return network

def session_row(doc, daemon):
    rows = doc.get(daemon, {}).get('session', [])
    if not isinstance(rows,list): raise ValueError(daemon + ' session settings must be a list')
    ipv4 = [row for row in rows if isinstance(row,dict) and ipaddress.ip_network(row.get('subnet',''),strict=False).version == 4]
    if len(ipv4) != 1:
        raise ValueError('UE pool editing requires exactly one IPv4 session in both SMF and UPF; multiple DNN pools need explicit per-pool management')
    return ipv4[0]

def apply_daemon_logging(documents, settings):
    from verify_boot import ALL
    levels = json.loads(settings or '{}')
    if not isinstance(levels, dict): raise ValueError('Invalid daemon logging settings')
    for scope, level in levels.items():
        if scope not in ALL or level not in ('info', 'debug'): raise ValueError('Invalid daemon logging setting')
        if scope in documents:
            logger=documents[scope].setdefault('logger', {})
            logger['level']=level
            if isinstance(logger.get('file'),dict):logger['file'].pop('level',None)

class ConfigurationManager:
    def __init__(self, root=Path('/')):
        self.root = Path(root)
        self.directory = self.root/'usr/local/etc/open5gs'
        self.storage = self.root/'var/db/opncell/yaml-overrides'
        self.config = self.root/'conf/config.xml'

    def read(self):
        documents = {}
        for name in DAEMONS:
            path = self.directory/(name+'.yaml')
            if path.is_file() and not path.is_symlink():
                doc=yaml.safe_load(path.read_text())
                if not isinstance(doc,dict):raise ValueError('Invalid configuration: '+name)
                documents[name]=doc
        return documents

    def editor_snapshot(self, scopes=None, network=None):
        from active_logs import active_logs
        docs = self.read()
        if network is not None:
            from verify_boot import NETWORKS
            if network not in NETWORKS: raise ValueError('Unknown cellular deployment type')
            scopes = NETWORKS[network]
            missing = set(scopes) - set(docs)
            if missing: raise ValueError('Missing deployment configuration: '+', '.join(sorted(missing)))
        scopes = scopes if scopes is not None else [row['scope'] for row in active_logs()]
        selected = {name: docs[name] for name in DAEMONS if name in scopes and name in docs}
        xml = ET.parse(self.config).getroot()
        saved = xml.findtext('./OPNsense/opncell/general/yaml_overrides', '') or ''
        patches = parse_overrides(saved)
        state = hashlib.sha256(json.dumps({'documents': selected, 'saved': saved, 'network':network}, sort_keys=True).encode()).hexdigest()
        from reconfigure import normalize_capacities
        for document in selected.values(): normalize_capacities(document)
        display = {name: merge(doc, patches.get(name, {})) for name, doc in selected.items()}
        for document in display.values(): normalize_capacities(document)
        apply_daemon_logging(display, xml.findtext('./OPNsense/opncell/general/daemon_logging', ''))
        text = '# Current configuration for the selected Open5GS deployment.\n# Edit values below; only your changes are stored as persistent overrides.\n' + yaml.safe_dump(display, sort_keys=False, allow_unicode=True)
        return {'result': 'ok', 'text': text, 'state': state, 'daemons': list(selected), 'network':network, '_documents': selected, '_patches': patches}

    def editor_changes(self, text, expected, scopes=None, network=None):
        snapshot = self.editor_snapshot(scopes, network=network)
        if expected != snapshot['state']:
            raise ValueError('Daemon configuration changed; reload the editor before applying')
        proposed = parse_overrides(text, full_document=True)
        from reconfigure import normalize_capacities
        for document in proposed.values(): normalize_capacities(document)
        current = snapshot['_documents']
        if set(proposed) != set(current):
            raise ValueError('Keep every displayed daemon section; change settings within its section')
        patches = copy.deepcopy(snapshot['_patches'])
        for name, document in proposed.items():
            # Hnet references remain visible but are managed exclusively by the Hnet page.
            if name == 'udm' and document.get('udm', {}).get('hnet') != current[name].get('udm', {}).get('hnet'):
                raise ValueError('Manage Hnet keys through the Hnet page')
            delta = differences(current[name], document)
            if delta: patches[name] = compose_patch(patches.get(name, {}), delta)
        output = yaml.safe_dump(patches, sort_keys=False) if patches else ''
        parse_overrides(output)
        return output

    def current_pool(self):
        docs=self.read();row=session_row(docs['upf'],'upf')
        return str(ipaddress.ip_network(row['subnet'],strict=False))

    def plan(self, general):
        from reconfigure import render
        from yaml_schema import validate
        docs=self.read();patches=parse_overrides(general.get('yaml_overrides',''))
        diagnostics=validate(patches)
        errors=[d for d in diagnostics if d['severity']=='error']
        if errors:
            error=errors[0]
            raise ValueError('.'.join(map(str,error['path']))+': '+error['message'])
        state_path=self.storage/'state.json'
        old=json.loads(state_path.read_text()) if state_path.exists() else {}
        restored=copy.deepcopy(docs)
        for name, values in old.items():
            if name not in docs:raise ValueError('A previously overridden YAML file is missing: '+name)
            restored[name]=undo(values['before'],values['after'],docs[name])
        managed=render(general,restored)
        restored.update(managed)
        baseline=copy.deepcopy(restored)
        for name, patch in patches.items():
            if name not in restored:raise ValueError('Missing daemon configuration: '+name)
            restored[name]=merge(restored[name],patch)
            if not isinstance(restored[name].get(name),dict):raise ValueError('Override removed the daemon root: '+name)
        validate_radio_binds(general['network'], restored, self.root == Path('/'))
        pool=general.get('ue_pool','').strip()
        gateway=None;interface=None
        # Pool is managed separately; conflicting advanced session overrides are rejected.
        if pool:
            for name in ('smf','upf'):
                patch=patches.get(name,{}).get(name,{})
                if isinstance(patch,dict) and 'session' in patch:
                    raise ValueError('Use UE address pool CIDR instead of overriding SMF/UPF session lists')
        if pool:
            network=pool_network(pool);gateway=str(network.network_address+1)
            xml=ET.parse(self.config).getroot()
            interfaces=xml.find('interfaces')
            candidates=[n for n in interfaces if n.findtext('if')=='epc0'] if interfaces is not None else []
            if len(candidates)!=1:raise ValueError('Exactly one saved EPC interface assigned to epc0 is required')
            interface=candidates[0].tag
            for node in interfaces:
                if node.tag==interface:continue
                ip=node.findtext('ipaddr','');mask=node.findtext('subnet','32')
                try:other=ipaddress.IPv4Network(ip+'/'+mask,strict=False)
                except ValueError:continue
                if network.overlaps(other):raise ValueError('UE pool overlaps interface '+node.tag)
            for vip in xml.findall('./virtualip/vip'):
                try:other=ipaddress.IPv4Network(vip.findtext('subnet','')+'/'+vip.findtext('subnet_bits','32'),strict=False)
                except ValueError:continue
                if network.overlaps(other):raise ValueError('UE pool overlaps a configured virtual IP')
            if self.root == Path('/'):
                result=subprocess.run(['/sbin/ifconfig','-a'],capture_output=True,text=True,timeout=10,check=True)
                device=None
                for line in result.stdout.splitlines():
                    if line and not line[0].isspace():device=line.split(':',1)[0]
                    match=re.search(r'inet ([0-9.]+).*netmask (0x[0-9a-f]+)',line)
                    if match and device not in ('epc0','tun0','lo0'):
                        bits=bin(int(match[2],16)).count('1')
                        live=ipaddress.ip_network(match[1]+'/'+str(bits),strict=False)
                        if network.overlaps(live):raise ValueError('UE pool overlaps active interface '+str(device))
            for route in xml.findall('./staticroutes/route'):
                try:other=ipaddress.IPv4Network(route.findtext('network',''),strict=False)
                except ValueError:continue
                if other.prefixlen and network.overlaps(other):raise ValueError('UE pool overlaps a configured static route')
            for name in ('smf','upf'):
                row=session_row(restored[name],name)
                if 'range' in row or 'range' in row.get('pool',{}):
                    raise ValueError('Remove explicit session allocation ranges before changing the managed UE pool')
                row['subnet']=str(network);row['gateway']=gateway
        apply_daemon_logging(baseline, general.get('daemon_logging',''))
        apply_daemon_logging(restored, general.get('daemon_logging',''))
        from reconfigure import normalize_capacities
        for document in baseline.values(): normalize_capacities(document)
        for document in restored.values(): normalize_capacities(document)
        changed={name:doc for name,doc in restored.items() if doc!=docs[name]}
        state=hashlib.sha256(json.dumps({'general':general,'documents':docs,'overlay':old,'xml':hashlib.sha256(self.config.read_bytes()).hexdigest()},sort_keys=True,default=str).encode()).hexdigest()
        diff=''
        for name,doc in changed.items():
            diff+=''.join(difflib.unified_diff(yaml.safe_dump(docs[name],sort_keys=False).splitlines(True),yaml.safe_dump(doc,sort_keys=False).splitlines(True),fromfile=name+'.yaml (current)',tofile=name+'.yaml (proposed)'))
        if pool:
            diff+='\nSaved EPC interface '+interface+': '+gateway+'/32; UE pool '+pool+'\n'
        overlay={name:{'before':baseline[name],'after':restored[name]} for name in patches}
        return {'result':'preview','state':state,'diff':diff or 'No YAML changes','pool':pool,'gateway':gateway,'interface':interface,'documents':changed,'overlay':overlay,'warnings':[d for d in diagnostics if d['severity']=='warning']}

    def apply(self,general,expected=None):
        os.umask(0o077);self.storage.mkdir(mode=0o700,parents=True,exist_ok=True)
        with (self.storage/'lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            plan=self.plan(general)
            if expected and plan['state']!=expected:raise ValueError('Configuration changed since preview; preview again')
            token=str(int(time.time()))+'-'+uuid.uuid4().hex
            backup=self.storage/token;backup.mkdir(mode=0o700)
            originals={name:(self.directory/(name+'.yaml')).read_text() for name in plan['documents']}
            old_state=(self.storage/'state.json').read_text() if (self.storage/'state.json').exists() else None
            old_applied=(self.storage/'applied.json').read_text() if (self.storage/'applied.json').exists() else None
            (backup/'before.json').write_text(json.dumps({'files':originals,'state':old_state,'applied':old_applied}))
            try:
                for name,doc in plan['documents'].items():replace_yaml(self.directory/(name+'.yaml'),doc)
                tmp=self.storage/'state.next';tmp.write_text(json.dumps(plan['overlay']));os.replace(tmp,self.storage/'state.json')
                tmp=self.storage/'applied.next';tmp.write_text(json.dumps(general));os.replace(tmp,self.storage/'applied.json')
            except Exception:
                self.rollback(token);raise
            return {'result':'rendered','transaction':token,'gateway':plan['gateway'],'interface':plan['interface'],'previous_general':json.loads(old_applied) if old_applied else None}

    def rollback(self,token):
        if not re.fullmatch(r'[0-9]+-[0-9a-f]{32}',token):raise ValueError('Invalid recovery transaction')
        backup=self.storage/token;before=json.loads((backup/'before.json').read_text())
        for name,text in before['files'].items():
            path=self.directory/(name+'.yaml');metadata=path.stat()
            with tempfile.NamedTemporaryFile(mode='w',dir=path.parent,prefix='.opncell-restore-',delete=False) as out:
                temporary=out.name
                try:
                    out.write(text);out.flush();os.fchown(out.fileno(),metadata.st_uid,metadata.st_gid)
                    os.fchmod(out.fileno(),stat.S_IMODE(metadata.st_mode));os.fsync(out.fileno())
                    os.replace(temporary,path)
                finally:
                    if os.path.exists(temporary):os.unlink(temporary)
        state=self.storage/'state.json'
        if before['state'] is None:state.unlink(missing_ok=True)
        else:
            tmp=self.storage/'state.next';tmp.write_text(before['state']);os.replace(tmp,state)
        applied=self.storage/'applied.json'
        if before.get('applied') is None:applied.unlink(missing_ok=True)
        else:
            tmp=self.storage/'applied.next';tmp.write_text(before['applied']);os.replace(tmp,applied)
        return {'result':'restored'}

def main():
    try:
        path=sys.argv[1]
        if not re.fullmatch('/tmp/opncell-config-[a-zA-Z0-9]+',path):raise ValueError('Invalid request path')
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW)
        with os.fdopen(fd) as stream:
            info=os.fstat(stream.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_mode&0o077:raise ValueError('Private request file required')
            data=stream.read(262145)
        if len(data)>262144:raise ValueError('Request too large')
        req=json.loads(data);manager=ConfigurationManager();op=req['operation']
        if op=='preview':
            result=manager.plan(req['general']);result.pop('documents');result.pop('overlay')
        elif op=='apply':result=manager.apply(req['general'],req.get('state'))
        elif op=='rollback':result=manager.rollback(req['transaction'])
        elif op=='editor':
            result=manager.editor_snapshot(network=req.get('network'));result.pop('_documents');result.pop('_patches')
        elif op=='editorChanges':
            result={'result':'ok','overrides':manager.editor_changes(req.get('text',''),req.get('state'),network=req.get('network'))}
        elif op=='editorLint':
            from yaml_schema import analyze
            parse_overrides(req.get('text',''),full_document=True)
            result=analyze(req.get('text',''),full_document=True)
        elif op=='schema':
            from yaml_schema import load_schema
            result={'result':'ok','schema':load_schema()}
        elif op=='lint':
            from yaml_schema import analyze
            result=analyze(req.get('text',''))
        elif op=='pool':result={'result':'ok','pool':manager.current_pool()}
        else:raise ValueError('Invalid configuration operation')
        print(json.dumps(result))
    except Exception as error:
        print(json.dumps({'result':'failed','message':str(error)}))
if __name__=='__main__':main()
