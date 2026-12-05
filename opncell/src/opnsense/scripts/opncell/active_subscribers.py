#!/usr/local/bin/python3.12
"""Read live MME/AMF UE contexts, never subscriber provisioning or log history."""
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import time
import urllib.request
import xml.etree.ElementTree as ET
import yaml
from dashboard_metrics import metrics_url, NoRedirect

IMSI=re.compile(r'(?:imsi-)?([0-9]{5,15})',re.ASCII)

def normalize(items,source):
    rows={}
    for item in items:
        if not isinstance(item,dict) or not isinstance(item.get('supi'),str):continue
        match=IMSI.fullmatch(item['supi'])
        if not match:continue
        registration=str(item.get('mm_state','unknown')).lower()
        if registration not in ('registered','deregistered','deregistering','registering'):registration='unknown'
        connection=str(item.get('cm_state','unknown')).lower()
        if connection not in ('connected','idle'):connection='unknown'
        radio=item.get('enb' if source=='mme' else 'gnb',{})
        radio_id=radio.get('enb_id' if source=='mme' else 'gnb_id') if isinstance(radio,dict) else None
        sessions=item.get('pdn' if source=='mme' else 'pdu_sessions',[])
        if not isinstance(sessions,list):sessions=[]
        names=sorted({str(s.get('apn',s.get('dnn','')))[:100] for s in sessions if isinstance(s,dict) and s.get('apn',s.get('dnn'))})
        row={'imsi':match[1],'registration':registration,'connection':connection,
             'radio':str(radio_id) if type(radio_id) is int and radio_id>=0 else '—',
             'sessions':len(sessions),'networks':', '.join(names),'source':source.upper()}
        # A repeated identity during paging must never inflate the subscriber count.
        previous=rows.get(row['imsi'])
        if previous is None or (row['registration']=='registered',row['connection']=='connected') > (previous['registration']=='registered',previous['connection']=='connected'):
            rows[row['imsi']]=row
    return sorted(rows.values(),key=lambda row:row['imsi'])

def fetch_pages(base,fetch=None,clock=time.monotonic):
    if fetch is None:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
        def fetch(url):
            with opener.open(url,timeout=1) as response:raw=response.read(1048576+1)
            if len(raw)>1048576:raise ValueError('Live UE response too large')
            return json.loads(raw)
    deadline=clock()+5;items=[];seen=set()
    for page in range(50):
        if clock()>deadline:raise ValueError('Live UE collection exceeded time limit')
        payload=fetch(base+'/ue-info?page='+str(page)+'&page_size=100')
        if not isinstance(payload,dict) or not isinstance(payload.get('items'),list):raise ValueError('Unsupported live UE response')
        batch=payload['items'];pager=payload.get('pager',{})
        if not isinstance(pager,dict):raise ValueError('Invalid live UE pager')
        if batch:
            fingerprint=json.dumps(batch,sort_keys=True)
            if fingerprint in seen:raise ValueError('Live UE endpoint did not advance pages')
            seen.add(fingerprint)
        items.extend(batch)
        if not pager.get('next') and len(batch)<100:return items
    raise ValueError('Live UE listing exceeds supported page limit')

def collect(root=Path('/'),fetch=None):
    xml=ET.parse(root/'conf/config.xml').getroot()
    general=xml.find('./OPNsense/opncell/general')
    modes=[mode for mode in ('enablefour','enablefiveNSA','enablefiveSA','enableupf') if general is not None and general.findtext(mode)=='1']
    if len(modes)!=1 or modes[0]=='enableupf':return {'status':'unavailable','rows':[],'message':'No local MME or AMF is selected for this deployment.'}
    source='amf' if modes[0]=='enablefiveSA' else 'mme'
    document=yaml.safe_load((root/'usr/local/etc/open5gs'/(source+'.yaml')).read_text())
    url=metrics_url(document,source)
    if not url:raise ValueError('A local MME/AMF infoAPI is not configured')
    rows=normalize(fetch_pages(url.rsplit('/',1)[0],fetch),source)
    return {'status':'ok','rows':rows,'source':source.upper(),'network':modes[0],
            'observed_at':datetime.now(timezone.utc).isoformat(),
            'registered':sum(r['registration']=='registered' for r in rows) if all(r['registration']!='unknown' for r in rows) else None,
            'connected':sum(r['connection']=='connected' for r in rows)}

if __name__=='__main__':
    try:print(json.dumps(collect(),allow_nan=False))
    except Exception:print(json.dumps({'status':'unavailable','rows':[], 'message':'Live subscriber state is unavailable. The MME/AMF must be running with a supported local infoAPI.'}))
