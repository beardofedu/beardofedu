"""Mark README projects that have open pull requests.

Each project in README.md carries a marker pair:
  <!-- open-prs:OWNER/REPO --><!-- /open-prs -->
The content between the markers is replaced with a linked PR icon when the
repository has at least one open pull request, and cleared otherwise.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request

README = "README.md"
MARKER = re.compile(r"(<!-- open-prs:([\w.-]+/[\w.-]+) -->)(.*?)(<!-- /open-prs -->)")


def has_open_prs(repo: str, token: str | None) -> bool:
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/pulls?state=open&per_page=1",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-readme"},
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return len(json.load(resp)) > 0


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN")
    with open(README, encoding="utf-8") as f:
        text = f.read()

    cache: dict[str, bool] = {}

    def render(match: re.Match) -> str:
        start, repo, _, end = match.groups()
        if repo not in cache:
            cache[repo] = has_open_prs(repo, token)
        badge = (
            f' <a href="https://github.com/{repo}/pulls" title="Open pull requests">'
            f'<img src="images/open-pr.svg" alt="Has open pull requests" width="16"></a>'
            if cache[repo]
            else ""
        )
        return f"{start}{badge}{end}"

    updated = MARKER.sub(render, text)
    for repo, open_prs in sorted(cache.items()):
        print(f"{repo}: {'open PRs' if open_prs else 'none'}")
    if updated != text:
        with open(README, "w", encoding="utf-8") as f:
            f.write(updated)
        print("README updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
