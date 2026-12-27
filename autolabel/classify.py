#!/usr/bin/env python3
"""Propose PR labels from trusted, complete file-path and author metadata.

This pure classifier performs no GitHub writes and never removes labels. The
caller is responsible for obtaining complete API data and verifying author
identity; untrusted titles and bodies are not classification inputs.
"""
import json
import subprocess
from pathlib import Path

NPM_MANIFESTS = frozenset({'package.json', 'package-lock.json', 'npm-shrinkwrap.json'})

def valid_path(value):
    return (isinstance(value, str) and bool(value) and not value.startswith('/') and '\\' not in value
            and not any(ord(char) < 32 for char in value)
            and all(part not in ('', '.', '..') for part in value.split('/')))


def glob_patterns(rule):
    if not isinstance(rule, dict) or set(rule) - {'prefix', 'path', 'basenames', 'suffixes', 'labels'}:
        raise ValueError('invalid path rule')
    selectors = set(rule) - {'labels'}

    def literal(value):
        return ''.join('\\' + char if char in '*?[]{}()!+@' else char for char in value)

    if selectors == {'path'} and valid_path(rule['path']):
        return [literal(rule['path'])]
    if selectors == {'basenames'}:
        names = rule['basenames']
        if not isinstance(names, list) or not names or any(
                not valid_path(name) or '/' in name for name in names):
            raise ValueError('invalid basenames')
        return ['**/' + literal(name) for name in names]
    if not selectors or selectors - {'prefix', 'suffixes'}:
        raise ValueError('invalid path selector')
    prefix = rule.get('prefix', '')
    if 'prefix' in rule and (not isinstance(prefix, str) or not prefix.endswith('/') or not valid_path(prefix[:-1])):
        raise ValueError('invalid path prefix')
    suffixes = rule.get('suffixes', [''])
    if 'suffixes' in rule and (not isinstance(suffixes, list) or not suffixes or any(
            not valid_path(suffix) or not suffix.startswith('.') or '/' in suffix for suffix in suffixes)):
        raise ValueError('invalid path suffixes')
    return [literal(prefix) + ('**/*' + literal(suffix) if suffix else '**') for suffix in suffixes]


def match_paths(paths, patterns):
    runner = Path(__file__).with_name('match.mjs')
    result = subprocess.run(['node', str(runner)], input=json.dumps({'paths': paths, 'patterns': patterns}),
                            capture_output=True, text=True, check=True, timeout=30)
    return json.loads(result.stdout)


def classify(paths, files_complete, author, rules, *, excluded_prefixes=(), infrastructure=()):
    if not isinstance(paths, list) or any(not valid_path(path) for path in paths):
        raise ValueError('paths must be safe relative repository paths')
    if len(set(paths)) != len(paths):
        raise ValueError('duplicate changed paths')
    if not isinstance(files_complete, bool):
        raise ValueError('files_complete must be boolean')
    if not isinstance(author, dict) or not isinstance(author.get('metadata_verified'), bool):
        raise ValueError('trusted author metadata status is required')
    if rules.get('schemaVersion') != 1 or not isinstance(rules.get('rules'), list):
        raise ValueError('invalid rule set')
    source_paths = [path for path in paths if not path.startswith(tuple(excluded_prefixes))]
    evidence = {}
    patterns = [glob_patterns(rule) for rule in rules['rules']]
    matched = match_paths(source_paths, [*patterns, list(infrastructure)])
    for rule, matches in zip(rules['rules'], matched[:-1], strict=True):
        if not isinstance(rule.get('labels'), list) or not rule['labels'] or any(not isinstance(label, str) or not label for label in rule['labels']):
            raise ValueError('invalid label rule')
        for label in rule['labels']:
            if matches:
                evidence.setdefault(label, set()).update(matches)
    verified_dependabot = (author['metadata_verified'] and author.get('type') == 'Bot'
                           and author.get('login') == 'dependabot[bot]')
    if paths and files_complete and len(source_paths) == len(paths) and all(
            path.startswith('docs/') or path.lower().endswith('.md') for path in paths):
        evidence['type: documentation'] = set(paths)
    elif paths and files_complete:
        if len(source_paths) == len(paths) and verified_dependabot and all(
                path.rsplit('/', 1)[-1] in NPM_MANIFESTS for path in paths):
            evidence['type: dependency'] = set(paths)
        if set(matched[-1]) == set(paths):
            evidence['type: infrastructure'] = set(paths)
        test_paths = set().union(*(matches for name, matches in evidence.items() if name.startswith('test: ')))
        if set(paths) == test_paths:
            evidence['type: test'] = test_paths
    provenance = ['automation: dependabot'] if verified_dependabot else []
    covered = set().union(*evidence.values()) if evidence else set()
    return {
        'mode': 'proposal-only',
        'executable': False,
        'filesComplete': files_complete,
        'candidates': [{'name': name, 'evidencePaths': sorted(values)} for name, values in sorted(evidence.items())],
        'provenanceCandidates': provenance,
        'needsInvestigation': not files_complete or not paths or bool(set(paths) - covered),
        'limitations': ['No labels are added or removed.', 'Partial file lists cannot establish complete classification.',
                        'Priority, severity, risk, approvals, review exemptions, and protected controls are not inferred.'],
    }
