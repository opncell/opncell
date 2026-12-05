#!/usr/local/bin/python3

import ipaddress
import json
import hashlib
import fcntl
import os
import shutil
import re
import uuid
import sys
from pathlib import Path

import yaml

from atomic_yaml import replace_yaml


ENDPOINTS = {
    "sgwud": ("sgwu", "gtpu"),
    "sgwcd": ("sgwc", "gtpc"),
    "amfd": ("amf", "ngap"),
    "mmed": ("mme", "s1ap"),
    "upfd": ("upf", "gtpu"),
    "ausfd": ("ausf", "sbi"),
    "smfd": ("smf", "gtpu"),
    "nssfd": ("nssf", "sbi"),
    "pcfd": ("pcf", "sbi"),
    "scpd": ("scp", "sbi"),
}


SUPPORTED = {'amf','ausf','bsf','hss','mme','nrf','nssf','pcf','pcrf','scp','sgwc','sgwu','smf','udm','udr','upf'}
ENDPOINTS.update({name+'d':(name,'sbi') for name in ('bsf','nrf','udm','udr')})

def configure(settings, root=Path('/')):
    operation=settings.get('operation','save')
    directory=root/'usr/local/etc/open5gs'
    storage=root/'var/db/opncell/yaml-overrides'
    if operation=='rollback':
        token=settings.get('transaction','')
        if not re.fullmatch(r'service-[a-f0-9]{32}',token):raise ValueError('Invalid recovery token')
        backup=storage/token
        metadata=json.loads((backup/'metadata.json').read_text())
        path=directory/(metadata['scope']+'.yaml')
        if hashlib.sha256(path.read_bytes()).hexdigest()!=metadata['after']:raise ValueError('Configuration changed after save; restore manually from backup')
        temporary=path.with_suffix('.restore')
        shutil.copy2(backup/'config.yaml',temporary);os.replace(temporary,path)
        state=storage/'state.json'
        if (backup/'state.json').exists():shutil.copy2(backup/'state.json',state)
        return {'result':'restored'}
    topic=settings.get('server','')
    scope=topic[:-1] if topic.endswith('d') else ''
    if scope not in SUPPORTED:raise ValueError('Unsupported Open5GS daemon')
    path=directory/(scope+'.yaml')
    original=path.read_bytes();data=yaml.safe_load(original)
    endpoint=ENDPOINTS.get(topic)
    try:address=data[scope][endpoint[1]]['server'][0]['address'] if endpoint else None
    except (KeyError,IndexError,TypeError):address=None
    level=data.get('logger',{}).get('level','info')
    digest=hashlib.sha256(original).hexdigest()
    if operation=='read':
        return {'result':'ok','address':address,'bind_editable':isinstance(address,str),
                'level':level,'debug_logging':level in ('debug','trace'),'state':digest}
    if operation!='save':raise ValueError('Invalid service operation')
    if settings.get('expected') and settings['expected']!=digest:raise ValueError('Configuration changed; reopen the popup')
    if settings.get('ip') is not None:
        if not endpoint or not isinstance(address,str):raise ValueError('Bind address is not editable for this daemon')
        data[scope][endpoint[1]]['server'][0]['address']=str(ipaddress.ip_address(settings['ip']))
    if 'level' in settings:
        if settings['level'] not in ('info','debug'):raise ValueError('Invalid logging level')
        logger=data.setdefault('logger',{})
        logger['level']=settings['level']
        if isinstance(logger.get('file'),dict):logger['file'].pop('level',None)
    if yaml.safe_load(original)==data:return {'result':'saved','changed':False}
    os.umask(0o077);storage.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (storage/'lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if path.read_bytes()!=original:raise ValueError('Configuration changed; reopen the popup')
        token='service-'+uuid.uuid4().hex;backup=storage/token;backup.mkdir(mode=0o700)
        shutil.copy2(path,backup/'config.yaml')
        state=storage/'state.json'
        if state.exists():shutil.copy2(state,backup/'state.json')
        try:
            replace_yaml(path,data)
            if state.exists() and 'level' in settings:
                tracked=json.loads(state.read_text())
                for phase in ('before','after'):
                    document=tracked.get(scope,{}).get(phase)
                    if isinstance(document,dict):
                        logger=document.setdefault('logger',{});logger['level']=settings['level']
                        if isinstance(logger.get('file'),dict):logger['file'].pop('level',None)
                temporary=storage/'state.service-next';temporary.write_text(json.dumps(tracked));os.replace(temporary,state)
            (backup/'metadata.json').write_text(json.dumps({'scope':scope,'after':hashlib.sha256(path.read_bytes()).hexdigest()}))
        except Exception:
            shutil.copy2(backup/'config.yaml',path)
            if (backup/'state.json').exists():shutil.copy2(backup/'state.json',state)
            raise
    return {'result':'saved','changed':True,'transaction':token}

def main():
    try:
        settings=json.loads(sys.argv[1])
        if isinstance(settings,list) and len(settings)==1:settings=settings[0]
        print(json.dumps(configure(settings)))
    except (IndexError, KeyError, OSError, TypeError, ValueError, yaml.YAMLError) as error:
        print(json.dumps({'result':'failed','message':str(error)}))

if __name__=='__main__':main()
