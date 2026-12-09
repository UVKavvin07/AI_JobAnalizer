# Changes made to the gold labels (review every one)

These edits apply the rules in labelling_notes.md. They were made by Claude, so review the diff
before committing, and revert anything you disagree with.

## All files
- Fixed invalid JSON (trailing commas in ad06/ad12, multi-line strings in ad09/ad10/ad11).
- Trailing spaces removed from titles.
- Locations follow Rule C; statuses follow Rule D; skills follow Rule B; experience follows Rule A.

## Per ad
- ad01: location + (hybrid); experience = "demonstrated track record…" line; status open → not_stated;
  removed "AI engineering", "ML engineering" and the experience line from skills.
- ad02: TensorFlow → PyTorch; added "AI system evaluation", "agent frameworks"; status → closed; full experience line.
- ad03: experience line added; skills one per bullet; "Cloud container orchestration" → AWS, GCP, Azure, Kubernetes, Docker;
  added monitoring/data quality and system design.
- ad04: location → "Australia (remote)"; status → closed; added Google Workspace, Microsoft Office (required named tools);
  removed duplicate "project management tools"; "MLOps" → "MLOps tools"; added "tax/legal/health AI" (preferred).
- ad05: graduation → null (desirable + not timing); experience line added; status → closed; skills one per bullet.
- ad06: JSON fixed; both skills lists → [] (the ad has no requirements list; role types are not skills).
- ad07: status → closed; removed "building or supporting real-time data pipelines" (not in the ad); named tools split.
- ad08: closing_date → 2026-10-10; status → closed (removed); experience → "deep hands-on data science experience";
  personal qualities removed from skills; title copied as written ("Expression of Interest: …").
- ad09: JSON fixed; graduation → null; experience → first required line only; location → (remote).
- ad10: JSON fixed; experience → first years line only; Hadoop/Hive split; experience item removed from preferred.
- ad11: JSON fixed; location → header (Sydney) + (on-site); experience → 5+ years sentence only; cloud tools split; added R.
- ad12: JSON fixed; role_category software_engineering → software (only valid value); location → header + (hybrid);
  Clang-Tidy/Confluence split; added Agile/Scrum; Linux and ArrayFire preferred; NV1 clearance removed from skills.

## Your decisions (NOT changed)
1. Schema: make `organization` nullable → ad06 fails `check` until you do.
2. Schema: add a work_rights value for ads that welcome international candidates → ad08 is still labelled
   full_work_rights, which is WRONG; fix once the value exists.
3. role_category for ad05 (security), ad06 (mixed EOI, mostly analytics roles) and ad08 (title says data scientist,
   responsibilities are productionising ML/GenAI).
4. ad06 experience_requirement: the ad only says "candidates with experience in roles such as…". Currently null.
5. Rule B detail: tools given as examples ("e.g.", "such as") are split out. Change the rule if you prefer shorter lists.
6. Add 2 graduate ads with an explicit "full working rights" requirement (at least one with a closing date).
