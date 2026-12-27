"""Bounded additive operation for a trusted caller with an external write gate."""
import subprocess

from .classify import classify


def apply(api, approval, config, *, guard, evidence):
    """Execute an exact reviewed PR snapshot and label set once per caller admission."""
    if (approval['repositoryId'] != config['repositoryId'] or api.repository_id != config['repositoryId']
            or api.repository.casefold() != config['repository'].casefold()):
        raise ValueError('writer repository mismatch')
    before = approval['snapshot']
    number = before['number']
    requested = approval['labels']
    registry = config['registry']
    if (before['kind'] != 'pull-request' or before['state'] != 'open' or before['draft'] is not False
            or before['filesComplete'] is not True or not before['head']
            or not isinstance(requested, list) or not 1 <= len(requested) <= 4
            or requested != sorted(set(requested)) or not approval['actor']):
        raise ValueError('invalid reviewed additive operation')
    existing = set(before['labels'])
    occupied = {name.split(':', 1)[0].strip().casefold() for name in existing}
    for name in requested:
        label = registry[name]
        if (label['owner'] != 'autolabel' or label['kind'] == 'issue' or label['protected']
                or not label['additive'] or (
                    name not in existing and name.split(':', 1)[0].casefold() in occupied)):
            raise ValueError('protected label, ownership, or manual namespace conflict')
    current = api.snapshot(number, 'pull-request')
    if current != before:
        return 'stale'
    if set(requested) <= existing:
        return 'already-present'
    result = classify(before['paths'], True, before['author'],
                      {'schemaVersion': 1, 'rules': config['pathRules']},
                      excluded_prefixes=config.get('excludedPrefixes', ()),
                      infrastructure=config.get('infrastructureGlobs', ()))
    if not set(requested) <= {item['name'] for item in result['candidates']}:
        return 'ineligible'
    additions = sorted(set(requested) - existing)

    def definitions_match():
        for name in additions:
            native = api.definition(name)
            if (native['name'] != name or native['color'].casefold() != registry[name]['color'].casefold()
                    or (native['description'] or '') != registry[name]['description']):
                return False
        return True

    if not definitions_match():
        return 'definition-drift'
    prior_events = api.label_events(number)
    evidence({'status': 'write-intent', 'repositoryId': config['repositoryId'],
              'number': number, 'head': before['head'], 'labels': additions})
    if guard(approval) is not True:
        return 'denied'
    if api.snapshot(number, 'pull-request') != before or api.label_events(number) != prior_events:
        return 'stale'
    try:
        api.add(number, additions)
        expected_snapshot = {**before, 'labels': sorted(existing | set(additions))}
        after_events = api.label_events(number)
        new_events = sorted(after_events.keys() - prior_events.keys())
        expected_events = sorted(('labeled', name, approval['actor']) for name in additions)
        if (api.snapshot(number, 'pull-request') != expected_snapshot
                or not definitions_match() or any(after_events.get(key) != row for key, row in prior_events.items())
                or sorted(after_events[key] for key in new_events) != expected_events):
            raise ValueError('native write postcondition drift')
    except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
        evidence({'status': 'write-outcome-uncertain', 'number': number})
        return 'write-outcome-uncertain'
    evidence({'status': 'applied-and-verified', 'number': number, 'nativeEventIds': new_events})
    return 'applied-and-verified'
