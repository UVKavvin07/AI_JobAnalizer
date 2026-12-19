# Labelling notes — Job Ad Analyser gold set

The rules used to hand-label the gold set. Every field rule here is ALSO written into the matching
Field description in schema.py, and the general rules are in SYSTEM_PROMPT in prompts.py.
If you change a rule here, change it there too — otherwise the eval measures the gap between
your rules and the model's instructions, not the model.

## General
- Label only what the ad states. Job-board text (LinkedIn header, status lines) counts as part of the ad.
- Text fields are copied as written in the ad, not rephrased.
- Run `python gold_tools.py check` after every label.

## Organization
- The hiring organisation as named in the ad. If posted by a recruiter, use the recruiter's name.
- Required by the schema (deliberate decision): an ad that names neither cannot pass validation and ends as `failed`.

## Rule A — experience_requirement
- Overall experience only: years, seniority, domain.
- Copy ONE line: if a number of years is given, the first line that states it; otherwise the first line that states required experience.
- Tool-specific lines ("Experience with Jira, Git…") are skills, not experience.
- Degree requirements are not experience.
- null if the ad states no overall experience requirement.

## Graduation requirement
- When the candidate must graduate or be studying (e.g. "graduating between Dec 2026 and Aug 2027",
  "Currently enrolled in, or recently graduated from…").
- A degree requirement on its own ("Tertiary qualification in…") is not a graduation requirement → null.

## Rule B — skills
- Technical skills only. No personal qualities (communication, agency, ambiguity, stakeholder management).
- One item per requirement line, as a short phrase.
- If a line names tools or technologies, list each named tool as its own item (Python, PyTorch, AWS, Kubernetes),
  including tools given as examples ("e.g.", "such as"). Add a short phrase only for a non-tool skill in the same line.
- Required unless the line uses preference wording: "a plus", "valuable", "desirable", "highly desirable",
  "advantageous", "preferred", "preferably", "ideally", "optional", "nice to have", "bonus".
- If only part of a line uses preference wording, only that part is preferred
  ("C/C++ (preferably on Linux)" → C/C++ required, Linux preferred).
- Leave out anything the ad says is "not required".
- If the ad has no skills/requirements list, both lists are [].

## Rule C — location
- Use the header location line when there is one; otherwise the location stated in the body.
- Add the working mode in lowercase brackets if the ad states it: (hybrid), (on-site), (remote).
- null if the ad gives no location.

## Rule D — application_status
- "No longer accepting applications", "Not currently accepting applications" or "this job was removed" → closed.
- expression_of_interest: collecting interest for future roles / a talent pool.
- closed takes precedence over expression_of_interest.
- open: only if the ad explicitly says it is accepting applications or gives a future closing date.
- Otherwise not_stated.

## Rule E — role_category
Decide by the main responsibilities, not the job title. If the title and the responsibilities point to
different categories, go with the responsibilities.

| Category | Use when the role mainly… | Includes |
|---|---|---|
| ml_ai | builds, trains, fine-tunes, evaluates or deploys ML models or LLM/agent systems | MLOps; data engineering that mainly supports ML (feature pipelines, model deployment, ML platforms) |
| data_science | produces insight: analysis, statistics, experimentation, forecasting, dashboards | BI and analytics roles; models used for decisions rather than shipped as products |
| software | builds software where ML isn't the focus | Data engineering not tied to ML (ETL, warehousing, data platforms) |
| other | anything else | Security, governance, risk or policy roles focused on AI; non-technical roles |

Tie-breaks, in order:
1. Primary deliverable: a shipped model or AI system → ml_ai; insight, a report or a decision → data_science.
2. Talent pools and EOIs listing several role types: the category of most of the listed roles.

Examples: ad05 (secures AI systems) → other. ad06 (EOI, mostly analytics/BI roles) → data_science.
ad07 (MLOps data engineer) → ml_ai. ad08 (titled Data Scientist, but productionises ML/GenAI/agents) → ml_ai.

## Work rights
- The quote is the sentence stating the requirement, copied exactly. A quote and a label always go together.
- student_visa_ok: student visa holders are explicitly accepted.
- full_work_rights: unrestricted Australian work rights required (citizens, PR, or e.g. 485 holders).
- citizen_pr_only: only citizens/PR, including citizen-only and security-clearance roles.
- open_to_international: the ad explicitly welcomes international/overseas candidates or offers visa sponsorship (ad08).
- not_stated: the ad doesn't mention work rights.
- Keep work_rights_quote BEFORE work_rights in schema.py: the model fills fields in order, so it writes the
  evidence before choosing the label.
