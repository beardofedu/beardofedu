"""Keep README project rows up to date.

Each project row in README.md carries a marker pair:
  <!-- open-prs:OWNER/REPO --><!-- /open-prs -->

For each marked row the script:
- replaces the content between the markers with a linked PR icon when the
  repository has open pull requests, and clears it otherwise;
- adds a [Play](...) link before the [Code](...) link when the row has no Play
  link yet and the repository has a live GitHub Pages site.
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.request

README = "README.md"
MARKER = re.compile(r"(<!-- open-prs:([\w.-]+/[\w.-]+) -->)(.*?)(<!-- /open-prs -->)")
CODE_LINK = re.compile(r"\[Code\]\(https://github\.com/[\w.-]+/[\w.-]+\)")


def api_get(path: str, token: str | None):
    req = urllib.request.Request(
        f"https://api.github.com/{path}",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "profile-readme"},
    )
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def has_open_prs(repo: str, token: str | None) -> bool:
    return len(api_get(f"repos/{repo}/pulls?state=open&per_page=1", token)) > 0


def site_is_live(url: str) -> bool:
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "profile-readme"})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.status < 400
    except (urllib.error.URLError, TimeoutError):
        return False


def pages_url(repo: str, token: str | None) -> str | None:
    info = api_get(f"repos/{repo}", token)
    if not info.get("has_pages"):
        return None
    try:
        url = api_get(f"repos/{repo}/pages", token).get("html_url")
    except urllib.error.HTTPError:
        url = None
    if not url:
        homepage = info.get("homepage") or ""
        owner, name = repo.split("/")
        url = homepage if ".github.io" in homepage else f"https://{owner.lower()}.github.io/{name}/"
    return url if site_is_live(url) else None


def main() -> int:
    token = os.environ.get("GITHUB_TOKEN")
    with open(README, encoding="utf-8") as f:
        lines = f.read().split("\n")

    prs: dict[str, bool] = {}
    added_play: list[str] = []

    def render(match: re.Match) -> str:
        start, repo, _, end = match.groups()
        if repo not in prs:
            prs[repo] = has_open_prs(repo, token)
        badge = (
            f' <a href="https://github.com/{repo}/pulls" title="Open pull requests">'
            f'<img src="images/open-pr.svg" alt="Has open pull requests" width="16"></a>'
            if prs[repo]
            else ""
        )
        return f"{start}{badge}{end}"

    updated_lines = []
    for line in lines:
        marker = MARKER.search(line)
        if marker:
            line = MARKER.sub(render, line)
            repo = marker.group(2)
            if "[Play](" not in line and CODE_LINK.search(line):
                url = pages_url(repo, token)
                if url:
                    line = CODE_LINK.sub(lambda m: f"[Play]({url}) · {m.group(0)}", line, count=1)
                    added_play.append(f"{repo} -> {url}")
        updated_lines.append(line)

    for repo, open_prs in sorted(prs.items()):
        print(f"{repo}: {'open PRs' if open_prs else 'none'}")
    for entry in added_play:
        print(f"Added Play link: {entry}")

    updated = "\n".join(updated_lines)
    if updated != "\n".join(lines):
        with open(README, "w", encoding="utf-8") as f:
            f.write(updated)
        print("README updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
