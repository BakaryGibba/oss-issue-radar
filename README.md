# OSS Issue Radar

**Find new, unclaimed issues in the open-source projects you care about, and see how each project wants you to contribute before you start.**

Every few hours, a GitHub Action checks your watchlist and opens one issue in your repository, which reaches you as an ordinary GitHub notification:

![A real radar report: a GitHub issue listing two unclaimed llama_index issues with their Claim and Rules columns](docs/report.png)

Projects with stricter rules show them in the same columns:

> | Project | Issue | Opened | Claim | Rules |
> | --- | --- | --- | --- | --- |
> | pandas-dev/pandas | #72575 DOC: sum/prod/sem/var/std docstrings still warn that axis=None is deprecated | 2026-12-03 | comment `/take` | AI use must be disclosed, AGENTS.md |
> | SimpleITK/SimpleITK | #2851 Python Image operators do not return NotImplemented for numpy arrays | 2026-12-01 | comment first | AGENTS.md |
> | Project-MONAI/MONAI | #9276 Package `squeeze_and_excitation` Doesn't Exist | 2026-11-12 | comment first | has AI guidance, AGENTS.md |

## Quick start (2 minutes, nothing to install)

1. Click **Use this template**, then **Create a new repository**. Your copy starts with an empty history of reported issues.
2. Open the **Actions** tab, enable workflows, and run **Issue radar** once.
3. Your first report appears in the **Issues** tab. From then on it runs every 3 hours.

It watches 102 machine learning and data projects by default. To follow a different field, set `WATCHLIST` in [`.github/workflows/radar.yml`](.github/workflows/radar.yml) to one of the [starter lists](#starter-watchlists) below, or edit [`watchlist.json`](watchlist.json).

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

Every issue is reported once; `seen.json` remembers which.

## Starter watchlists

| File | Projects |
| --- | --- |
| [`watchlists/ml-ai.json`](watchlists/ml-ai.json) | Transformers, PyTorch, scikit-learn, JAX, Keras, MLX, XGBoost, SHAP… (26) |
| [`watchlists/data-science.json`](watchlists/data-science.json) | pandas, NumPy, SciPy, Matplotlib, Polars, Arrow, xarray, Dask… (20) |
| [`watchlists/llm-agents.json`](watchlists/llm-agents.json) | vLLM, SGLang, llama.cpp, LangChain, LlamaIndex, DSPy, DeepSpeed… (17) |
| [`watchlists/search-retrieval.json`](watchlists/search-retrieval.json) | FAISS, Sentence Transformers, MTEB, Lucene, OpenSearch, Qdrant… (11) |
| [`watchlists/medical-imaging.json`](watchlists/medical-imaging.json) | MONAI, SimpleITK, nnU-Net, NiBabel, TorchIO, 3D Slicer (7) |

## Configure

Each entry in `repos` is either:

- `"owner/name"`: every new issue, looking back `lookback_days` (7). Best for small and medium projects.
- `{"repo": "owner/name", "labels": [...]}`: only issues with one of those labels, looking back `labelled_lookback_days` (30). Use this for very large projects, so that only issues meant for outside contributors (`good first issue`, `help wanted`, …) appear. Label names must match the repository's labels exactly, or nothing is found.

Other settings: `max_comments` (2) and `exclude_labels`. Each project costs about 2 points of the GitHub API's 5,000-points-an-hour limit, so a few hundred projects is fine.

## Run locally

```bash
GITHUB_TOKEN=$(gh auth token) python radar.py                                       # dry run: prints candidates
GITHUB_TOKEN=$(gh auth token) WATCHLIST=watchlists/data-science.json python radar.py  # try a starter list
```

The radar uses only the Python standard library.

## Contributions found with it

- [MONAI #9278](https://github.com/Project-MONAI/MONAI/pull/9278): spatial and channel squeeze-and-excitation layers, and a fix for the QuickNAT network (merged)
- [pandas #72623](https://github.com/pandas-dev/pandas/pull/72623) and [#72624](https://github.com/pandas-dev/pandas/pull/72624): documentation fixes (merged)

Found something with your radar? Open a pull request adding it here.

## Contributing

The easiest way to help is to improve the watchlists: add projects you know well to a starter list, fix a label name, or start a list for a new field. Bug reports about false positives (an issue that was already claimed, or a rule the radar misread) are very welcome too.

## License

[MIT](LICENSE)
