#!/usr/local/bin/python3
"""Apply managed topology fields while retaining unrelated YAML settings."""
import base64
import copy
import json
import sys

def normalize_capacities(document):
    """Keep legacy quoted capacity counts numeric without changing their values."""
    maximum = document.get('global', {}).get('max', {})
    if isinstance(maximum, dict):
        for key in ('ue', 'peer'):
            value = maximum.get(key)
            if isinstance(value, str) and value.isascii() and value.isdecimal() and int(value) > 0:
                maximum[key] = int(value)

def repair_logging(document):
    """Move ignored nested severity to logger.level, retaining explicit root severity."""
    logger = document.get('logger', {})
    file = logger.get('file') if isinstance(logger, dict) else None
    if not isinstance(file, dict) or 'level' not in file:
        return False
    value = file.pop('level')
    if 'level' not in logger and value is not None:
        logger['level'] = value
    return True

def render(general, documents):
    documents = copy.deepcopy(documents)
    for document in documents.values():
        repair_logging(document)
    s1ap_addr = (general.get('s1ap') or '127.0.0.2').strip("'")
    ngap_addr = (general.get('ngap') or '127.0.0.5').strip("'")
    sgwu_addr = (general.get('sgwu_gtpu') or '127.0.0.6').strip("'")
    upf_addr = (general.get('upf_gtpu') or '127.0.0.7').strip("'")
    new_mcc, new_mnc = general['mcc'], general['mnc']
    new_tac, network_name = general['tac'], general['network_name']
    capacities = []
    for key, label in (('ue', 'Hosted Devices'), ('peer', 'Node B Radios')):
        value = general[key]
        text = str(value)
        if type(value) not in (str, int) or not text.isascii() or not text.isdecimal() or text.startswith('0'):
            raise ValueError(label + ' must be a positive whole number')
        capacities.append(int(text))
    ue, peer = capacities
    network = general['network']
    sst = int(general.get('sst', 1))
    if not 1 <= sst <= 255:
        raise ValueError('SST must be between 1 and 255')
    def config(process_name):
        yaml_data = documents[process_name]

        # Replace values in the configuration--It's faster to access individual elements than loop through
        # the whole file
        if process_name == 'sgwu':
            yaml_data['sgwu']['gtpu']['server'][0]['address'] = sgwu_addr
            yaml_data['global']['max']['ue'] = ue
            yaml_data['global']['max']['peer'] = peer

        if process_name == 'upf':
            gtpu = yaml_data['upf']['gtpu']['server'][0]
            if network in ('enablefour', 'enablefiveNSA'):
                # SGW-U owns the radio-facing GTP-U socket in EPC mode.
                if gtpu.get('address') == sgwu_addr:
                    gtpu['address'] = '127.0.0.7'
                return process_name, yaml_data
            gtpu['address'] = upf_addr
            yaml_data['global']['max']['ue'] = ue
            yaml_data['global']['max']['peer'] = peer

        if process_name == 'nrf':
            yaml_data['nrf']['serving'][0]['plmn_id']['mcc'] = new_mcc
            yaml_data['nrf']['serving'][0]['plmn_id']['mnc'] = new_mnc
            yaml_data['global']['max']['ue'] = ue
            yaml_data['global']['max']['peer'] = peer

        if process_name == 'nssf':
            yaml_data['nssf']['sbi']['client']['nsi'][0]['s_nssai']['sst'] = sst

        if process_name == 'amf':
            yaml_data['amf']['ngap']['server'][0]['address'] = ngap_addr
            yaml_data['amf']['guami'][0]['plmn_id']['mcc'] = new_mcc
            yaml_data['amf']['guami'][0]['plmn_id']['mnc'] = new_mnc
            yaml_data['amf']['tai'][0]['plmn_id']['mcc'] = new_mcc
            yaml_data['amf']['tai'][0]['plmn_id']['mnc'] = new_mnc
            yaml_data['amf']['plmn_support'][0]['plmn_id']['mcc'] = new_mcc
            yaml_data['amf']['plmn_support'][0]['plmn_id']['mnc'] = new_mnc
            yaml_data['amf']['plmn_support'][0]['s_nssai'][0]['sst'] = sst
            yaml_data['amf']['tai'][0]['tac'] = int(new_tac)
            yaml_data['amf']['network_name']['full'] = network_name
            yaml_data['global']['max']['ue'] = ue
            yaml_data['global']['max']['peer'] = peer

        if process_name == 'mme':
            yaml_data['mme']['tai'][0]['tac'] = int(new_tac)
            yaml_data['mme']['s1ap']['server'][0]['address'] = s1ap_addr
            yaml_data['mme']['gummei'][0]['plmn_id']['mcc'] = new_mcc
            yaml_data['mme']['gummei'][0]['plmn_id']['mnc'] = new_mnc
            yaml_data['mme']['tai'][0]['plmn_id']['mcc'] = new_mcc
            yaml_data['mme']['tai'][0]['plmn_id']['mnc'] =  new_mnc
            yaml_data['mme']['network_name']['full'] = network_name
            yaml_data['global']['max']['ue'] = ue
            yaml_data['global']['max']['peer'] = peer

        return process_name, yaml_data

    services = {
        'enablefour': ('mme', 'sgwu', 'upf'),
        'enablefiveNSA': ('mme', 'sgwu', 'upf'),
        'enablefiveSA': ('amf', 'upf', 'nrf', 'nssf'),
        'enableupf': ('upf',),
    }
    return dict(config(name) for name in services[network])

if __name__ == '__main__':
    from configuration_manager import ConfigurationManager
    try:
        general = json.loads(base64.b64decode(sys.argv[1]))['general']
        manager = ConfigurationManager()
        plan = manager.plan(general)
        result = manager.apply(general, plan['state'])
        print(json.dumps(result))
    except Exception as error:
        print(json.dumps({'result': 'failed', 'message': str(error)}))
