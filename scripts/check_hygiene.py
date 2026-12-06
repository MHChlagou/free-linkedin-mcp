import argparse
from pathlib import Path
import subprocess
import sys


EM_DASH = "\u2014"
COAUTHOR_MARKER = "co-authored-by:"


def git_output(*arguments: str) -> list[str]:
    result = subprocess.run(
        ["git", *arguments],
        check=True,
        capture_output=True,
        text=True,
    )
    return [item for item in result.stdout.splitlines() if item]


def check_paths(paths: list[str]) -> list[str]:
    errors: list[str] = []
    for name in paths:
        path = Path(name)
        if not path.is_file():
            continue
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        if EM_DASH in content:
            errors.append(f"{name}: contains an em dash")
    return errors


def check_messages(messages: str) -> list[str]:
    errors: list[str] = []
    for number, message in enumerate(messages.split("\x00"), start=1):
        if COAUTHOR_MARKER in message.lower():
            errors.append(f"commit message {number}: contains a Co-authored-by trailer")
        if EM_DASH in message:
            errors.append(f"commit message {number}: contains an em dash")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--staged", action="store_true")
    parser.add_argument("--messages", action="store_true")
    parser.add_argument("--commit-message")
    args = parser.parse_args()

    errors: list[str] = []
    if args.all:
        errors.extend(check_paths(git_output("ls-files")))
    if args.staged:
        staged = git_output("diff", "--cached", "--name-only", "--diff-filter=ACMR")
        errors.extend(check_paths(staged))
    if args.messages:
        result = subprocess.run(
            ["git", "log", "--format=%B%x00"],
            check=True,
            capture_output=True,
            text=True,
        )
        errors.extend(check_messages(result.stdout))
    if args.commit_message:
        message = Path(args.commit_message).read_text(encoding="utf-8")
        errors.extend(check_messages(message))

    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print("Repository hygiene checks passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
