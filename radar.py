"""Find new, unclaimed issues in open-source projects, with each project's contribution rules.

Reads one or more watchlists (watchlist.json, or those named by $WATCHLIST),
queries the GitHub GraphQL API, and filters out issues that already have a linked pull
request, an assignee, a claim comment, or a reporter who said they want to fix
it themselves. For each project with a candidate it also reads AGENTS.md,
CONTRIBUTING and the PR template to report how to claim an issue and what the
project's AI policy is.

Reports are GitHub issues labelled "radar-report" in your repository. They are
also the radar's memory: an issue listed in a report from the last few weeks is
not reported again, so there is no state file to commit.

Usage:
    python radar.py              # print candidates (dry run)
    python radar.py --notify     # also open a GitHub issue listing them
Environment:
    GITHUB_TOKEN       required
    GITHUB_REPOSITORY  owner/name of the repository that receives reports
    WATCHLIST          a watchlist file, or a starter list name such as "data-science";
                       separate several with commas, such as "web, javascript"
    LANGUAGES          optional comma-separated primary languages, such as "Python, Go"
    CLOSE_PREVIOUS     "false" to keep older reports open (default: close them)
    WEBHOOK_URL        optional Slack or Discord webhook; sent a one-line summary
                       when a report opens (only with --notify)
"""
import argparse
import difflib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).parent
API = 'https://api.github.com/graphql'
REST = 'https://api.github.com'
LABEL = 'radar-report'

CLAIM = re.compile(
    r"(\bi(?:'?d| would)(?: \w+)? like to (?:work|take|pick|(?:open|submit|send) (?:a |the )?(?:\w+ )?(?:pr|pull request|fix|patch)\b)|can i (work|take|pick)|"
    r"i('ll| will) (work|take|pick|submit|open)|assign (it |this )?(to )?me|i'?m working on|"
    r"i am working on|working on (a|this|it) |opened a pr|submitted a (fix|pr)|"
    r"i have (a fix|submitted|opened)|\b(?<!do )i(?: \w+)? have (?:a |the )?(?:fix|pr|patch) in mind\b|have this working locally|happy to (send|open|submit) a pr|"
    r"#?self-assign|/assign\b|(^|\s)/(take|claim)\b|take (this|it) on|"
    r"\b(fix|pr|patch)\b.{0,60}\b(ready|prepared)\b)",
    re.I)
# Tracking and design issues are coordinated by maintainers, not open for a single fix.
TRACKER = re.compile(r'^\s*(\[?(tracker|rfc|meta[- ]issue)\]?\s*:?)', re.I)
REPORTER_WILL_FIX = re.compile(
    r"\[x\]\s*i'?d be interested in making a pr|"
    r"(happy|willing|glad) to (send|open|submit|make|prepare) (a |the )?(\w+ )?(pr|pull request|fix)|(happy|willing|glad) to contribute (a |the )?(\w+ )?(pr|fix|implementation|patch)|"
    r"i('ll| will| can) (send|open|submit|make) (a |the )?(\w+ )?(pr|pull request)|"
    r"\b(fix|pr)\b.{0,40}\b(is|are) (prepared|ready)|\b(pr|fix) (incoming|coming soon)|"
    r"\b(?<!do )i have (?:a |the )?(?:(?:small|quick|simple) )?(?:fix|patch|pr)\b|"
    r"i(?: have|'ve got|'ve) (a |the )?([\w-]+ ){0,2}(patch|fix|pr|branch|change|changes)\b.{0,40}\bready|"
    r"would (a|my) (pr|pull request|patch|fix) be welcome|would you (accept|welcome|be open to) (a |my )?(pr|pull request|patch|fix)|"
    r"\bi (plan|intend) to (submit|open|send) (a |the )?(\w+ )?(fix|pr|pull request|patch)|"
    r"\bi(?:\'d| would) like to (submit|open|send|contribute) (a |the )?(\w+ )?(fix|pr|pull request|patch)|(i am|i\'m) willing to (implement|fix|work on|contribute)|"
    r"i(?: can|'d be happy to|'m happy to| would be happy to) (implement|fix|work on) (it|this|that|the fix)|\bi (?:can|could) work on (?:normaliz|implement|fix|adding|a fix|a pr|the fix)", re.I)


def normalize(text):
    """Map typographic apostrophes to ASCII so "I’d like to take this" matches like "I'd ..."."""
    return (text or '').replace('’', "'").replace('‘', "'")

RULES_QUERY = """
query($owner: String!, $name: String!) {
  repository(owner: $owner, name: $name) {
    url
    agents: object(expression: "HEAD:AGENTS.md") { ... on Blob { text } }
    c1: object(expression: "HEAD:CONTRIBUTING.md") { ... on Blob { text } }
    c2: object(expression: "HEAD:.github/CONTRIBUTING.md") { ... on Blob { text } }
    c3: object(expression: "HEAD:docs/CONTRIBUTING.md") { ... on Blob { text } }
    c4: object(expression: "HEAD:CONTRIBUTING.rst") { ... on Blob { text } }
    c5: object(expression: "HEAD:docs/contributing.md") { ... on Blob { text } }
    prt: object(expression: "HEAD:.github/PULL_REQUEST_TEMPLATE.md") { ... on Blob { text } }
    workflows: object(expression: "HEAD:.github/workflows") {
      ... on Tree { entries { object { ... on Blob { text } } } }
    }
  }
}
"""
AI_WORD = r"(?:\bai\b|\bllms?\b|large language model|chatgpt|copilot|generative|agentic|\bagents?\b)"
AI_BAN = re.compile(
    r"(?:do not|don't|will not|won't|cannot|can't|not)\s+(?:be\s+)?(?:accept|allow|welcome|permit)\w*[^.\n]{0,80}" + AI_WORD + r"|"
    + AI_WORD + r"[- ]?(?:generated|written|authored)[^.\n]{0,80}(?:not (?:be )?accepted|prohibited|banned|forbidden|will be closed|rejected|not allowed)|"
    r"\bno (?:ai|llm)[- ](?:generated )?(?:contributions|code|prs|pull requests)", re.I)
AI_DISCLOSE = re.compile(r"disclos\w*[^.\n]{0,120}" + AI_WORD + r"|" + AI_WORD + r"[^.\n]{0,120}disclos", re.I)
AI_MENTION = re.compile(AI_WORD + r"[^.\n]{0,60}(?:policy|assist|generated|tool|contribution)", re.I)
CLOSED_TO_OUTSIDE = re.compile(
    r"(?:do(?:es)? not|don't|doesn't|will not|won't|not(?:\s+currently)?)\s+"
    r"(?:accept|accepting|welcome|welcoming|take|taking)\s+"
    r"(?:(?:external|outside|community|unsolicited)\s+)?"
    r"(?:contributions?|pull requests?|prs?)\b"
    # Not a conditional rule ("... without tests", "... that break X").
    r"(?!\s+(?:without|unless|that|if|which|containing)\b)"
    # "... from <someone>" only counts for external or outside people, so
    # "contributions from fully autonomous agents" (an AI rule) is not a match.
    r"(?!\s+from\s+(?!(?:external|outside)\b))",
    re.I,
)
# Markdown emphasis such as "does *not* accept" would hide the words above.
EMPHASIS = re.compile(r"\*+|(?<!\w)_+|_+(?!\w)")


def contribution_rules(token, full):
    """Return {'claim', 'rules'} describing how to contribute to a repository."""
    owner, name = full.split('/')
    try:
        repo = graphql(token, RULES_QUERY, {'owner': owner, 'name': name})['repository']
    except Exception as e:  # rules are a bonus; never fail the run over them
        print(f'warning: rules for {full}: {e}', file=sys.stderr)
        return {'claim': 'comment first', 'rules': '-'}
    text = lambda key: ((repo.get(key) or {}).get('text') or '')
    guide = '\n'.join(text(k) for k in ('agents', 'c1', 'c2', 'c3', 'c4', 'c5', 'prt'))
    bots = '\n'.join(((e.get('object') or {}).get('text') or '')
                     for e in ((repo.get('workflows') or {}).get('entries') or []))

    everything = guide + '\n' + bots
    if re.search(r"(?:^|[\s`'\"(])/take\b", everything):
        claim = 'comment `/take`'
    elif re.search(r"(?:^|[\s`'\"(])/assign\b", everything):
        claim = 'comment `/assign`'
    else:
        claim = 'comment first'

    notes = []
    if CLOSED_TO_OUTSIDE.search(EMPHASIS.sub('', normalize(guide))):
        notes.append('closed to outside contributors')
    if AI_BAN.search(guide):
        notes.append('**restricts AI-generated work, read first**')
    elif AI_DISCLOSE.search(guide):
        notes.append('AI use must be disclosed')
    elif AI_MENTION.search(guide):
        notes.append('has AI guidance')
    if text('agents'):
        notes.append(f"[AGENTS.md]({repo['url']}/blob/HEAD/AGENTS.md)")
    return {'claim': claim, 'rules': ', '.join(notes) or '-'}


QUERY = """
query($owner: String!, $name: String!, $since: DateTime!, $labels: [String!]) {
  repository(owner: $owner, name: $name) {
    primaryLanguage { name }
    issues(states: OPEN, first: 50, orderBy: {field: CREATED_AT, direction: DESC},
           filterBy: {since: $since, labels: $labels}) {
      nodes {
        number title url createdAt body
        author { login }
        assignees(first: 1) { totalCount }
        labels(first: 10) { nodes { name } }
        comments(first: 20) { totalCount nodes { body author { login } } }
        timelineItems(itemTypes: [CROSS_REFERENCED_EVENT, CONNECTED_EVENT], first: 20) {
          nodes { ... on CrossReferencedEvent {
            source { __typename ... on PullRequest { state } }
            willCloseTarget
          } }
        }
      }
    }
  }
}
"""


def open_with_retry(req):
    try:
        return urllib.request.urlopen(req, timeout=30)
    except urllib.error.HTTPError as e:
        if e.code in (502, 503, 504):
            delay = 1
        elif e.code in (403, 429):
            retry_after = e.headers.get('Retry-After')
            if not retry_after or not retry_after.isdecimal():
                raise
            delay = int(retry_after)
        else:
            raise

        e.close()
        time.sleep(delay)

    return urllib.request.urlopen(req, timeout=30)


def graphql(token, query, variables):
    req = urllib.request.Request(
        API, data=json.dumps({'query': query, 'variables': variables}).encode(),
        headers={'Authorization': f'bearer {token}', 'Content-Type': 'application/json'})
    with open_with_retry(req) as resp:
        data = json.load(resp)
    if data.get('errors'):
        raise RuntimeError(data['errors'])
    return data['data']


def rest(token, method, path, body=None):
    req = urllib.request.Request(
        REST + path, method=method, data=json.dumps(body).encode() if body is not None else None,
        headers={'Authorization': f'bearer {token}', 'Accept': 'application/vnd.github+json',
                 'Content-Type': 'application/json'})
    with open_with_retry(req) as resp:
        return json.load(resp)


CHECK_QUERY = """
query($owner: String!, $name: String!, $after: String) {
  repository(owner: $owner, name: $name) {
    nameWithOwner
    isArchived
    hasIssuesEnabled
    labels(first: 100, after: $after) {
      nodes { name }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""

WATCHLISTS_DIR = HERE / 'watchlists'


def check_graphql(token, query, variables):
    """Like graphql(), but returns the payload as-is so NOT_FOUND can be reported."""
    req = urllib.request.Request(
        API, data=json.dumps({'query': query, 'variables': variables}).encode(),
        headers={'Authorization': f'bearer {token}', 'Content-Type': 'application/json'})
    with open_with_retry(req) as resp:
        return json.load(resp)


def fetch_repo(token, full):
    """Return (repository, label names) for a watchlist project, or None if it is missing."""
    owner, name = full.split('/')
    after = None
    labels = []
    while True:
        payload = check_graphql(token, CHECK_QUERY, {'owner': owner, 'name': name, 'after': after})
        repo = (payload.get('data') or {}).get('repository')
        errors = payload.get('errors') or []
        if repo is None:
            if errors and not all(e.get('type') == 'NOT_FOUND' for e in errors):
                raise RuntimeError(errors)
            return None
        block = repo.get('labels') or {}
        labels.extend(node['name'] for node in (block.get('nodes') or []) if node and node.get('name'))
        page = block.get('pageInfo') or {}
        if not page.get('hasNextPage') or not page.get('endCursor'):
            break
        after = page['endCursor']
    return repo, labels


def check_watchlist(token, cfg, cache=None):
    """Check one watchlist against GitHub; return (problems, suggestions, project count)."""
    cache = {} if cache is None else cache
    problems = []
    suggestions = []
    count = 0
    for full, labels, _, _ in watch_entries(cfg):
        count += 1
        if full not in cache:
            cache[full] = fetch_repo(token, full)
        state = cache[full]
        if state is None:
            problems.append(f'{full}: repository not found (renamed, deleted, or private)')
            continue
        repo, repo_labels = state
        actual = repo.get('nameWithOwner') or full
        if actual.casefold() != full.casefold():
            problems.append(f'{full}: moved to {actual}')
        if repo.get('isArchived'):
            problems.append(f'{full}: archived')
        if repo.get('hasIssuesEnabled') is False:
            problems.append(f'{full}: GitHub Issues are turned off')
        if not labels:
            continue
        exact = {label.casefold(): label for label in repo_labels}
        for label in labels:
            found = exact.get(label.casefold())
            if found is None:
                guess = difflib.get_close_matches(label.casefold(), list(exact), n=1, cutoff=0.7)
                hint = f' (did you mean "{exact[guess[0]]}"?)' if guess else ''
                problems.append(f'{full}: missing label "{label}"{hint}')
            elif found != label:
                suggestions.append(f'{full}: label "{label}" is spelled "{found}" in the project')
    return problems, suggestions, count


def resolve_check_paths(values):
    """Return the watchlist files named by --check, or every file in watchlists/."""
    if not values:
        return sorted(WATCHLISTS_DIR.glob('*.json'))
    paths = []
    for value in values:
        for candidate in (Path(value), HERE / value, WATCHLISTS_DIR / f'{value}.json'):
            if candidate.is_file():
                paths.append(candidate)
                break
        else:
            starters = ', '.join(sorted(p.stem for p in WATCHLISTS_DIR.glob('*.json')))
            sys.exit(f'Watchlist "{value}" not found. Use a JSON file or one of: {starters}')
    return paths


def check_watchlists(token, paths):
    """Run check_watchlist over files; return (report rows, total project count)."""
    cache = {}
    report = []
    total = 0
    for path in paths:
        cfg = json.loads(path.read_text(encoding='utf-8'))
        try:
            label = path.resolve().relative_to(HERE.resolve()).as_posix()
        except ValueError:
            label = str(path)
        problems, suggestions, count = check_watchlist(token, cfg, cache)
        total += count
        report.append((label, problems, suggestions))
    return report, total


def print_check_report(report, total):
    """Print check results and return how many problems were found."""
    problems = 0
    for label, items, suggestions in report:
        for item in items:
            problems += 1
            print(f'{label}: {item}')
        for suggestion in suggestions:
            print(f'{label}: {suggestion}')
    print(f'Checked {total} project(s) in {len(report)} watchlist file(s): {problems} problem(s).')
    return problems


def skip_reason(issue, cfg, exclude_labels=()):
    """Return why an issue is not a candidate, or None if it is one."""
    if (issue['author'] or {}).get('login', '').endswith('[bot]'):
        return 'bot'
    if issue['assignees']['totalCount']:
        return 'assigned'
    if issue['comments']['totalCount'] > cfg['max_comments']:
        return 'busy'
    for event in issue['timelineItems']['nodes']:
        source = event.get('source') or {}
        if (source.get('__typename') == 'PullRequest'
                and (source.get('state') == 'OPEN'
                     or event.get('willCloseTarget') is True)):
            return 'has PR'
    if REPORTER_WILL_FIX.search(normalize(issue['body'])):
        return 'reporter will fix'
    if TRACKER.match(issue['title']):
        return 'tracking issue'
    if any(CLAIM.search(normalize(c['body'])) for c in issue['comments']['nodes']):
        return 'claimed'
    labels = {l['name'].lower() for l in issue['labels']['nodes']}
    excluded = {l.lower() for l in cfg.get('exclude_labels', [])}
    excluded.update(l.lower() for l in (exclude_labels or ()))
    if labels & excluded:
        return 'excluded label'
    return None


def watch_entries(cfg):
    """Yield (repo, labels, lookback_days, exclude_labels) for each watchlist entry.

    An entry is either "owner/name" (every new issue) or an object with
    "repo" and optional "labels", "lookback_days", and "exclude_labels".
    Large projects use labels so only issues meant for outside contributors
    appear, and entry-level exclude_labels are added to the global list.
    """
    for entry in cfg['repos']:
        if isinstance(entry, str):
            yield entry, None, cfg['lookback_days'], ()
        else:
            yield (entry['repo'], entry.get('labels') or None,
                   entry.get('lookback_days', cfg.get('labelled_lookback_days', cfg['lookback_days'])),
                   entry.get('exclude_labels') or ())


def find_candidates(token, cfg, seen, languages=(), skipped_repos=None):
    now = datetime.now(timezone.utc)
    found = []
    if skipped_repos is None:
        skipped_repos = set()
    for full, labels, days, exclude_labels in watch_entries(cfg):
        if full in skipped_repos:
            continue
        since = (now - timedelta(days=days)).isoformat()
        owner, name = full.split('/')
        try:
            data = graphql(token, QUERY, {'owner': owner, 'name': name, 'since': since, 'labels': labels})
        except Exception as e:  # one bad repo should not stop the run
            print(f'warning: {full}: {e}', file=sys.stderr)
            continue
        repo = data['repository']
        if languages:
            language = (repo.get('primaryLanguage') or {}).get('name')
            if not language or language.casefold() not in languages:
                print(f'  skip {full} ({language or "no primary language"})', file=sys.stderr)
                skipped_repos.add(full)
                continue
        for issue in repo['issues']['nodes']:
            # filterBy.since matches updates too; keep only recently created issues.
            if issue['createdAt'] < since or issue['url'] in seen:
                continue
            reason = skip_reason(issue, cfg, exclude_labels)
            if reason:
                print(f'  skip {full}#{issue["number"]} ({reason})', file=sys.stderr)
                continue
            found.append({'repo': full, **{k: issue[k] for k in ('number', 'title', 'url', 'createdAt')},
                          'comments': issue['comments']['totalCount'],
                          'labels': [l['name'] for l in issue['labels']['nodes']]})
    rules = {}
    for c in found:  # one rules lookup per project, only for projects with candidates
        if c['repo'] not in rules:
            rules[c['repo']] = contribution_rules(token, c['repo'])
        c.update(rules[c['repo']])
    return found


def find_across_watchlists(token, cfgs, seen, languages=()):
    """Search each watchlist with its own settings; an issue on two lists is listed once."""
    seen = set(seen)
    found = []
    skipped_repos = set()  # the same language filter applies to every list
    for cfg in cfgs:
        candidates = find_candidates(token, cfg, seen, languages, skipped_repos)
        seen.update(c['url'] for c in candidates)
        found += candidates
    return found


REPORTS_QUERY = """
query($owner: String!, $name: String!, $since: DateTime!, $after: String) {
  repository(owner: $owner, name: $name) {
    issues(labels: ["radar-report"], first: 100, after: $after, filterBy: {since: $since},
           orderBy: {field: CREATED_AT, direction: DESC}) {
      pageInfo { hasNextPage endCursor }
      nodes { number state body }
    }
  }
}
"""
REPORTED_URL = re.compile(r'\]\((https://github\.com/[^/\s)]+/[^/\s)]+/issues/\d+)\)')


def past_reports(token, repo, days):
    """Return (issue URLs listed in recent reports, numbers of reports still open)."""
    owner, name = repo.split('/')
    since = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
    seen, still_open, after = set(), [], None
    while True:
        page = graphql(token, REPORTS_QUERY, {'owner': owner, 'name': name, 'since': since,
                                              'after': after})['repository']['issues']
        for report in page['nodes']:
            seen.update(REPORTED_URL.findall(report['body'] or ''))
            if report['state'] == 'OPEN':
                still_open.append(report['number'])
        if not page['pageInfo']['hasNextPage']:
            return seen, still_open
        after = page['pageInfo']['endCursor']


def candidate_table(candidates):
    """Return the Markdown table of candidates used by the report issue and step summary."""
    lines = ['| Project | Issue | Opened | Comments | Labels | Claim | Rules |',
             '| --- | --- | --- | ---: | --- | --- | --- |']
    for c in candidates:
        lines.append(f"| {c['repo']} | [#{c['number']} {c['title'].replace('|', '/')}]({c['url']}) "
                     f"| {c['createdAt'][:10]} | {c['comments']} | {', '.join(c['labels']) or '-'} "
                     f"| {c.get('claim', 'comment first')} | {c.get('rules', '-')} |")
    return lines


def write_step_summary(candidates):
    """Append the results to the Actions job summary when GitHub asks for one."""
    path = os.environ.get('GITHUB_STEP_SUMMARY')
    if not path:
        return
    lines = candidate_table(candidates) if candidates else ['No new candidates.']
    with open(path, 'a', encoding='utf-8') as summary:
        summary.write('\n'.join(lines) + '\n')


def notify(token, repo, candidates, previous):
    """Open one report issue listing the candidates; return its number."""
    lines = ['New unclaimed issues in watched projects.', '',
             '> Before you start: claim the issue the way the **Claim** column says, read the project\'s '
             'rules (especially its AI policy), and open your pull request within a day or two of claiming.', '',
             *candidate_table(candidates)]
    if previous:
        lines += ['', 'Earlier reports: ' + ', '.join(f'#{n}' for n in previous[:10])]
    lines += ['', '<sub>Sent by [OSS Issue Radar](https://github.com/BakaryGibba/oss-issue-radar).</sub>']
    title = f"Issue radar: {len(candidates)} new issue{'s' if len(candidates) != 1 else ''} ({datetime.now(timezone.utc):%Y-%m-%d})"
    try:
        rest(token, 'POST', f'/repos/{repo}/labels',
             {'name': LABEL, 'color': '0e8a16', 'description': 'Opened by OSS Issue Radar'})
    except urllib.error.HTTPError as e:
        if e.code != 422:  # 422: the label already exists
            raise
    return rest(token, 'POST', f'/repos/{repo}/issues',
                {'title': title, 'body': '\n'.join(lines), 'labels': [LABEL]})['number']


def webhook_payload(url, message):
    """Return the JSON body for a Slack or Discord webhook, told apart by URL."""
    if 'discord.com/api/webhooks' in url or 'discordapp.com/api/webhooks' in url:
        return {'content': message}
    if 'hooks.slack.com' in url:
        return {'text': message}
    # Unknown host: send both keys; each service ignores the one it does not use.
    return {'content': message, 'text': message}


def send_webhook(url, message):
    """POST a one-line summary to a Slack or Discord webhook. Never fail the run."""
    req = urllib.request.Request(
        url, data=json.dumps(webhook_payload(url, message)).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30):
            pass
    except Exception as e:  # the report issue is already open; a webhook is a bonus
        print(f'warning: webhook: {e}', file=sys.stderr)


def resolve_watchlist(value):
    """Find a watchlist: a file in the current repository, a file shipped with the
    radar, or a starter list name such as "data-science"."""
    for path in (Path(value), HERE / value, HERE / 'watchlists' / f'{value}.json'):
        if path.is_file():
            return json.loads(path.read_text(encoding='utf-8'))
    starters = ', '.join(sorted(p.stem for p in (HERE / 'watchlists').glob('*.json')))
    sys.exit(f'Watchlist "{value}" not found. Use a JSON file in your repository or one of: {starters}')


def resolve_watchlists(value):
    """Load every watchlist in a comma-separated value such as "web, javascript"."""
    names = [name.strip() for name in value.split(',') if name.strip()]
    return [resolve_watchlist(name) for name in names or [value]]


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--notify', action='store_true', help='open a GitHub issue with the results')
    parser.add_argument('--check', nargs='*', metavar='WATCHLIST', help='check watchlist projects and labels on GitHub (default: every file in watchlists/)')
    args = parser.parse_args()

    token = os.environ.get('GITHUB_TOKEN')
    if not token:
        sys.exit('GITHUB_TOKEN is not set')
    if args.check is not None:
        report, total = check_watchlists(token, resolve_check_paths(args.check))
        if print_check_report(report, total):
            sys.exit(1)
        return
    repo = os.environ.get('GITHUB_REPOSITORY')
    if args.notify and not repo:
        sys.exit('GITHUB_REPOSITORY is not set')
    cfgs = resolve_watchlists(os.environ.get('WATCHLIST') or 'watchlist.json')
    languages = {name.strip().casefold() for name in os.environ.get('LANGUAGES', '').split(',')
                 if name.strip()}

    # Remember a little longer than the longest lookback, so nothing is reported twice.
    days = max(d for cfg in cfgs for _, _, d, _ in watch_entries(cfg)) + 2
    seen, still_open = past_reports(token, repo, days) if repo else (set(), [])

    candidates = find_across_watchlists(token, cfgs, seen, languages)
    for c in candidates:
        print(f"{c['repo']}#{c['number']}  {c['createdAt'][:10]}  {c['title']}\n    {c['url']}")
    write_step_summary(candidates)
    if not candidates:
        print('No new candidates.')
        return
    if args.notify:
        number = notify(token, repo, candidates, still_open)
        print(f'Opened report #{number}')
        webhook = os.environ.get('WEBHOOK_URL')
        if webhook:
            send_webhook(webhook, f"Issue radar: {len(candidates)} new unclaimed "
                                  f"issue{'s' if len(candidates) != 1 else ''} "
                                  f"https://github.com/{repo}/issues/{number}")
        if os.environ.get('CLOSE_PREVIOUS', 'true').lower() != 'false':
            for n in still_open:
                rest(token, 'PATCH', f'/repos/{repo}/issues/{n}', {'state': 'closed', 'state_reason': 'completed'})


if __name__ == '__main__':
    main()
