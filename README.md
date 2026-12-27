# AutoLabel

AutoLabel projects GitHub issue types, changed paths, review state and review deadlines into label proposals. Repository owners provide their own registry, path rules, target repository and trust policy.

## Run

Use Python 3.11 or later, Node.js 24, npm, and GitHub CLI for live observation.

```sh
npm ci --ignore-scripts
npm test
python3 -B -m autolabel plan examples/repository.json pull-request examples/pr-evidence.json
```

Copy the example configuration into your repository as `.github/autolabel.json`. Supply the actual repository name and numeric ID, target base branch and exact registry definitions. Use `path` for a literal filename, `basenames` for filenames at any depth, and `prefix` with optional `suffixes` for directory rules. `excludedPrefixes` removes generated files from evidence. `infrastructureGlobs` is an optional caller-owned list of infrastructure patterns. The `issueTypes` mapping consumes verified native Issue Type names. Keep labels used by CI, merge, security, and release rules marked protected.

Run a read-only observation with a repository-scoped credential with Issues read and Pull requests read. For private checkouts grant Contents read to the workflow token.

```sh
python3 -B -m autolabel shadow .github/autolabel.json pull-request 123
python3 -B -m autolabel shadow .github/autolabel.json issue 456
python3 -B -m autolabel review review-evidence.json
python3 -B -m autolabel deadline deadline-policy.json deadline-evidence.json
```

The `review` input is the normalized [Evidence object](autolabel/review.py). Each review requires a timestamp with an offset, its submitted head, and eligibility and subsequent-change evidence from a trusted adapter. Use null for unknown eligibility. The deadline input accepts `kind`, `start`, `now`, `is_open`, `is_draft`, `is_deferred` and optional `priority`. The [deadline policy fixture](tests/deadline-policy.json) shows the elapsed calendar hours configuration.

## Reusable shadow workflow

Call from a scheduled or manually dispatched workflow on the caller's default branch. Use the same reviewed AutoLabel commit for both pins.

```yaml
permissions:
  contents: read
  issues: read
  pull-requests: read
jobs:
  shadow:
    uses: Coglatate/AutoLabel/.github/workflows/shadow.yml@<reviewed-full-commit>
    with:
      tool-revision: <reviewed-full-commit>
      kind: pull-request
      number: 123
```

The workflow checks the caller against the configured repository and compares two native reads before emitting a proposal artifact. Choose artifact retention and access based on the caller repository. Path evidence can contain repository filenames.

## Writer integration boundary

The reusable workflow and CLI offer proposal paths. A production integration can call the additive writer library only with its own reviewed, single-use admission, emergency stop, write-ahead evidence retention and writer exclusion. The writer holds the exact repository, item, head, reviewed prestate and additions, checks native definitions and events, and sends one additive POST. GitHub does not provide an atomic condition on the head or label set for this API. A timeout or unverifiable native result is an uncertain write. Stop and reconcile the native events before considering a new approval. Review and deadline projections stay advisory in this slice.

See [migration scope and provenance](docs/migration.md) and [license](LICENSE).
