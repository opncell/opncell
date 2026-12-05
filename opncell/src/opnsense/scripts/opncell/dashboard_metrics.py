#!/usr/local/bin/python3.12
"""Read-only local Open5GS gauges and one process-memory snapshot."""
import concurrent.futures
import fcntl
import os
import tempfile
import time
from datetime import datetime, timezone
import ipaddress
import json
import math
from pathlib import Path
import re
import subprocess
import urllib.request
import xml.etree.ElementTree as ET
import yaml
from verify_boot import ALL, NETWORKS

NAMES = {'mme': {'enb_ue', 'mme_session', 'enb'},
         'amf': {'ran_ue', 'amf_session', 'gnb', 'fivegs_amffunction_rm_registeredsubnbr'},
         'smf': {'ues_active', 'gtp2_sessions_active'},
         'upf': {'fivegs_upffunction_upf_sessionnbr'}}
LABEL = re.compile(r'([a-zA-Z_][a-zA-Z0-9_]*)="((?:\\.|[^"\\])*)"')
SAMPLE = re.compile(r'^([a-zA-Z_:][a-zA-Z0-9_:]*)(?:\{(.*)\})?\s+(\S+)(?:\s+\d+)?$')

def processes(text):
    found = {}
    accepted = {'open5gs-'+s+'d': s for s in ALL} | {'mongod':'mongod'}
    for line in text.splitlines():
        fields = line.split(None, 9)
        if len(fields) != 10 or fields[1].startswith(('Z','X')): continue
        pid, state, rss, vsz = fields[:4]
        started=' '.join(fields[4:9]); command=fields[9]
        scope = accepted.get(Path(command).name)
        if scope is None or not all(v.isdecimal() for v in (pid,rss,vsz)): continue
        row = found.setdefault(scope, {'pids':[], 'rss_bytes':0, 'virtual_bytes':0, 'cpu_percent':None, 'starts':{}})
        row['starts'][pid]=started
        row['pids'].append(int(pid)); row['rss_bytes'] += int(rss)*1024; row['virtual_bytes'] += int(vsz)*1024
    return found

def cpu_seconds(value):
    parts=value.split(':')
    if len(parts)!=3: raise ValueError('Invalid CPU time')
    hours,minutes,seconds=map(float,parts)
    if not all(math.isfinite(v) and v>=0 for v in (hours,minutes,seconds)) or minutes>=60 or seconds>=60:
        raise ValueError('Invalid CPU time')
    return hours*3600+minutes*60+seconds

def read_cpu_usage(running, runner=subprocess.check_output):
    expected={str(pid):('mongod' if scope=='mongod' else 'open5gs-'+scope+'d')
              for scope,row in running.items() for pid in row['pids']}
    if not expected:return {}
    data=json.loads(runner(['/usr/bin/procstat','--libxo','json','-r',*expected],text=True,timeout=2))
    usage={}
    for pid,row in data.get('procstat',{}).get('rusage',{}).items():
        if pid not in expected or row.get('command')!=expected[pid]:continue
        try:usage[pid]=cpu_seconds(row['user time'])+cpu_seconds(row['system time'])
        except (KeyError,TypeError,ValueError):continue
    return usage

def sampled_cpu(running, usage, directory, now):
    """Share interval baselines across dashboard clients; never use wall-clock time."""
    directory.mkdir(mode=0o700,parents=True,exist_ok=True)
    current={pid:{'started':started,'scope':scope,'seconds':usage[pid]}
             for scope,row in running.items() for pid,started in row['starts'].items() if pid in usage}
    path=directory/'dashboard-cpu.json'
    with (directory/'dashboard-cpu.lock').open('a') as lock:
        os.chmod(directory/'dashboard-cpu.lock',0o600)
        fcntl.flock(lock,fcntl.LOCK_EX)
        try:
            previous=json.loads(path.read_text())
            if previous.get('version')!=1 or not isinstance(previous.get('processes'),dict):previous={}
        except (OSError,ValueError,TypeError,AttributeError):previous={}
        elapsed=now-previous.get('at',now) if isinstance(previous.get('at',now),(int,float)) else 0
        old=previous.get('processes',{})
        if not all(isinstance(row,dict) for row in old.values()): old={}
        same_identity={pid:(row['started'],row['scope']) for pid,row in current.items()} == {pid:(row.get('started'),row.get('scope')) for pid,row in old.items() if isinstance(row,dict)}
        counters_monotonic=all(type(old.get(pid,{}).get('seconds')) in (int,float) and row['seconds']>=old[pid]['seconds'] for pid,row in current.items())
        if 0<elapsed<10 and same_identity and counters_monotonic:
            return previous.get('values',{}),previous.get('interval')
        interval=elapsed if 10<=elapsed<=120 else None
        values={}
        for scope,row in running.items():
            delta=0.0; valid=interval is not None
            for pid in row['starts']:
                before=old.get(pid,{}); after=current.get(pid,{})
                if not before or not after or before.get('started')!=after.get('started') or before.get('scope')!=scope:
                    valid=False;continue
                seconds=before.get('seconds')
                if type(seconds) not in (int,float) or not math.isfinite(seconds) or after['seconds']<seconds:
                    valid=False;continue
                delta+=after['seconds']-seconds
            values[scope]=round(delta/elapsed*100,2) if valid else None
        state={'version':1,'at':now,'processes':current,'values':values,'interval':interval}
        with tempfile.NamedTemporaryFile(mode='w',dir=directory,prefix='.cpu-',delete=False) as stream:
            temporary=Path(stream.name)
            try:json.dump(state,stream,allow_nan=False);stream.close();os.replace(temporary,path)
            finally:temporary.unlink(missing_ok=True)
        return values,interval

def parse_metrics(text, wanted):
    rows = {}
    seen = set()
    for line in text.splitlines():
        match = SAMPLE.fullmatch(line.strip())
        if not match or match[1] not in wanted: continue
        value = float(match[3])
        if not math.isfinite(value) or value < 0 or not value.is_integer(): raise ValueError('Invalid gauge')
        labels = {}
        if match[2]:
            position = 0
            for label in LABEL.finditer(match[2]):
                separator = match[2][position:label.start()].strip()
                if separator != (',' if position else '') or label[1] in labels: raise ValueError('Invalid labels')
                labels[label[1]] = json.loads('"'+label[2]+'"'); position = label.end()
            if match[2][position:].strip(): raise ValueError('Invalid labels')
        key=(match[1],tuple(sorted(labels.items())))
        if key in seen: raise ValueError('Duplicate gauge')
        seen.add(key); rows.setdefault(match[1], []).append({'value':int(value),'labels':labels})
    return rows

def metrics_url(document, scope):
    servers = document.get(scope,{}).get('metrics',{}).get('server',[])
    if isinstance(servers,dict): servers=[servers]
    for row in servers:
        addresses = row.get('address', [])
        if isinstance(addresses,str): addresses=[addresses]
        port = row.get('port',9090)
        if type(port) is not int or not 1 <= port <= 65535: continue
        for address in addresses:
            try: ip=ipaddress.ip_address(address)
            except ValueError: continue
            if ip.is_loopback:
                host='['+str(ip)+']' if ip.version==6 else str(ip)
                return 'http://'+host+':'+str(port)+'/metrics'
    return None

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs): return None

def collect_scope(directory, scope):
    try:
        document=yaml.safe_load((directory/(scope+'.yaml')).read_text())
        url=metrics_url(document,scope)
        if not url: return {'status':'unavailable','reason':'Local metrics not configured','gauges':{}}
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        with opener.open(url,timeout=1) as response:
            data=response.read(1024*1024+1)
        if len(data)>1024*1024: raise ValueError('Oversized metrics')
        text=data.decode('utf8'); gauges={}; invalid=[]
        for name in NAMES[scope]:
            try: gauges.update(parse_metrics(text,{name}))
            except ValueError: invalid.append(name)
        return {'status':'ok','gauges':gauges,'invalid_gauges':sorted(invalid)}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,yaml.YAMLError):
        return {'status':'unavailable','reason':'Metrics unavailable','gauges':{}}

def daemon_health(network, running):
    if network not in NETWORKS: return None, []
    missing=sorted((set(NETWORKS[network]) | {'mongod'}) - set(running))
    names=['mongod' if scope=='mongod' else 'open5gs-'+scope+'d' for scope in missing]
    return len(names), names

def collect(root=Path('/'), process_text=None, cpu_usage=None, sample_time=None):
    xml=ET.parse(root/'conf/config.xml').getroot()
    general=xml.find('./OPNsense/opncell/general')
    modes=[name for name in NETWORKS if general is not None and general.findtext(name)=='1']
    network=modes[0] if len(modes)==1 else None
    live=process_text is None
    if process_text is None:
        process_text=subprocess.check_output(['/bin/ps','axww','-o','pid=','-o','stat=','-o','rss=','-o','vsz=','-o','lstart=','-o','comm='],text=True,timeout=2)
    running=processes(process_text)
    cpu_status='sampling'
    try:
        if cpu_usage is None:cpu_usage=read_cpu_usage(running) if live else {}
        cpu_values,cpu_interval=sampled_cpu(running,cpu_usage,root/'var/run/opncell',time.monotonic() if sample_time is None else sample_time)
        for scope,row in running.items():row['cpu_percent']=cpu_values.get(scope)
        if any(row['cpu_percent'] is not None for row in running.values()):cpu_status='ok'
        if running and not cpu_usage:cpu_status='unavailable'
    except (OSError,ValueError,TypeError,subprocess.SubprocessError):
        cpu_interval=None;cpu_status='unavailable'
    failed_count, failed_names=daemon_health(network,running)
    scopes=set(NETWORKS.get(network,())) | set(running)
    memory=[]
    for scope in sorted(scopes | {'mongod'}):
        values=running.get(scope)
        memory.append({'scope':scope,'name':'mongod' if scope=='mongod' else 'open5gs-'+scope+'d',
                       'running':values is not None,'pids':values['pids'] if values else [],
                       'rss_bytes':values['rss_bytes'] if values else None,
                       'cpu_percent':values['cpu_percent'] if values else None,
                       'virtual_bytes':values['virtual_bytes'] if values else None})
    metrics={scope:{'status':'stopped','reason':'Daemon stopped','gauges':{}} for scope in NAMES if scope in scopes}
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        futures={scope:pool.submit(collect_scope,root/'usr/local/etc/open5gs',scope) for scope in metrics if scope in running}
        for scope, future in futures.items(): metrics[scope]=future.result()
    return {'status':'ok','collected_at':datetime.now(timezone.utc).isoformat(), 'network':network,
            'failed_daemons':failed_count,'failed_daemon_names':failed_names,
            'metrics':metrics,'daemons':memory,'rss_sum_bytes':sum(v['rss_bytes'] for v in running.values()),
            'cpu_sample_seconds':round(cpu_interval,2) if cpu_interval is not None else None,
            'cpu_status':cpu_status,
            'cpu_sum_percent':round(sum(v['cpu_percent'] for v in running.values()),2) if running and all(v['cpu_percent'] is not None for v in running.values()) else None}

if __name__=='__main__':
    try: print(json.dumps(collect(),allow_nan=False))
    except Exception: print(json.dumps({'status':'unavailable','message':'Unable to collect cellular metrics'}))
