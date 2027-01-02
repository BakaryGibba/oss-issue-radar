# OSS Issue Radar

**Find new, unclaimed issues in the open-source projects you care about, and see how each project wants you to contribute before you start.**

Every few hours, a GitHub Action checks your watchlist and opens one issue in your repository, which reaches you as an ordinary GitHub notification. Set it up by adding one workflow file; there is nothing to host or install.

![A real radar report: a GitHub issue listing two unclaimed llama_index issues with their Claim and Rules columns](docs/report.png)

Projects with stricter rules show them in the same columns:

> | Project | Issue | Opened | Claim | Rules |
> | --- | --- | --- | --- | --- |
> | pandas-dev/pandas | #72575 DOC: sum/prod/sem/var/std docstrings still warn that axis=None is deprecated | 2026-12-03 | comment `/take` | AI use must be disclosed, AGENTS.md |
> | SimpleITK/SimpleITK | #2851 Python Image operators do not return NotImplemented for numpy arrays | 2026-12-01 | comment first | AGENTS.md |
> | Project-MONAI/MONAI | #9276 Package `squeeze_and_excitation` Doesn't Exist | 2026-11-12 | comment first | has AI guidance, AGENTS.md |

## Quick start (2 minutes, nothing to install)

**Option A: add one file to any repository you own.** Create `.github/workflows/oss-radar.yml`:

```yaml
name: OSS Issue Radar
on:
  schedule:
    - cron: "17 */3 * * *"   # every 3 hours
  workflow_dispatch:
permissions:
  issues: write
jobs:
  radar:
    runs-on: ubuntu-latest
    steps:
      - uses: BakaryGibba/oss-issue-radar@v1
        with:
          watchlist: data-science   # or ml-ai, llm-agents, search-retrieval, medical-imaging
```

Then open the **Actions** tab, run **OSS Issue Radar** once, and your first report appears in the **Issues** tab. The repository needs Issues turned on.

**Option B: copy the whole radar.** Click **Use this template**, then **Create a new repository**, then enable workflows in the **Actions** tab. You get the code too, so you can change the filters, and [`watchlist.json`](watchlist.json) follows 102 machine learning and data projects.

### Your own watchlist

Put a JSON file in your repository (see [Configure](#configure)) and check the repository out first:

```yaml
    steps:
      - uses: actions/checkout@v7
      - uses: BakaryGibba/oss-issue-radar@v1
        with:
          watchlist: my-watchlist.json
```

| Input | Default | |
| --- | --- | --- |
| `watchlist` | `ml-ai` | a [starter list](#starter-watchlists) name, or the path of your own JSON file; [several](#follow-several-watchlists) can be separated by commas |
| `languages` | _(all)_ | [filter projects by their primary language](#filter-projects-by-language), ignoring case |
| `close-previous` | `true` | close the previous report when a new one opens, so only the latest stays open |
| `token` | `github.token` | token used to read projects and open the report |
| `webhook-url` | _(none)_ | optional Slack or Discord webhook; gets a one-line summary when a report opens |

To also get pinged in Slack or Discord, create an incoming webhook there, store it as a repository secret, and pass it:

```yaml
        with:
          watchlist: data-science
          webhook-url: ${{ secrets.RADAR_WEBHOOK }}
```

The message is one line — how many new issues, and a link to the report. Slack and Discord webhooks are told apart by their URL, so the same input works for both.

### Follow several watchlists

Separate names or paths with commas to get one report covering all of them:

```yaml
        with:
          watchlist: web, javascript
```

Each list keeps its own settings (`lookback_days`, `max_comments`, `exclude_labels`, …), and an issue found by two lists is listed once. Paths of your own files work the same way, after `actions/checkout`.

If the radar helps you find an issue, please [star the repository](https://github.com/BakaryGibba/oss-issue-radar). It helps other contributors find it too.

### Filter projects by language

This example follows Python and Go projects across two watchlists.

```yaml
        with:
          watchlist: ml-ai, cloud-native
          languages: python, go
```

The filter uses each project's primary language on GitHub. A Python project can still have an issue about C++ code. With a filter, the radar logs each skipped project, including projects with no primary language. Leave `languages` empty to include all projects. GitHub labels some Python projects, such as SHAP and Flax, as Jupyter Notebook; use `languages: python, jupyter notebook` to keep them.

## Why the Claim and Rules columns matter

Projects differ in how they want contributions, and maintainers are spending more and more time on pull requests that ignore their rules. pandas, for example, assigns issues through a `/take` comment, requires AI use to be disclosed, and asks AI-assisted contributors to follow its `AGENTS.md`. Other projects restrict AI-generated work altogether.

For every project in a report, the radar reads `AGENTS.md`, `CONTRIBUTING`, the pull request template and the project's workflow bots, and tells you:

- **Claim**: how to claim the issue (comment `/take`, comment `/assign`, or comment first and wait for a reply);
- **Rules**: whether the project restricts AI-generated work, requires AI disclosure or has AI guidance, with a link to its `AGENTS.md` if it has one.

These columns are hints taken from the project's own files. Read the linked files before you start.

## What gets filtered out

An issue is skipped if it:

- already has a linked pull request or an assignee;
- has a comment claiming the work ("I'd like to work on this", `/take`, "I opened a PR", …);
- was filed by someone who says they will fix it themselves ("I have a fix ready", "happy to send a PR", …);
- is a tracking issue or RFC;
- has more than two comments, or an excluded label (`wontfix`, `question`, …).

Every issue is reported once. Reports carry the `radar-report` label, and an issue listed in a recent report is not listed again, so there is no state file to commit.

## Starter watchlists

| File | Projects |
| --- | --- |
| [`watchlists/ml-ai.json`](watchlists/ml-ai.json) | Transformers, PyTorch, scikit-learn, JAX, Keras, MLX, XGBoost, SHAP… (26) |
| [`watchlists/data-science.json`](watchlists/data-science.json) | pandas, NumPy, SciPy, Matplotlib, Polars, Arrow, xarray, Dask… (19) |
| [`watchlists/llm-agents.json`](watchlists/llm-agents.json) | vLLM, SGLang, llama.cpp, LangChain, LlamaIndex, DSPy, DeepSpeed… (16) |
| [`watchlists/search-retrieval.json`](watchlists/search-retrieval.json) | FAISS, Sentence Transformers, MTEB, Lucene, OpenSearch, Qdrant… (11) |
| [`watchlists/web.json`](watchlists/web.json) | FastAPI, Flask, Starlette, SQLAlchemy, Litestar… (8) |
| [`watchlists/javascript.json`](watchlists/javascript.json) | Node.js, TypeScript, Vite, Next.js, Svelte, ESLint, Prettier, Babel, Vue, webpack, Jest, Vitest (12) |
| [`watchlists/cloud-native.json`](watchlists/cloud-native.json) | Kubernetes, Prometheus, Grafana, Helm, OpenTelemetry, containerd, Cilium, Caddy… (14) |
| [`watchlists/medical-imaging.json`](watchlists/medical-imaging.json) | MONAI, SimpleITK, nnU-Net, NiBabel, TorchIO, 3D Slicer (7) |

## Configure

Each entry in `repos` is either:

- `"owner/name"`: every new issue, looking back `lookback_days` (7). Best for small and medium projects.
- `{"repo": "owner/name", "labels": [...], "exclude_labels": [...]}`: only issues with one of `labels`, looking back `labelled_lookback_days` (30). Use `labels` for very large projects, so that only issues meant for outside contributors (`good first issue`, `help wanted`, …) appear — label names must match the repository's labels exactly, or nothing is found. Per-entry `exclude_labels` is optional and adds to the top-level `exclude_labels` list for that project only (matched case-insensitively).

Other settings: `max_comments` (2) and `exclude_labels`. Each project costs about 2 points of the GitHub API's 5,000-points-an-hour limit, so a few hundred projects is fine.

## Run locally

```bash
GITHUB_TOKEN=$(gh auth token) python radar.py                          # dry run: prints candidates
GITHUB_TOKEN=$(gh auth token) WATCHLIST=data-science python radar.py   # try a starter list
GITHUB_TOKEN=$(gh auth token) WATCHLIST=web,javascript python radar.py   # several lists
GITHUB_TOKEN=$(gh auth token) WATCHLIST=ml-ai,cloud-native LANGUAGES=python,go python radar.py
```

The radar uses only the Python standard library.

## Check a watchlist

`--check` goes through the projects and labels in a watchlist and reports the entries that no longer work:

```bash
GITHUB_TOKEN=$(gh auth token) python radar.py --check                     # every file in watchlists/
GITHUB_TOKEN=$(gh auth token) python radar.py --check watchlists/web.json # one file (or a starter name)
```

It reports projects that are missing, moved, archived or have GitHub Issues turned off, and labels the project doesn't have (labels are compared without regard to case, and a close match suggests the project's exact spelling). The exit code is 1 when it finds a problem, so it can run in CI.

## Contributions found with it

- [MONAI #9278](https://github.com/Project-MONAI/MONAI/pull/9278): spatial and channel squeeze-and-excitation layers, and a fix for the QuickNAT network (merged)
- [SimpleITK #2855](https://github.com/SimpleITK/SimpleITK/pull/2855): Python image operators now return `NotImplemented` for unsupported types, so NumPy arrays work on either side (merged)
- [pandas #72623](https://github.com/pandas-dev/pandas/pull/72623) and [#72624](https://github.com/pandas-dev/pandas/pull/72624): documentation fixes (merged)

Found something with your radar? Open a pull request adding it here.

## Contributing

The easiest way to help is to improve the watchlists: add projects you know well to a starter list, fix a label name, or start a list for a new field. Reports of false positives (an issue that was already claimed, or a rule the radar misread) are very welcome too. See [CONTRIBUTING.md](CONTRIBUTING.md) and the [good first issues](https://github.com/BakaryGibba/oss-issue-radar/labels/good%20first%20issue).

## Contributors

Thank you to everyone whose work is part of the radar:

- [@haseemajaz](https://github.com/haseemajaz): tests for the claim patterns ([#66](https://github.com/BakaryGibba/oss-issue-radar/pull/66))
- [@badrisatyam1-ctrl](https://github.com/badrisatyam1-ctrl): ignoring closed pull requests that did not fix an issue ([#76](https://github.com/BakaryGibba/oss-issue-radar/pull/76))
- [@Phantom6Paradise7](https://github.com/Phantom6Paradise7): the web watchlist ([#64](https://github.com/BakaryGibba/oss-issue-radar/pull/64))
- [@sy815twty-spec](https://github.com/sy815twty-spec): Slack and Discord notifications ([#83](https://github.com/BakaryGibba/oss-issue-radar/pull/83))
- [@Aaryanvyas](https://github.com/Aaryanvyas): better claim detection, tests for the rules reader, and per-project label exclusions ([#84](https://github.com/BakaryGibba/oss-issue-radar/pull/84), [#87](https://github.com/BakaryGibba/oss-issue-radar/pull/87), [#89](https://github.com/BakaryGibba/oss-issue-radar/pull/89))
- [@virtuallynaman](https://github.com/virtuallynaman): retries when the GitHub API has a temporary error ([#91](https://github.com/BakaryGibba/oss-issue-radar/pull/91))
- [@2389400626lh-ops](https://github.com/2389400626lh-ops): flagging projects closed to outside contributors ([#98](https://github.com/BakaryGibba/oss-issue-radar/pull/98))
- [@Brilliancoder](https://github.com/Brilliancoder): catching reporters who plan to fix their own issue ([#121](https://github.com/BakaryGibba/oss-issue-radar/pull/121))
- [@chiragjangiir](https://github.com/chiragjangiir): the cloud-native watchlist ([#125](https://github.com/BakaryGibba/oss-issue-radar/pull/125))
- [@LokeshBalaji-11](https://github.com/LokeshBalaji-11): corrections to the watchlist table ([#128](https://github.com/BakaryGibba/oss-issue-radar/pull/128))
- [@jeremyjpj0916](https://github.com/jeremyjpj0916): the JavaScript and TypeScript watchlist ([#130](https://github.com/BakaryGibba/oss-issue-radar/pull/130))
- [@IrisBud](https://github.com/IrisBud): the missing lists in the suggestion form ([#138](https://github.com/BakaryGibba/oss-issue-radar/pull/138))
- [@ReeceHarding](https://github.com/ReeceHarding): following several watchlists in one run ([#140](https://github.com/BakaryGibba/oss-issue-radar/pull/140))
- [@ironutility1996-stack](https://github.com/ironutility1996-stack): catching reporters who already have a patch ([#145](https://github.com/BakaryGibba/oss-issue-radar/pull/145))
- [@Djekia](https://github.com/Djekia): results on the Actions run page, and the watchlist checker ([#146](https://github.com/BakaryGibba/oss-issue-radar/pull/146), [#164](https://github.com/BakaryGibba/oss-issue-radar/pull/164))
- [@4onv](https://github.com/4onv): filtering projects by language ([#161](https://github.com/BakaryGibba/oss-issue-radar/pull/161))
- [@aayushprsingh](https://github.com/aayushprsingh): updating outdated watchlist entries ([#167](https://github.com/BakaryGibba/oss-issue-radar/pull/167))

## License

[MIT](LICENSE)
