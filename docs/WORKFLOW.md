# Way of working

Work is planned in [GitHub issues](https://github.com/Almogma/GradeOrSell/issues) and reaches `main`
through pull requests. What is planned next is in the issues; [ROADMAP.md](ROADMAP.md) keeps the
acceptance criteria of what was built.

## Epic, feature, story

| Level | What it is | Ends when |
| --- | --- | --- |
| [Epic](https://github.com/Almogma/GradeOrSell/issues?q=is%3Aissue+label%3Aepic) | A lasting area of the product, such as prices | Never; a new one is rare |
| Feature | Something a user can do, a sub-issue of an epic | Its stories are closed |
| Story | One change that fits in one pull request, a sub-issue of a feature | Its pull request is merged |

A bug is an issue with the label `bug`, below the feature it breaks, or below the epic if none fits.
Upkeep that a user does not see, such as a library update, has the label `chore` and needs no issue.

A story says why, and **Done when**: what can be checked. If it needs more than one pull request, it
is a feature.

## Labels

- One for the kind: `epic`, `feature`, `story`, `bug` or `chore`.
- One for the epic: `area: collection`, `area: prices`, `area: grading`, `area: trading`,
  `area: scanner`, `area: alerts`, `area: interface` or `area: platform`.
- For open issues, where it stands: `status: in progress`, or `status: needs owner` when it waits for
  an answer or a yes. Without either it can be started. An issue that says "Not approved yet" is not
  started before the owner says so.

Pull requests carry the kind and the area too, because the notes of a version are built from them.

## Branches

One branch per story, from the latest `main`, with the number of its issue:

| Work | Branch | Example |
| --- | --- | --- |
| Story | `story/<issue>-<short-name>` | `story/124-alert-on-offers` |
| Bug | `fix/<issue>-<short-name>` | `fix/151-empty-price-list` |
| Upkeep | `chore/<short-name>` | `chore/node-26` |

Epics and features have no branch. A branch that lives for weeks drifts away from `main`, and the
server is updated from `main`, so each story is merged by itself. Work that must not be seen yet
stays behind a feature switch. A branch is deleted once it is merged.

## From an idea to `main`

1. Find the issue or open one below its feature. Look first: another thread may work on it.
2. Set `status: in progress` and branch.
3. Open a pull request with `Closes #<issue>` in its text, and the labels for kind and area.
4. Merge by squash when its checks are green. The issue closes by itself.
5. Remove `status: in progress`. Close the feature when its last story is closed.

A large change found on the way is a new issue, not part of the same pull request.

## What is tested, and when

Speed comes first: a change runs only the tests that belong to it, on your own computer and on GitHub.

| When | What runs |
| --- | --- |
| A pull request | Style and types, the API tests that `scripts/related_tests.py` names, the interface tests that import what changed, a build of the interface, and the browser tests whose own files changed |
| The owner asks | Everything: all tests, all browser tests, Windows, the backup, and the update of a full database |
| Every Monday | Known weaknesses in the libraries, nothing else |

Do not run everything on your own initiative, neither before a merge nor after it. What a change could
break and no check tried is said in its pull request, in one line below "Checked".

To run everything: open [CI](https://github.com/Almogma/GradeOrSell/actions/workflows/ci.yml), press
"Run workflow", and choose the branch. The update of a full database only does something when the
branch has a migration that the version in "since" does not.

## Versions

A version is a git tag `v<major>.<minor>.<patch>` on `main`, with a GitHub release.

- **Minor** (`v0.2.0`): at least one finished feature or story that a user notices.
- **Patch** (`v0.1.1`): only corrections.
- **Major** stays 0 until other people use the application.

Make one when there is something worth installing on the server, not for each merge:

1. In [CHANGELOG.md](../CHANGELOG.md), put the version and date above what is under "Unreleased", and
   leave an empty "Unreleased" on top. Merge that.
2. When everything was run on `main` and is green, the owner opens
   [a new release](https://github.com/Almogma/GradeOrSell/releases/new?target=main), types the version
   as the tag, presses "Generate release notes" and publishes. This makes the tag too, and lists the
   merged pull requests by kind.

Claude's cloud sessions may not create tags or releases. They prepare the changelog and give the
owner the link with the version filled in, by adding `&tag=v0.2.0&title=v0.2.0` to it.

`gos update` installs the latest `main`, which can be newer than the last version. A server can do this
every night, so what is merged can be live the next morning.
The numbers in `pyproject.toml` and `package.json` are not used for versions.

The repository is public. Issues and pull requests never hold collection data, server details,
keys or anything personal.
