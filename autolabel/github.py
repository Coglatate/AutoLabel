"""Repository-bound GitHub reads and an explicitly separate additive transport."""
import json
import subprocess
from urllib.parse import quote


class GitHub:
    def __init__(self, config):
        self.repository = config['repository']
        self.repository_id = config['repositoryId']
        self.base_branch = config['baseBranch']
        self.root = 'repos/' + self.repository

    def _api(self, endpoint, *, labels=None, pages=False):
        command = ['gh', 'api', '--hostname', 'github.com', self.root + endpoint]
        if pages:
            command += ['--paginate']
        if labels is not None:
            command += ['--method', 'POST', '--input', '-']
        result = subprocess.run(command, input=json.dumps({'labels': labels}) if labels is not None else None,
                                capture_output=True, text=True, timeout=45, check=True)
        if not pages:
            return json.loads(result.stdout)
        decoder = json.JSONDecoder()
        remaining = result.stdout.lstrip()
        rows = []
        while remaining:
            page, end = decoder.raw_decode(remaining)
            if not isinstance(page, list):
                raise ValueError('expected GitHub array page')
            rows.extend(page)
            remaining = remaining[end:].lstrip()
        return rows

    def verify_repository(self):
        repo = self._api('')
        if repo['id'] != self.repository_id or repo['full_name'].casefold() != self.repository.casefold():
            raise ValueError('GitHub repository identity changed')

    def snapshot(self, number, kind):
        if type(number) is not int or number < 1 or kind not in ('issue', 'pull-request'):
            raise ValueError('invalid native item identity')
        self.verify_repository()
        issue = self._api(f'/issues/{number}')
        if issue['number'] != number or ('pull_request' in issue) != (kind == 'pull-request'):
            raise ValueError('native item kind or number mismatch')
        labels = self._api(f'/issues/{number}/labels?per_page=100', pages=True)
        names = sorted(label['name'] for label in labels)
        if len(names) != len(set(map(str.casefold, names))):
            raise ValueError('duplicate labels in native snapshot')
        item = {'id': issue['id'], 'number': number, 'kind': kind, 'state': issue['state'], 'labels': names}
        if kind == 'issue':
            issue_type = issue.get('type')
            return {**item, 'type': issue_type['name'] if issue_type else None}
        pr = self._api(f'/pulls/{number}')
        if (pr['number'] != number or pr['base']['repo']['id'] != self.repository_id
                or pr['base']['ref'] != self.base_branch or pr['state'] != item['state']):
            raise ValueError('native PR repository, base or state mismatch')
        files = self._api(f'/pulls/{number}/files?per_page=100', pages=True)
        paths = sorted(file['filename'] for file in files)
        return {**item, 'head': pr['head']['sha'], 'draft': pr['draft'],
                'author': {'metadata_verified': True, 'login': pr['user']['login'], 'type': pr['user']['type']},
                'paths': paths, 'filesComplete': len(paths) == len(set(paths)) == pr['changed_files']}

    def definition(self, name):
        return self._api('/labels/' + quote(name, safe=''))

    def label_events(self, number):
        rows = self._api(f'/issues/{number}/events?per_page=100', pages=True)
        result = {}
        for event in rows:
            if event['event'] in ('labeled', 'unlabeled'):
                if event['id'] in result:
                    raise ValueError('duplicate native event')
                result[event['id']] = (event['event'], event['label']['name'], (event['actor'] or {}).get('login'))
        return result

    def add(self, number, labels):
        self._api(f'/issues/{number}/labels', labels=labels)
