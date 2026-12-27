"""Read-only CLI for evidence projection and GitHub shadow runs."""
import argparse
from dataclasses import asdict
from datetime import datetime
import json
from pathlib import Path
import subprocess
import sys

from .classify import classify
from .config import load
from .deadlines import calculate
from .github import GitHub
from .issues import classify_issue_type
from .review import Evidence, Review, evaluate


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8'))


def propose(config, kind, evidence):
    if kind == 'issue':
        result = classify_issue_type(evidence.get('type'), verified=evidence['verified'],
                                     labels_complete=evidence['labelsComplete'],
                                     current_labels=evidence['labels'], type_map=config.get('issueTypes', {}))
        return result
    result = classify(evidence['paths'], evidence['filesComplete'], evidence['author'],
                      {'schemaVersion': 1, 'rules': config['pathRules']},
                      excluded_prefixes=config.get('excludedPrefixes', []),
                      infrastructure=config.get('infrastructureGlobs', []))
    result['registeredCandidates'] = [item['name'] for item in result['candidates']
                                      if item['name'] in config['registry']
                                      and config['registry'][item['name']]['kind'] != 'issue']
    return result


def shadow(config, kind, number):
    client = GitHub(config)
    before = client.snapshot(number, kind)
    if before != client.snapshot(number, kind):
        raise ValueError('native evidence changed during shadow observation')
    candidates = {}
    if before['state'] == 'open' and not before.get('draft', False):
        candidates = propose(config, kind, {**before, 'verified': True, 'labelsComplete': True})
    return {'mode': 'shadow', 'repositoryId': config['repositoryId'], 'number': number,
            'kind': kind, 'result': candidates}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('plan', 'shadow'):
        command = commands.add_parser(name)
        command.add_argument('config', type=Path)
        command.add_argument('kind', choices=('issue', 'pull-request'))
        if name == 'shadow':
            command.add_argument('number', type=int)
            command.add_argument('--caller', help='required repository slug when called from a workflow')
        else:
            command.add_argument('input', type=Path)
    review = commands.add_parser('review')
    review.add_argument('input', type=Path)
    deadline = commands.add_parser('deadline')
    deadline.add_argument('policy', type=Path)
    deadline.add_argument('input', type=Path)
    args = parser.parse_args()
    try:
        if args.command in ('plan', 'shadow'):
            config = load(args.config)
            if args.command == 'shadow':
                if args.caller is not None and args.caller.casefold() != config['repository'].casefold():
                    raise ValueError('caller repository mismatch')
                output = shadow(config, args.kind, args.number)
            else:
                output = propose(config, args.kind, read_json(args.input))
        elif args.command == 'review':
            values = read_json(args.input)
            values['reviews'] = tuple(Review(**{**row, 'submitted_at': datetime.fromisoformat(row['submitted_at'])})
                                      for row in values['reviews'])
            for key in ('requested_reviewers', 'requested_teams'):
                values[key] = tuple(values[key])
            output = asdict(evaluate(Evidence(**values)))
        else:
            values = read_json(args.input)
            for key in ('start', 'now'):
                if values[key] is not None:
                    values[key] = datetime.fromisoformat(values[key])
            output = asdict(calculate(read_json(args.policy), **values))
        print(json.dumps(output, indent=2, sort_keys=True))
    except (ValueError, TypeError, KeyError, AttributeError, OSError, subprocess.SubprocessError) as exc:
        print(f'observation failed ({type(exc).__name__})', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
