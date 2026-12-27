"""Validate caller-owned repository identity, rules, and label ownership."""
import json
import re

from .classify import glob_patterns, valid_path


def load(path):
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('version') != 1 or not isinstance(data.get('repository'), str) or not re.fullmatch(
            r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', data['repository']):
        raise ValueError('invalid repository configuration')
    if any(part in ('.', '..') for part in data['repository'].split('/')):
        raise ValueError('invalid repository name')
    if type(data.get('repositoryId')) is not int or data['repositoryId'] <= 0:
        raise ValueError('expected positive GitHub repository ID')
    if not valid_path(data.get('baseBranch')):
        raise ValueError('expected target base branch')
    registry = data['registry']
    if not isinstance(registry, dict) or not registry:
        raise ValueError('expected label registry')
    for name, label in registry.items():
        if (not name or len(name) > 50 or name != name.strip() or not isinstance(label, dict)
                or not re.fullmatch('[0-9A-Fa-f]{6}', label['color'])
                or not isinstance(label['description'], str) or len(label['description']) > 100
                or label['kind'] not in ('issue', 'pull-request', 'both')
                or not isinstance(label['owner'], str) or not label['owner']
                or type(label['protected']) is not bool or type(label['additive']) is not bool
                or (label['protected'] and label['additive'])):
            raise ValueError('invalid label registry entry')
    if len(set(map(str.casefold, registry))) != len(registry):
        raise ValueError('duplicate case-insensitive label names')
    rules = data['pathRules']
    if not isinstance(rules, list):
        raise ValueError('expected path rules')
    for rule in rules:
        glob_patterns(rule)
        if not isinstance(rule.get('labels'), list) or not rule['labels'] or any(
                name not in registry or registry[name]['kind'] == 'issue' for name in rule['labels']):
            raise ValueError('invalid PR rule label')
    issue_types = data.get('issueTypes', {})
    if not isinstance(issue_types, dict) or any(
            not key or name not in registry or registry[name]['kind'] == 'pull-request'
            for key, name in issue_types.items()):
        raise ValueError('invalid issue type mapping')
    for key in ('excludedPrefixes', 'infrastructureGlobs'):
        if not isinstance(data.get(key, []), list):
            raise ValueError('expected path settings array')
    if any(not isinstance(prefix, str) or not prefix.endswith('/') or not valid_path(prefix[:-1])
           for prefix in data.get('excludedPrefixes', [])):
        raise ValueError('invalid excluded prefix')
    if any(not isinstance(glob, str) or not glob for glob in data.get('infrastructureGlobs', [])):
        raise ValueError('invalid infrastructure glob')
    return data
