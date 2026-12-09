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
Rule E: role_category

Decide by the main responsibilities, not the job title. If the title and the responsibilities point to different categories, go with the responsibilities.

Category	Use when the role mainly…	Includes
ml_ai	builds, trains, fine-tunes, evaluates or deploys ML models or LLM/agent systems	MLOps; data engineering that mainly supports ML (feature pipelines, model deployment, ML platforms)
data_science	produces insight: analysis, statistics, experimentation, forecasting, dashboards	BI and analytics roles; models used for decisions rather than shipped as products
software	builds software where ML isn't the focus	Data engineering not tied to ML (ETL, warehousing, data platforms)
other	anything else	Security, governance, risk or policy roles focused on AI; non-technical roles

Tie-breaks, in order:

Primary deliverable: a shipped model or AI system → ml_ai; insight, a report or a decision → data_science.
Talent pools and EOIs listing several role types: the category of most of the listed roles.

Examples: ad05 (secures AI systems) → other. ad06 (EOI, mostly analytics/BI roles) → data_science. ad07 (MLOps data engineer) → ml_ai. ad08 (titled Data Scientist, but productionises ML/GenAI/agents) → ml_ai.

## Work rights
- The quote is the sentence stating the requirement, copied exactly.
- citizen_pr_only also covers citizen-only and security-clearance roles.
- Open question: ads that welcome international candidates (ad08) — needs a new schema value.
