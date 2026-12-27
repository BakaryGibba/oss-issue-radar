# Contributing

Thanks for helping. The radar is small (one Python file, standard library only), so most changes are quick to review.

## Ways to help

- **Watchlists.** Add projects you know well to a list in [`watchlists/`](watchlists/), fix a label name, or start a list for a new field (web, Rust, climate, security…). For very large projects, use the `{"repo": ..., "labels": [...]}` form so only issues meant for outside contributors appear, and copy the label names exactly from the project's labels page.

  A project fits a watchlist when it is at least 3 months old, has recent activity, is used by people other than its author, and merges pull requests from outside contributors. You can suggest your own project if it meets this; please say that you maintain it.
- **False positives.** If the radar reported an issue that was already claimed, or misread a project's claim method or AI policy, open a [false positive report](https://github.com/BakaryGibba/oss-issue-radar/issues/new?template=false-positive.yml) with a link to the issue.
- **Code.** Pick a [good first issue](https://github.com/BakaryGibba/oss-issue-radar/labels/good%20first%20issue), comment that you are taking it, and open a pull request.

## Claiming an issue

- Comment on the issue to claim it, with a line or two on your plan. A maintainer will assign it to you.
- One issue at a time: open a pull request for your current issue before you claim another one. This keeps issues free for other people.
- If an assigned issue has no pull request and no update for 7 days, it becomes free again so someone else can take it. If you need more time, just leave a comment.
- Please don't claim an issue that is already assigned to someone else.

## Before you open a pull request

Run the radar once against a starter list and check that the output still makes sense:

```bash
GITHUB_TOKEN=$(gh auth token) WATCHLIST=medical-imaging python radar.py
```

This is a dry run: it prints candidates and changes nothing. Also run the tests with `python -m unittest`. Keep the radar free of third-party dependencies, so the Action starts in seconds.

If you used an AI assistant, say so in the pull request. That's fine here; we just want reviewers to know.

## Support the project

Every merged contribution is credited in the README's [Contributors](README.md#contributors) section. We also ask every contributor for two small things that help the project grow:

1. **Star the repository** if you think the radar is useful. Stars are how other contributors find it, and more contributors means more projects covered.
2. **Try the radar yourself.** The [quick start](README.md#quick-start-2-minutes-nothing-to-install) takes two minutes and may find your next contribution.

Neither affects whether your pull request is reviewed or merged.
