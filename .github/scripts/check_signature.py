"""Check a pull request that adds or edits one signature.

This file always runs from main. The pull request is read through GitHub's API as data: nothing
in it is checked out, imported or executed. Text that comes from the pull request is only ever
printed through quote(), so it cannot forge GitHub Actions log commands.
"""
import base64
import datetime
import json
import os
import sys
import unicodedata
import urllib.request
from urllib.parse import urlsplit

# Released versions and their dates. Add a line here when a new version is published.
VERSIONS = {"1.0": datetime.date(2026, 12, 23), "1.1": datetime.date(2026, 12, 24)}
CURRENT = "1.1"

REQUIRED = {"name", "github", "oath_version", "date"}
OPTIONAL = {"website"}
MAX_BYTES = 2048
MAX_COMMITS = 10
WEB_FLOW_ID = 19864447  # GitHub itself, the committer of commits made on github.com


def quote(value):
    text = json.dumps(value)
    return text if len(text) <= 120 else text[:117] + "..."


def no_duplicates(pairs):
    keys = [k for k, _ in pairs]
    if len(keys) != len(set(keys)):
        raise ValueError("a field appears twice")
    return dict(pairs)


def check_name(name):
    if not isinstance(name, str) or not 1 <= len(name) <= 80 or name != name.strip():
        return ['"name" must be 1 to 80 characters, with no spaces at the start or end.']
    # Zero-width joiners are part of how some languages write names; other invisible
    # characters are not.
    visible = name.replace("\u200c", "").replace("\u200d", "")
    if not visible.isprintable() or not any(unicodedata.category(c)[0] == "L" for c in visible):
        return ['"name" must contain letters and no invisible or control characters.']
    if any(c in name for c in "<>@") or "://" in name:
        return ['"name" must be a name only: no links, email addresses or markup.']
    return []


def check_website(url):
    message = '"website" must be a plain https:// address, such as https://example.com.'
    if not isinstance(url, str) or len(url) > 200 or not url.startswith("https://"):
        return [message]
    if not url.isascii() or not url.isprintable() or any(c in url for c in " \"'<>\\`"):
        return [message]
    try:
        parts = urlsplit(url)
        parts.port
    except ValueError:
        return [message]
    host = parts.hostname or ""
    if "@" in parts.netloc or "." not in host.strip("."):
        return [message]
    return []


def check_date(value, version, today):
    message = '"date" must be the day you sign, written like 2026-12-31.'
    try:
        date = datetime.date.fromisoformat(value)
    except (TypeError, ValueError):
        return [message]
    if date.isoformat() != value:
        return [message]
    # One day of slack: it may already be tomorrow where the signer lives.
    if date > today + datetime.timedelta(days=1):
        return ['"date" is in the future.']
    if version in VERSIONS and date < VERSIONS[version]:
        return [f'"date" is before version {version} was published ({VERSIONS[version]}).']
    return []


def check_signature(raw, author, is_new, today):
    if len(raw) > MAX_BYTES:
        return ["The file is too large to be a signature."]
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=no_duplicates)
    except (ValueError, RecursionError):
        return ["The file is not valid JSON. Compare it with the example in CONTRIBUTING.md: "
                "a missing or extra comma is the usual cause."]
    if not isinstance(data, dict):
        return ["The file must hold one JSON object, like the example in CONTRIBUTING.md."]

    errors = []
    for key in sorted(REQUIRED - data.keys()):
        errors.append(f'The "{key}" field is missing.')
    for key in sorted(data.keys() - REQUIRED - OPTIONAL):
        errors.append(f"The field {quote(key)} is not allowed. Please remove it.")
    if "name" in data:
        errors += check_name(data["name"])
    if "github" in data and data["github"] != author:
        errors.append(f'"github" must be exactly {quote(author)}, the account that opened this pull request.')
    version = data.get("oath_version")
    if "oath_version" in data:
        if not isinstance(version, str) or version not in VERSIONS:
            errors.append(f'"oath_version" must be a published version, such as "{CURRENT}".')
        elif is_new and version != CURRENT:
            errors.append(f'New signatures go on the current version, "{CURRENT}".')
    if "date" in data:
        errors += check_date(data["date"], version if isinstance(version, str) else None, today)
    if "website" in data:
        errors += check_website(data["website"])
    return errors


def check_commit(commit, author, author_id, path):
    sha = commit["sha"][:7]
    if len(commit["parents"]) != 1:
        return [f"Commit {sha} is a merge commit. Please start again from a new branch."]
    errors = []
    if commit["commit"]["verification"]["verified"] is not True:
        errors.append(f"Commit {sha} is not verified by GitHub. See CONTRIBUTING.md for how to sign a commit.")
    if (commit.get("author") or {}).get("id") != author_id:
        errors.append(f"Commit {sha} was not made by {author}, who opened this pull request.")
    if (commit.get("committer") or {}).get("id") not in (author_id, WEB_FLOW_ID):
        errors.append(f"Commit {sha} was committed by a different account than {author}.")
    # Each commit is checked, not only the end result: anything added and then removed
    # would still be merged into the history.
    if any(f["filename"] != path or f["status"] == "renamed" for f in commit["files"]):
        errors.append(f"Commit {sha} changes something other than {path}.")
    return errors


def review(event, api, today):
    """Return (errors, warnings) for the pull request in this event."""
    pr = event["pull_request"]
    repo = event["repository"]["full_name"]
    author, author_id = pr["user"]["login"], pr["user"]["id"]
    head = pr["head"]["sha"]
    path = f"signatures/{author}.json"

    if pr["user"]["type"] != "User":
        return ["Signatures come from people. This pull request was opened by a bot."], []

    # Everything is looked up by the exact commit this run is for, so a later push cannot
    # change what this run sees.
    diff = api(f"repos/{repo}/compare/main...{head}")
    if diff["total_commits"] > MAX_COMMITS:
        return [f"There are more than {MAX_COMMITS} commits here. Please start again from a new branch."], []

    errors, warnings = [], []
    for listed in diff["commits"]:
        commit = api(f"repos/{repo}/commits/{listed['sha']}")
        errors += check_commit(commit, author, author_id, path)
        if not commit["commit"]["author"]["email"].endswith("@users.noreply.github.com"):
            warnings.append(f"Commit {commit['sha'][:7]} shows an email address that anyone will be able to read. If you "
                            "don't want that, see \"keep your email private\" in CONTRIBUTING.md before this is merged.")

    files = diff["files"]
    own = [f for f in files if f["filename"] == path]
    others = [f for f in files if f["filename"] != path]
    if others:
        errors.append(f"This pull request may only change {path}. It also changes: "
                      + ", ".join(quote(f["filename"]) for f in others[:5]))
    if not own:
        errors.append(f"Your signature must be in a file named exactly {path}.")
        return errors, warnings
    if own[0]["status"] == "removed":
        errors.append("The owner handles withdrawals. Please open an issue titled \"Withdraw my signature\".")
        return errors, warnings
    if own[0]["status"] not in ("added", "modified"):
        errors.append(f"Please add or edit {path} directly instead of renaming or copying another file.")
        return errors, warnings

    tree = api(f"repos/{repo}/git/trees/{head}?recursive=1")
    entry = next((e for e in tree["tree"] if e["path"] == path), None)
    if entry is None or entry["type"] != "blob" or entry["mode"] != "100644":
        errors.append(f"{path} must be an ordinary file.")
        return errors, warnings
    if entry["size"] > MAX_BYTES:
        errors.append("The file is too large to be a signature.")
        return errors, warnings
    blob = api(f"repos/{repo}/git/blobs/{entry['sha']}")
    errors += check_signature(base64.b64decode(blob["content"]), author, own[0]["status"] == "added", today)
    return errors, warnings


def github_api(path):
    request = urllib.request.Request(
        "https://api.github.com/" + path,
        headers={
            "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def main():
    with open(os.environ["GITHUB_EVENT_PATH"], encoding="utf-8") as f:
        event = json.load(f)
    errors, warnings = review(event, github_api, datetime.datetime.now(datetime.timezone.utc).date())

    # The owner's own pull requests are maintenance and withdrawals: report, don't block.
    if event["pull_request"]["user"]["id"] == event["repository"]["owner"]["id"]:
        for line in errors + warnings:
            print("Note: " + line)
        print("Opened by the repository owner, so nothing is blocked.")
        return 0
    for line in warnings:
        print("::warning::" + line)
    for line in errors:
        print("::error::" + line)
    if errors:
        print("What to do next: CONTRIBUTING.md, \"If the check fails\".")
        return 1
    print("This signature is ready for review. Thank you for signing.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
