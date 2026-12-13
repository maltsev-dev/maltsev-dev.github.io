#!/usr/bin/env python3
"""Runs every check of the QA plan and writes one report per scenario.

The runner runs every snippet of the plan, writes the report of each check
to `qa/<name>.out.txt`, prints a summary of the scenarios and exits with 0
only when no scenario fails.

A scenario that cannot run states the reason and counts as unverified. The
Linux build of TC-06 is such a scenario on a case-insensitive filesystem:
the runner names the reason and does not count it as a failure. The flag
`--strict` makes an unverified scenario fail the run.

The report of a check covers every scenario that names it, and the summary
names the report of every scenario.

Usage:
    python qa_run_all.py [--build PATH] [--base PATH] [--repo PATH]
                         [--linux PATH] [--no-build] [--strict]
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]

# The checks of the plan. The name is the report of the check, the script is
# the snippet and the arguments name the paths the snippet reads.
SNIPPETS = (
    ("qa_count_files", "qa_count_files.py", ("build",)),
    ("qa_route_files", "qa_route_files.py", ("build",)),
    ("qa_legacy", "qa_legacy.py", ("build", "repo")),
    ("qa_nav", "qa_nav.py", ("build",)),
    ("qa_theme", "qa_theme.py", ("base", "build")),
    ("qa_removed_layers", "qa_removed_layers.py", ("base", "build")),
    ("qa_shortcuts", "qa_shortcuts.py", ("build",)),
    ("qa_modes", "qa_modes.py", ("build",)),
    ("qa_art", "qa_art.py", ("base", "build")),
    ("qa_motion", "qa_motion.py", ("build",)),
    ("qa_filters", "qa_filters.py", ("build", "base")),
    ("qa_redirects", "qa_redirects.py", ("build",)),
    ("qa_profile", "qa_profile.py", ("build", "base")),
    ("qa_language", "qa_language.py", ("build",)),
    ("qa_posts", "qa_posts.py", ("base", "build")),
    ("qa_nojs", "qa_nojs.py", ("build",)),
    ("qa_a11y", "qa_a11y.py", ("build", "base")),
    ("qa_contrast", "qa_contrast.py", ("base", "build")),
    ("qa_deps", "qa_deps.py", ("build", "repo")),
    ("qa_counters", "qa_counters.py", ("base", "build", "repo")),
)

# The scenarios of the plan and the check that runs each of them.
SCENARIOS = (
    ("TC-01", "qa_build"),
    ("TC-02", "qa_gate"),
    ("TC-03", "qa_count_files"),
    ("TC-04", "qa_route_files"),
    ("TC-05", "qa_legacy"),
    ("TC-06", "qa_linux_build"),
    ("TC-07", "qa_nav"),
    ("TC-08", "qa_theme"),
    ("TC-09", "qa_theme"),
    ("TC-10", "qa_removed_layers"),
    ("TC-11", "qa_removed_layers"),
    ("TC-12", "qa_shortcuts"),
    ("TC-13", "qa_shortcuts"),
    ("TC-14", "qa_modes"),
    ("TC-15", "qa_modes"),
    ("TC-16", "qa_modes"),
    ("TC-17", "qa_modes"),
    ("TC-18", "qa_modes"),
    ("TC-19", "qa_modes"),
    ("TC-20", "qa_art"),
    ("TC-21", "qa_art"),
    ("TC-22", "qa_motion"),
    ("TC-23", "qa_motion"),
    ("TC-24", "qa_motion"),
    ("TC-25", "qa_filters"),
    ("TC-26", "qa_filters"),
    ("TC-27", "qa_filters"),
    ("TC-28", "qa_redirects"),
    ("TC-29", "qa_redirects"),
    ("TC-30", "qa_redirects"),
    ("TC-31", "qa_profile"),
    ("TC-32", "qa_legacy"),
    ("TC-33", "qa_language"),
    ("TC-34", "qa_posts"),
    ("TC-35", "qa_posts"),
    ("TC-36", "qa_profile"),
    ("TC-37", "qa_profile"),
    ("TC-38", "qa_profile"),
    ("TC-39", "qa_profile"),
    ("TC-40", "qa_profile"),
    ("TC-41", "qa_nojs"),
    ("TC-42", "qa_a11y"),
    ("TC-43", "qa_a11y"),
    ("TC-44", "qa_contrast"),
    ("TC-45", "qa_a11y"),
    ("TC-46", "qa_deps"),
    ("TC-47", "qa_deps"),
    ("TC-48", "qa_counters"),
)


def npm():
    """Return the command that runs npm.

    On Windows npm is a batch file, and a batch file is run by the command
    processor and not by the program itself.
    """
    if os.name == "nt":
        return ["cmd", "/c", "npm"]
    return ["npm"]


def run(command, cwd):
    """Run a command and return its result."""
    try:
        return subprocess.run(
            command,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
    except OSError as exc:
        return subprocess.CompletedProcess(command, 127, "", str(exc))


def write_report(name, text):
    """Write the report of a check and return its path."""
    path = HERE / f"{name}.out.txt"
    path.write_text(text, encoding="utf-8")
    return path


def main(argv):
    """Run every check and print the summary of the scenarios."""
    parser = argparse.ArgumentParser(description="Run every check of the QA plan.")
    parser.add_argument("--build", default=str(REPO / "dist"), help="the build of the branch")
    parser.add_argument("--base", default=str(REPO.parent / "aisdlc-base" / "dist"), help="the base build")
    parser.add_argument("--repo", default=str(REPO), help="the root of the repository")
    parser.add_argument("--linux", default="", help="the build of a case-sensitive filesystem")
    parser.add_argument("--no-build", action="store_true", help="do not run the build")
    parser.add_argument("--strict", action="store_true", help="an unverified scenario fails the run")
    args = parser.parse_args(argv)

    build = Path(args.build).resolve()
    base = Path(args.base).resolve()
    repo = Path(args.repo).resolve()
    paths = {"build": str(build), "base": str(base), "repo": str(repo)}

    status = {}
    reports = {}

    # TC-01: the build.
    if args.no_build or build == base:
        status["qa_build"] = ("unverified", "the build is not run by the runner")
    else:
        result = run(npm() + ["run", "build"], repo)
        report = result.stdout + result.stderr
        write_report("qa_build", report)
        reports["qa_build"] = "qa_build.out.txt"
        pages = list(build.rglob("*.html")) if build.is_dir() else []
        if result.returncode == 0 and pages:
            status["qa_build"] = ("pass", "")
        else:
            status["qa_build"] = ("fail", f"the build exited with {result.returncode}")

    # TC-02: the deploy gate.
    gate = run([sys.executable, str(repo / "_audit_links_astro.py"), str(build)], repo)
    write_report("qa_gate", gate.stdout + gate.stderr)
    reports["qa_gate"] = "qa_gate.out.txt"
    if gate.returncode == 0 and "[OK] no broken local references" in gate.stdout:
        status["qa_gate"] = ("pass", "")
    else:
        status["qa_gate"] = ("fail", f"the gate exited with {gate.returncode}")

    # TC-06: the Linux build.
    if args.linux:
        linux = Path(args.linux).resolve()
        result = run([sys.executable, str(HERE / "qa_count_files.py"), str(linux)], repo)
        write_report("qa_linux_build", result.stdout + result.stderr)
        reports["qa_linux_build"] = "qa_linux_build.out.txt"
        status["qa_linux_build"] = ("pass" if result.returncode == 0 else "fail", "")
    else:
        status["qa_linux_build"] = (
            "unverified",
            "no case-sensitive filesystem is available; TC-05 is the substitute",
        )

    # Every snippet.
    for name, script, arguments in SNIPPETS:
        command = [sys.executable, str(HERE / script)]
        command += [paths[argument] for argument in arguments]
        result = run(command, repo)
        write_report(name, result.stdout + result.stderr)
        reports[name] = f"{name}.out.txt"
        if result.returncode == 0:
            status[name] = ("pass", "")
        elif result.returncode == 2:
            status[name] = ("unverified", "the check could not run")
        else:
            status[name] = ("fail", "")

    # The summary.
    passed, failed, unverified = [], [], []
    print("scenario  check                status     report")
    for scenario, check in SCENARIOS:
        state, reason = status.get(check, ("unverified", "the check did not run"))
        report = reports.get(check, "-")
        print(f"{scenario:<9} {check:<19} {state:<10} {report}")
        if state == "pass":
            passed.append(scenario)
        elif state == "fail":
            failed.append(scenario)
        else:
            unverified.append((scenario, reason))

    print()
    print(f"passed: {len(passed)} -> {', '.join(passed) or 'none'}")
    print(f"failed: {len(failed)} -> {', '.join(failed) or 'none'}")
    print(f"unverified: {len(unverified)}")
    for scenario, reason in unverified:
        print(f"  {scenario}: {reason}")

    if failed or (unverified and args.strict):
        print("FAIL the matrix of the plan does not hold")
        return 1
    print("PASS the matrix of the plan holds")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
