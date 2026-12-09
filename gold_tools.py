"""Helpers for the hand-labelled gold set.

Usage (run from the project root):
    python gold_tools.py init    # create a template gold file for every ad that doesn't have one
    python gold_tools.py check   # validate every gold file against the schema and its ad text

Folder layout:
    data/ads/ad_01.txt    ← raw ad text, pasted as-is
    data/gold/ad_01.json  ← your hand label
"""
import json
import sys
from pathlib import Path

from pydantic import ValidationError

from schema import JobValidator

ADS_DIR = Path("data/ads")
GOLD_DIR = Path("data/gold")
TODO = "TODO"  # placeholder for required fields; must be replaced by hand


def build_template() -> dict:
    """Build an empty label from the schema itself, so it can never drift from schema.py."""
    template = {}
    for name, field in JobValidator.model_fields.items():
        if field.is_required():
            template[name] = TODO
        else:
            template[name] = field.get_default(call_default_factory=True)
    return template


def init() -> None:
    GOLD_DIR.mkdir(parents=True, exist_ok=True)
    template = build_template()
    created, skipped = 0, 0

    for ad_path in sorted(ADS_DIR.glob("*.txt")):
        gold_path = GOLD_DIR / f"{ad_path.stem}.json"
        if gold_path.exists():  # never overwrite a label you've already started
            skipped += 1
            continue
        gold_path.write_text(json.dumps(template, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        created += 1

    print(f"Created {created} template(s), skipped {skipped} existing file(s) in {GOLD_DIR}/")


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

        unfilled = [name for name, value in gold.items() if value == TODO]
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


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else ""
    if command == "init":
        init()
    elif command == "check":
        sys.exit(check())
    else:
        print(__doc__)
        sys.exit(2)
