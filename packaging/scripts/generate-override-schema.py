#!/usr/bin/env python3
"""Regenerate the partial Open5GS 2.8.0 override schema from packaged defaults."""
from pathlib import Path
import json,yaml
root=Path(__file__).resolve().parents[2]
daemons=('amf','ausf','bsf','hss','mme','nrf','nssf','pcf','pcrf','scp','sepp1','sepp2','sgwc','sgwu','smf','udm','udr','upf')
def infer(value,path=''):
 if isinstance(value,dict):return {'type':['object','null'],'properties':{str(k):infer(v,path+'.'+str(k)) for k,v in value.items()},'additionalProperties':True}
 if isinstance(value,list):return {'type':['array','null'],'items':infer(value[0],path+'[]') if value else {}}
 if value is None:return {}
 t='boolean' if type(value)==bool else 'integer' if type(value)==int else 'number' if type(value)==float else 'string'
 schema={'type':[t,'null']}
 key=path.rsplit('.',1)[-1]
 if key in ('mcc','mnc'):schema['type']=['string','integer','null'];schema['description']='PLMN code; quote strings to retain leading zeros.'
 if key=='port':schema.update(minimum=1,maximum=65535,description='Network port (1–65535).')
 if key=='sst':schema.update(minimum=1,maximum=255,description='Slice/service type (1–255).')
 if key=='mtu':schema.update(minimum=576,maximum=65535,description='Maximum transmission unit in bytes.')
 return schema
properties={}
for daemon in daemons:
 path=root/'packaging/defaults/open5gs'/(daemon+'.yaml')
 if not path.exists():continue
 doc=yaml.safe_load(path.read_text());schema=infer(doc,daemon);schema['type']='object';schema['description']='Open5GS '+daemon.upper()+' configuration overrides.'
 schema['properties']['logger']={'$ref':'#/$defs/logger'}
 schema['properties']['global']={'$ref':'#/$defs/global'}
 properties[daemon]=schema
schema={'$schema':'https://json-schema.org/draft/2020-12/schema',
 '$id':'urn:opncell:open5gs:2.8.0:overrides','title':'Open5GS 2.8.0 override hints and validation',
 'description':'Partial known-field coverage from packaged 2.8.0 defaults; unknown fields warn. Null mapping values delete settings.',
 'x-open5gs-version':'2.8.0','type':'object','additionalProperties':False,'properties':properties,'$defs':{}}
logger={'type':['object','null'],'properties':{}}
logger['properties']['level']={'type':['string','null'],'enum':['fatal','error','warn','info','debug','trace',None],'description':'Minimum severity written by Open5GS.'}
logger['properties']['file']={'type':['object','null'],'properties':{'path':{'type':['string','null'],'description':'Log destination; keep the OPNcell path for Diagnostics.'}}}
schema['$defs']['logger']=logger
schema['$defs']['global']={'type':['object','null'],'properties':{'max':{'type':['object','null'],'properties':{}}}}
for key,description in [('ue','Maximum hosted devices.'),('peer','Maximum Node B radios/peers.')]:
 schema['$defs']['global']['properties']['max']['properties'][key]={'type':['integer','null'],'minimum':1,'description':description}
# Settings commonly shown only in commented examples in stock files.
if 'amf' in properties:
 properties['amf']['properties']['amf']['properties']['plmn_support']['items']['properties']['s_nssai']['items']['properties']['sd']={'type':['string','integer','null'],'description':'Optional slice differentiator. Quote six hexadecimal digits to preserve leading zeros (for example "000001").'}
for daemon in ('amf','mme'):
 if daemon in properties:
  props=properties[daemon]['properties'].setdefault(daemon,{'type':['object','null'],'properties':{}})['properties']
  props['network_name']={'type':['object','null'],'properties':{k:{'type':['string','null'],'description':'Broadcast network name.'} for k in ('full','short')}}
for daemon in ('smf','upf'):
 if daemon in properties:
  session=properties[daemon]['properties'][daemon]['properties'].get('session',{})
  session['description']='Use the UE pool field when pool management is enabled; lists replace completely.'
if 'udm' in properties:properties['udm']['properties']['udm']['properties']['hnet']={'description':'Manage Hnet keys on the Hnet page.','x-managed':'Hnet'}
(root/'opncell/src/opnsense/scripts/opncell/open5gs-overrides.schema.json').write_text(json.dumps(schema,indent=2)+'\n')
