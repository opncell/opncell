"""Known-field override validation using the editor's shared Open5GS schema.

Only the documented subset below is evaluated. This is not a general JSON Schema
implementation: $ref, type, properties, items, enum, minimum and maximum.
Unknown fields warn and are retained; this is intentionally not a full Open5GS
configuration validator. Null mapping values have merge-patch deletion semantics.
"""
import json
from pathlib import Path
import yaml

SCHEMA = Path(__file__).with_name('open5gs-overrides.schema.json')

def load_schema():
    return json.loads(SCHEMA.read_text())

def resolve(node, schema):
    if '$ref' in node:
        ref = node['$ref']
        if not ref.startswith('#/'):
            raise ValueError('Only local schema references are supported')
        value = schema
        for part in ref[2:].split('/'):
            value = value[part]
        return value
    return node

def validate(value, schema=None):
    schema = schema or load_schema()
    diagnostics = []
    types = {'object': lambda v: isinstance(v, dict), 'array': lambda v: isinstance(v, list),
             'string': lambda v: isinstance(v, str), 'boolean': lambda v: type(v) is bool,
             'integer': lambda v: type(v) is int, 'number': lambda v: type(v) in (int, float),
             'null': lambda v: v is None}
    def issue(path, message, severity='error'):
        diagnostics.append({'path': list(path), 'message': message, 'severity': severity})
    def visit(data, spec, path=(), deletion=True):
        if len(path) >= 3 and path[-3:] == ('logger', 'file', 'level'):
            issue(path, 'Use logger.level; Open5GS ignores logger.file.level'); return
        spec = resolve(spec, schema)
        if data is None:
            if deletion:return
            issue(path, 'Null is only supported for deleting mapping keys'); return
        # Older OPNcell renderers emitted quoted decimal capacity limits.
        if len(path) >= 3 and path[-3:-1] == ('global', 'max') and path[-1] in ('ue', 'peer') and isinstance(data, str) and data.isascii() and data.isdecimal():
            data = int(data)
        allowed = spec.get('type', [])
        allowed = [allowed] if isinstance(allowed, str) else allowed
        if allowed and not any(types[t](data) for t in allowed):
            issue(path, 'Expected ' + ' or '.join(allowed)); return
        if 'enum' in spec and data not in spec['enum']:
            issue(path, 'Allowed values: ' + ', '.join(str(v) for v in spec['enum'] if v is not None))
        if type(data) in (int, float):
            if 'minimum' in spec and data < spec['minimum']: issue(path, 'Minimum value is ' + str(spec['minimum']))
            if 'maximum' in spec and data > spec['maximum']: issue(path, 'Maximum value is ' + str(spec['maximum']))
        if isinstance(data, dict):
            properties = spec.get('properties', {})
            for key, child in data.items():
                if path[-2:] == ('logger', 'file') and key == 'level':
                    issue(path+(key,), 'Use logger.level; Open5GS ignores logger.file.level'); continue
                if key in properties:
                    visit(child, properties[key], path+(key,))
                elif properties:
                    issue(path+(key,), 'Unknown field; verify support in Open5GS 2.8.0',
                          'error' if spec.get('additionalProperties') is False else 'warning')
        elif isinstance(data, list) and 'items' in spec:
            for index, child in enumerate(data): visit(child, spec['items'], path+(index,), False)
    visit(value, schema, deletion=False)
    return diagnostics

def analyze(text, full_document=False):
    """Return identical backend decisions and source locations for editor linting."""
    from configuration_manager import StrictLoader, parse_overrides
    try:
        value = parse_overrides(text, full_document=full_document)
        diagnostics = validate(value)
        tree = yaml.compose(text, Loader=StrictLoader) if text.strip() else None
        marks = {}
        def locate(node, path=()):
            if node is None:return
            marks[path] = node.start_mark
            if isinstance(node, yaml.MappingNode):
                for key, child in node.value: locate(child, path+(key.value,))
            elif isinstance(node, yaml.SequenceNode):
                for index, child in enumerate(node.value):locate(child,path+(index,))
        locate(tree)
        for item in diagnostics:
            mark = marks.get(tuple(item['path']))
            item.update(line=mark.line if mark else 0, column=mark.column if mark else 0)
        return {'result': 'ok', 'valid': not any(d['severity']=='error' for d in diagnostics), 'diagnostics':diagnostics}
    except (ValueError, yaml.YAMLError, RecursionError) as error:
        mark = getattr(error, 'problem_mark', None)
        # Do not echo arbitrary source lines or credentials in parser diagnostics.
        message = getattr(error, 'problem', None) or (str(error) if isinstance(error, ValueError) else 'Invalid or excessively nested YAML')
        return {'result':'ok','valid':False,'diagnostics':[{'path':[],'message':message,
                'severity':'error','line':mark.line if mark else 0,'column':mark.column if mark else 0}]}
