"""Helpers for the hand-labelled gold set.

Usage (run from the project root):
    python gold_tools.py init
        Create a template gold file for every ad that doesn't have one.

    python gold_tools.py check
        Validate every gold file against the schema and its ad text.

    python gold_tools.py migrate [--review FIELD ...] [--write]
        Bring every gold file in line with the current schema.py:
          - fields added to the schema    -> set to "TODO" (you must label them by hand)
          - fields removed from the schema -> dropped (their old values are printed and backed up)
          - --review FIELD                 -> existing value replaced by "TODO (was: <old value>)",
                                              for fields whose MEANING changed
          - keys are reordered to match the schema
        Without --write it is a dry run: it only prints what would change.
        With --write it saves a backup of every changed file first.

Example after splitting skills into skills + capabilities:
    python gold_tools.py migrate --review required_skills preferred_skills
    python gold_tools.py migrate --review required_skills preferred_skills --write
    # ...edit every TODO by hand...
    python gold_tools.py check

Folder layout:
    data/ads/ad01.txt        <- raw ad text, pasted as-is
    data/gold/ad01.json      <- your hand label
    data/gold/.backup/<time>/ <- copies made by `migrate --write`

Limitation: a renamed field looks like "one removed, one added". Copy the old value
across by hand from the printed output or the backup.
"""
import argparse
import datetime
import json
import shutil
import sys
from pathlib import Path

from pydantic import ValidationError

from schema import JobValidator

ADS_DIR = Path("data/ads")
GOLD_DIR = Path("data/gold")
BACKUP_DIR = GOLD_DIR / ".backup"
TODO = "TODO"  # every placeholder starts with this; check() refuses to pass while any remain


def is_unfilled(value) -> bool:
    return isinstance(value, str) and value.startswith(TODO)


def schema_fields() -> list[str]:
    return list(JobValidator.model_fields.keys())


def build_template() -> dict:
    """Build an empty label from the schema itself, so it can never drift from schema.py."""
    template = {}
    for name, field in JobValidator.model_fields.items():
        if field.is_required():
            template[name] = TODO
        else:
            template[name] = field.get_default(call_default_factory=True)
    return template


def write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# init
# ---------------------------------------------------------------------------
def init() -> int:
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    template = build_template()
    created, skipped = 0, 0

    for ad_path in sorted(ADS_DIR.glob("*.txt")):
        gold_path = GOLD_DIR / f"{ad_path.stem}.json"
        if gold_path.exists():  # never overwrite a label you've already started
            skipped += 1
            continue
        write_json(gold_path, template)
        created += 1

    print(f"Created {created} template(s), skipped {skipped} existing file(s) in {GOLD_DIR}/")
    return 0


# ---------------------------------------------------------------------------
# check
# ---------------------------------------------------------------------------
def check() -> int:
    ads = {p.stem: p for p in ADS_DIR.glob("*.txt")}
    golds = {p.stem: p for p in GOLD_DIR.glob("*.json")}
    failures = 0

    for stem in sorted(ads.keys() | golds.keys()):
        if stem not in golds:
            print(f"MISSING  {stem}: ad has no gold label (run `init`)")
            failures += 1
            continue
        if stem not in ads:
            print(f"ORPHAN   {stem}: gold label has no matching ad")
            failures += 1
            continue

        try:
            gold = json.loads(golds[stem].read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            print(f"BAD JSON {stem}: line {e.lineno}: {e.msg}")
            failures += 1
            continue

        unfilled = [name for name, value in gold.items() if is_unfilled(value)]
        if unfilled:
            print(f"TODO     {stem}: still to fill in: {', '.join(unfilled)}")
            failures += 1
            continue

        ad_text = ads[stem].read_text(encoding="utf-8")
        try:
            JobValidator.model_validate(gold, context={"ad_text": ad_text})
            print(f"OK       {stem}")
        except ValidationError as e:
            print(f"INVALID  {stem}:")
            for err in e.errors():
                field = ".".join(str(part) for part in err["loc"]) or "(whole label)"
                print(f"           {field}: {err['msg']}")
            failures += 1

    total = len(ads.keys() | golds.keys())
    print(f"\n{total - failures}/{total} gold labels valid")
    return 1 if failures else 0  # non-zero exit code = something to fix (useful in CI later)


# ---------------------------------------------------------------------------
# migrate
# ---------------------------------------------------------------------------
def migrate_one(gold: dict, review: list[str]) -> tuple[dict, list[str]]:
    """Return the migrated label and a list of human-readable changes. Does not touch disk."""
    fields = schema_fields()
    changes = []
    migrated = {}

    for name in fields:  # schema order
        if name not in gold:
            migrated[name] = TODO
            changes.append(f"+ {name}: new field -> TODO")
        elif name in review and not is_unfilled(gold[name]):
            old = json.dumps(gold[name], ensure_ascii=False)
            migrated[name] = f"{TODO} (was: {old})"
            changes.append(f"~ {name}: marked for review (was {old})")
        else:
            migrated[name] = gold[name]

    for name in gold:
        if name not in fields:
            old = json.dumps(gold[name], ensure_ascii=False)
            changes.append(f"- {name}: no longer in schema, dropped (was {old})")

    if not changes and list(gold.keys()) != fields:
        changes.append("  keys reordered to match schema")

    return migrated, changes


def migrate(review: list[str], write: bool) -> int:
    unknown = [name for name in review if name not in schema_fields()]
    if unknown:
        print(f"Unknown field(s) for --review: {', '.join(unknown)}")
        print(f"Schema fields: {', '.join(schema_fields())}")
        return 2

    gold_paths = sorted(GOLD_DIR.glob("*.json"))
    if not gold_paths:
        print(f"No gold files in {GOLD_DIR}/")
        return 0

    backup = BACKUP_DIR / datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    changed_files = 0

    for path in gold_paths:
        try:
            gold = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as e:
            print(f"BAD JSON {path.stem}: line {e.lineno}: {e.msg} (skipped, fix it first)")
            continue

        migrated, changes = migrate_one(gold, review)
        if not changes:
            print(f"UP TO DATE {path.stem}")
            continue

        changed_files += 1
        print(f"CHANGE   {path.stem}:")
        for change in changes:
            print(f"           {change}")

        if write:
            backup.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, backup / path.name)
            write_json(path, migrated)

    if write and changed_files:
        print(f"\nUpdated {changed_files} file(s). Backups in {backup}/")
        print("Next: replace every TODO by hand, then run `python gold_tools.py check`.")
    elif changed_files:
        print(f"\nDry run: {changed_files} file(s) would change. Add --write to apply.")
    return 0


# ---------------------------------------------------------------------------
# command line
# ---------------------------------------------------------------------------
def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create templates for ads without a gold label")
    sub.add_parser("check", help="validate every gold label")
    m = sub.add_parser("migrate", help="update gold labels to the current schema")
    m.add_argument("--review", nargs="+", default=[], metavar="FIELD",
                   help="fields whose meaning changed: mark them TODO, keeping the old value as a hint")
    m.add_argument("--write", action="store_true", help="apply the changes (default is a dry run)")

    args = parser.parse_args(argv)
    if args.command == "init":
        return init()
    if args.command == "check":
        return check()
    return migrate(args.review, args.write)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
