# Labelling notes — Job Ad Analyser gold set

DRAFT written from the rules agreed in review. Read it, change anything you disagree with,
and rewrite it in your own words. These rules must also appear in the field descriptions in schema.py.

## General
- Label only what the ad states. Job-board text (LinkedIn header, status lines) counts as part of the ad.
- Text fields are copied as written in the ad, not rephrased.
- Run `python gold_tools.py check` after every label.

## Rule A — experience_requirement
- Overall experience only: years, seniority, domain.
- If a number of years is given, copy the first line that states it. Otherwise copy the first line that states required experience.
- Tool-specific lines ("Experience with Jira, Git…") are skills, not experience.
- Degree requirements are not experience and not graduation timing.
- null if the ad states no overall experience requirement.

## Rule B — skills
- Technical skills only. No personal qualities (communication, agency, ambiguity, stakeholder management).
- One item per bullet line, as a short phrase.
- If a bullet names tools or technologies, list each named tool as its own item (Python, PyTorch, AWS, Kubernetes),
  including tools given as examples ("e.g.", "such as"). Add a short phrase only for a non-tool skill in the same bullet.
- Required unless the line uses preference wording: "a plus", "valuable", "desirable", "highly desirable",
  "advantageous", "preferred", "preferably", "ideally", "optional", "nice to have", "bonus".
- Leave out anything the ad says is "not required".
- If the ad has no skills/requirements list, both lists are [].

## Rule C — location
- Use the header location line when there is one; otherwise the location stated in the body.
- Add the working mode in lowercase brackets if the ad states it: (hybrid), (on-site), (remote).
- null if the ad gives no location.

## Rule D — application_status
- "No longer accepting applications", "Not currently accepting applications" or "this job was removed" → closed.
- closed takes precedence over expression_of_interest.
- expression_of_interest: collecting interest for future roles / a talent pool.
- open: only if the ad explicitly says it is accepting applications or gives a future closing date.
- Otherwise not_stated.

## Rule E — role_category (OPEN: your decision)
- Choose by what the responsibilities emphasise, not by the job title.
- Open question: AI security / governance roles (ad05) → ml_ai or other?

## Work rights
- The quote is the sentence stating the requirement, copied exactly.
- citizen_pr_only also covers citizen-only and security-clearance roles.
- Open question: ads that welcome international candidates (ad08) — needs a new schema value.

## Open questions / decisions pending
- See CHANGES.md "Your decisions".
