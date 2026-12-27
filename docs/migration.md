# Initial extraction

The reviewed source is Coglatate/Coglatas at `be6c5db9dbae7c5ada350f0f85a43f59c4605a79`. This commit is the public provenance baseline. Only the selected algorithms and relevant tests are included.

| Source asset | Classification | AutoLabel destination |
| --- | --- | --- |
| `scripts/label-classification/classify.py` | REFACTOR and REPLACE selector implementation | `autolabel/classify.py`, `autolabel/match.mjs` |
| `scripts/label-classification/classify_issue_type.py` | REFACTOR | `autolabel/issues.py` |
| `scripts/review-lifecycle/evaluate.py` | KEEP | `autolabel/review.py` |
| `scripts/review-lifecycle/deadlines.py` | KEEP | `autolabel/deadlines.py` |
| `scripts/label-classification/ordinary_pr_labels.py` | REFACTOR bounded additive protocol | `autolabel/writer.py`, `autolabel/github.py` |
| `.github/labels/registry.schema.json` | REFACTOR registry constraints | `autolabel/config.py`, `examples/repository.json` |
| `scripts/label-classification/test_classify_issue_type.py` | REFACTOR imports | `tests/test_issues.py` |
| `scripts/review-lifecycle/test_evaluate.py` | REFACTOR imports | `tests/test_review.py` |
| `scripts/review-lifecycle/test_deadlines.py` | REFACTOR imports and use standalone fixture | `tests/test_deadlines.py` |
| Date-stamped operational artifacts | REMOVE from transfer scope | Retained at source subject to its evidence policy |

The first-party license and copyright notice remain in `LICENSE`. Publishing this extraction does not establish a new license. npm installs the public `minimatch` package via its supported API. The lockfile fixes the exact published versions and integrity. The matcher uses BlueOak-1.0.0 and its resolved dependencies use permissive licenses recorded in the lockfile. Their package notices apply when redistributing them. The stock labeler action's replacement write path is outside the integration.

The source snapshot covered 203 provisional inventory rows. Membership in the previous 246-file inventory could not be recovered from its cited workspace paths or artifacts under the cited names. The 43-file net difference therefore cannot be assigned to individual deletions, additions, overlap or omissions. Cross-cutting CI and governance trust files remain outside this first transfer slice. Product path rules remain caller-owned and were reused directly in the local comparison without publishing a copy in AutoLabel.

Validation reused the source-revision baseline of 650 tests. AutoLabel's public matcher was compared against the existing selector over the same 4,710 cases. The compatibility claim covers path selectors. The remaining lifecycle and deadline layers use migrated regression suites. Tests of the writer exercise existing manual and protected labels, idempotency, wrong repository, denied admission, native event verification, and uncertain-write handling. AutoLabel's CI runs independently of the product repository.

This slice supports read-only pilot use. GitHub-native review acquisition, cross-repository hosted shadow qualification, single-use production admission and production writer integration are follow-up gates. Complete them for the selected caller and label set before any reviewed cutover.
