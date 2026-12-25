#!/usr/bin/env python3
"""Submit gold-label fill files as a pull request (O25 pilot / D20 save gate).

    python scripts/24_submit_gold.py                     # all dossier/*/*.fill.json
    python scripts/24_submit_gold.py --fill a.fill.json --fill b.fill.json
    python scripts/24_submit_gold.py --dry-run

The dossier's "Finish & submit" step produces `annotator__<doc_id>.fill.json` files. This
script is the boundary at which a fill becomes a label: it reconstructs each fill through the
*exact* pointer contract in `scripts/23_gold_entry.py`, runs the save gate
(`validate_gold_label`), and **refuses** anything invalid, unevidenced, or quote-less
(AGENTS.md 9). Accepted labels are written to `gold/<doc_id>/<annotator>.label.json` — a
committed, CC-BY-4.0 annotation — then committed on a branch and opened as a PR.

The operator is the authenticated actor (decision 2026-12-08): the annotator never needs a
GitHub account. Requires `gh auth login` once and the `origin` remote to exist.
"""

from __future__ import annotations

import glob
import hashlib
import importlib.util
import json
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

import typer
from rich.console import Console

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from indcorp.eval.gold import GOLD_SCHEMA_VERSION, evidence_quote_check, validate_gold_label

app = typer.Typer(add_completion=False, no_args_is_help=True)
console = Console()

REPO = Path(__file__).resolve().parents[1]
GOLD_DIR = REPO / "gold"


def _load_entry():
    spec = importlib.util.spec_from_file_location(
        "gold_entry_tool", Path(__file__).parent / "23_gold_entry.py"
    )
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


_entry = _load_entry()
reconstruct_gold_label = _entry.reconstruct_gold_label


def _run(cmd: list[str], check: bool = True) -> subprocess.CompletedProcess:
    console.print(f"[dim]$ {' '.join(cmd)}[/dim]")
    return subprocess.run(cmd, check=check, capture_output=True, text=True)


def _default_branch() -> str:
    try:
        out = _run(["git", "rev-parse", "--abbrev-ref", "HEAD"], check=False)
        return out.stdout.strip() or "master"
    except Exception:
        return "master"


def _check_prereqs() -> None:
    auth = _run(["gh", "auth", "status"], check=False)
    if auth.returncode != 0:
        console.print("[red]gh is not authenticated. Run `gh auth login` first.[/red]")
        raise typer.Exit(1)
    remote = _run(["git", "remote", "get-url", "origin"], check=False)
    if remote.returncode != 0:
        console.print("[red]no `origin` remote. Add it with `git remote add origin <url>`.[/red]")
        raise typer.Exit(1)


@app.command()
def submit(
    fill: Annotated[list[str] | None, typer.Option("--fill", help="path to a .fill.json (repeatable)")] = None,
    glob_pat: Annotated[str, typer.Option("--glob", help="glob of fill files")] = "dossier/*/*.fill.json",
    dry_run: Annotated[bool, typer.Option("--dry-run", help="validate only; do not touch git")] = False,
    base: Annotated[str, typer.Option("--base", help="PR base branch (default: current branch)")] = "",
) -> None:
    """Validate fill files and open a PR carrying the accepted labels."""
    paths: list[Path] = [Path(p) for p in (fill or [])]
    paths += [Path(p) for p in sorted(glob.glob(glob_pat))]
    paths = sorted({p.resolve() for p in paths})

    if not paths:
        console.print("[yellow]no fill files found.[/yellow]")
        raise typer.Exit(0)

    console.print(f"{len(paths)} fill file(s) to validate")
    accepted: list[dict] = []
    rejected: list[tuple[str, str]] = []

    for p in paths:
        name = p.name
        try:
            doc = json.loads(p.read_text())
            label = reconstruct_gold_label(doc)
        except Exception as exc:
            rejected.append((name, f"unreadable: {exc}"))
            continue

        problems: list[str] = []
        if not label.doc_id:
            problems.append("empty doc_id")
        if not label.annotator:
            problems.append("empty annotator id")
        _ok, errors, missing = validate_gold_label(label)
        problems.extend(errors)
        if missing:
            problems.append(f"{len(missing)} leaves filled but not evidenced: {', '.join(missing[:5])}")
        quote_less = evidence_quote_check(label.extraction)
        if quote_less:
            problems.append(f"{len(quote_less)} evidence entries with empty quote: {', '.join(quote_less[:5])}")

        if problems:
            rejected.append((name, "; ".join(problems)))
            continue

        out = GOLD_DIR / label.doc_id / f"{label.annotator}.label.json"
        payload = label.model_dump_json(indent=2) + "\n"
        if not dry_run:
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(payload)
        # Report the *reconstructed* label's counts (empty money rows are dropped, and a gap on
        # a placeholder pointer loses to the placeholder), not the raw fill row/gap lists.
        n_evidenced = len(label.extraction.evidence)
        n_gaps = len(label.extraction.disclosure_gaps)
        accepted.append(
            {
                "path": out,
                "doc_id": label.doc_id,
                "annotator": label.annotator,
                "rows": n_evidenced,
                "gaps": n_gaps,
                "sha256": hashlib.sha256(payload.encode()).hexdigest(),
            }
        )
        console.print(f"[green]✓[/green] {name} -> {out.relative_to(REPO)} ({n_evidenced} leaves, {n_gaps} gaps)")

    for name, why in rejected:
        console.print(f"[red]✗[/red] {name}: {why}")

    if not accepted:
        console.print("[red]no valid labels to submit.[/red]")
        raise typer.Exit(1)
    if dry_run:
        console.print(f"\n[dry-run] {len(accepted)} label(s) would be committed; nothing written to git.")
        raise typer.Exit(0)

    _check_prereqs()
    base_branch = base or _default_branch()
    ts = datetime.now(UTC).strftime("%Y-%m-%dT%H%M%SZ")
    branch = f"gold-submit/{ts}"

    _run(["git", "checkout", "-b", branch])
    try:
        _run(["git", "add"] + [str(a["path"].relative_to(REPO)) for a in accepted])
        annotators = ", ".join(sorted({a["annotator"] for a in accepted}))
        _run(["git", "commit", "-m", f"gold: add {len(accepted)} label(s) ({annotators})"])

        body_lines = [
            f"## Gold labels — {len(accepted)} accepted",
            "",
            f"Schema v{GOLD_SCHEMA_VERSION}. Validated by `scripts/24_submit_gold.py`",
            "(schema-valid, fully evidenced, quotes present).",
            "",
            "| doc | annotator | rows | gaps | sha256 |",
            "|---|---|---|---|---|",
        ]
        for a in accepted:
            body_lines.append(
                f"| {a['doc_id']} | {a['annotator']} | {a['rows']} | {a['gaps']} | `{a['sha256'][:12]}` |"
            )
        body = "\n".join(body_lines)

        _run(["git", "push", "-u", "origin", branch])
        _run(
            [
                "gh", "pr", "create",
                "--base", base_branch,
                "--head", branch,
                "--title", f"gold: {len(accepted)} label(s) ({annotators})",
                "--body", body,
            ]
        )
    except subprocess.CalledProcessError as exc:
        console.print(f"[red]git/gh failed: {exc}[/red]")
        console.print("[yellow]branch left in place; fix and re-run the git steps manually, or delete it.[/yellow]")
        raise typer.Exit(1) from None

    console.print(f"[bold green]PR opened from branch {branch} onto {base_branch}.[/bold green]")


if __name__ == "__main__":
    app()
