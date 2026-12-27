import copy
from pathlib import Path
import subprocess
import unittest
from unittest.mock import Mock

from autolabel.__main__ import propose
from autolabel.classify import glob_patterns, match_paths
from autolabel.config import load
from autolabel.github import GitHub
from autolabel.writer import apply

ROOT = Path(__file__).resolve().parents[1]


class ShadowTests(unittest.TestCase):
    def test_matcher_preserves_literal_paths_and_dotfiles(self):
        patterns = [glob_patterns({'path': 'src/a[1].py'}), glob_patterns({'basenames': ['.config']}),
                    glob_patterns({'prefix': 'src/', 'suffixes': ['.py']})]
        self.assertEqual(match_paths(['src/a[1].py', 'src/a1.py', '.config', 'a/.config'], patterns),
                         [['src/a[1].py'], ['.config', 'a/.config'], ['src/a[1].py', 'src/a1.py']])

    def test_generated_paths_are_excluded_from_proposals(self):
        config = load(ROOT / 'examples/repository.json')
        config['excludedPrefixes'] = ['src/generated/']
        data = {'paths': ['src/generated/output.py', 'src/service.py'],
                'filesComplete': False, 'author': {'metadata_verified': False}}
        result = propose(config, 'pull-request', data)
        self.assertFalse(result['executable'])
        self.assertEqual(result['candidates'], [{'name': 'layer: backend', 'evidencePaths': ['src/service.py']}])

    def test_cli_rejects_caller_mismatch_before_network(self):
        cli = subprocess.run(['python3', '-B', '-m', 'autolabel', 'shadow',
                              'examples/repository.json', 'issue', '1', '--caller', 'other/service'],
                             cwd=ROOT, capture_output=True)
        self.assertEqual(cli.returncode, 1)

    def test_changed_repository_fails_closed(self):
        config = load(ROOT / 'examples/repository.json')
        client = GitHub(config)
        client._api = Mock(return_value={'id': 1, 'full_name': config['repository']})
        with self.assertRaises(ValueError):
            client.snapshot(1, 'pull-request')
        client._api.assert_called_once_with('')


class WriterTests(unittest.TestCase):
    def setUp(self):
        self.config = load(ROOT / 'examples/repository.json')
        self.item = {'number': 3, 'kind': 'pull-request', 'id': 5, 'state': 'open', 'head': 'a' * 40,
                     'draft': False, 'filesComplete': True, 'paths': ['src/service.py'],
                     'author': {'metadata_verified': False}, 'labels': ['manual', 'merge: hold']}
        self.approval = {'repositoryId': self.config['repositoryId'], 'snapshot': copy.deepcopy(self.item),
                         'actor': 'operator[bot]', 'labels': ['layer: backend']}
        self.api = Mock(repository_id=self.config['repositoryId'], repository=self.config['repository'])
        self.api.snapshot.side_effect = lambda *_: copy.deepcopy(self.item)
        self.api.definition.return_value = {'name': 'layer: backend', 'color': '006b75', 'description': 'Backend code'}
        self.events = {}
        self.api.label_events.side_effect = lambda _: dict(self.events)
        self.evidence = Mock()
        self.guard = Mock(return_value=True)

    def execute(self):
        return apply(self.api, self.approval, self.config, guard=self.guard, evidence=self.evidence)

    def test_post_is_additive_and_repeated_reviewed_state_is_idempotent(self):
        def post(number, labels):
            self.item['labels'] = sorted([*self.item['labels'], *labels])
            self.events[1] = ('labeled', labels[0], 'operator[bot]')

        self.api.add.side_effect = post
        self.assertEqual(self.execute(), 'applied-and-verified')
        self.api.add.assert_called_once_with(3, ['layer: backend'])
        self.assertEqual(self.item['labels'], ['layer: backend', 'manual', 'merge: hold'])
        self.assertEqual(self.execute(), 'stale')
        self.approval['snapshot'] = copy.deepcopy(self.item)
        self.assertEqual(self.execute(), 'already-present')
        self.api.add.assert_called_once()

    def test_protected_or_overlapping_manual_labels_stop_before_post(self):
        self.approval['labels'] = ['merge: hold']
        with self.assertRaises(ValueError):
            self.execute()
        self.approval['labels'] = ['layer: backend']
        self.approval['snapshot']['labels'].append('Layer: manual')
        with self.assertRaises(ValueError):
            self.execute()
        self.api.add.assert_not_called()

    def test_rejected_gate_and_ambiguous_post_never_retry(self):
        self.guard.return_value = False
        self.assertEqual(self.execute(), 'denied')
        self.api.add.assert_not_called()
        self.guard.return_value = True
        self.api.add.side_effect = subprocess.TimeoutExpired('gh', 45)
        self.assertEqual(self.execute(), 'write-outcome-uncertain')
        self.api.add.assert_called_once()
        self.assertEqual(self.evidence.call_args.args[0]['status'], 'write-outcome-uncertain')

    def test_readback_without_native_event_is_uncertain(self):
        def post(number, labels):
            self.item['labels'] = sorted([*self.item['labels'], *labels])

        self.api.add.side_effect = post
        self.assertEqual(self.execute(), 'write-outcome-uncertain')
        self.api.add.assert_called_once()

    def test_cross_repository_approval_cannot_post(self):
        self.approval['repositoryId'] += 1
        with self.assertRaises(ValueError):
            self.execute()
        self.api.add.assert_not_called()
