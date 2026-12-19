# schema.py
import datetime
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
    model_validator,
)


def _normalise(text: str) -> str:
    """Collapse all whitespace (spaces, newlines, tabs) to single spaces."""
    return " ".join(text.split())


# --- list item types (the limits also appear in the JSON schema the model sees) ---
SkillItem = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]
CapabilityItem = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
MAX_CAPABILITY_WORDS = 7


# Shared wording rules, written once and reused in several descriptions.
PREFERENCE_RULE = (
    "An item is preferred only if its line uses preference wording: 'a plus', 'valuable', "
    "'desirable', 'highly desirable', 'advantageous', 'preferred', 'preferably', 'ideally', "
    "'optional', 'nice to have', 'bonus'. If only part of a line uses preference wording, "
    "only that part is preferred (e.g. 'C/C++ (preferably on Linux)': C/C++ is required, "
    "Linux is preferred). Everything else is required. "
    "Leave out anything the ad says is 'not required'. "
)

SKILL_RULE = (
    "Named technologies only: programming languages, frameworks, libraries, databases, "
    "cloud platforms and services, and tools, e.g. 'Python', 'PyTorch', 'SQL', 'AWS', "
    "'Docker', 'Kubernetes', 'LangChain'. One technology per item, using its usual name. "
    "Include technologies given as examples ('e.g.', 'such as'). "
    "General areas or practices are NOT skills (e.g. 'machine learning', 'AI systems', "
    "'evaluation', 'MLOps'): put those in the capabilities lists. "
)

CAPABILITY_RULE = (
    f"Technical abilities that are not a named technology, as a short noun phrase of at most "
    f"{MAX_CAPABILITY_WORDS} words, e.g. 'AI system evaluation', 'model deployment', "
    "'distributed systems', 'statistical modelling'. "
    "Summarise the ability; do not copy the whole line or list its sub-examples. "
    "NOT capabilities: personal qualities (communication, agency, ownership, handling ambiguity, "
    "stakeholder management), lists of possible backgrounds ('relevant backgrounds may include...'), "
    "and overall experience (that goes in experience_requirement). "
)


class JobValidator(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # --- required ---------------------------------------------------------
    job_title: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="The job title exactly as written in the ad, e.g. 'Graduate Machine Learning Engineer'.",
    )
    organization: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="The name of the hiring organisation, e.g. 'Canva'. If posted by a recruiter, use the recruiter's name.",
    )
    role_category: Literal["ml_ai", "data_science", "software", "other"] = Field(
        ...,
        description=(
            "Choose by the main responsibilities, not the job title. "
            "ml_ai: builds, trains, fine-tunes, evaluates or deploys ML models or LLM/agent systems, "
            "including MLOps and data engineering that mainly supports ML. "
            "data_science: analysis, statistics, experimentation, forecasting, BI or dashboards, "
            "where models inform decisions rather than ship as products. "
            "software: software engineering where ML is not the focus, including data engineering not tied to ML. "
            "other: anything else, including security, governance, risk or policy roles focused on AI. "
            "Tie-breaks: if the main deliverable is a shipped model or AI system choose ml_ai; "
            "if it is insight or decisions choose data_science. "
            "For talent pools listing several role types, choose the category of most of the listed roles."
        ),
    )

    # --- null when missing --------------------------------------------------
    location: str | None = Field(
        default=None,
        min_length=1,
        max_length=100,
        description=(
            "Location copied as written from the ad's header location line if there is one, "
            "otherwise from the body, e.g. 'Sydney, New South Wales, Australia' or "
            "'Melbourne, Victoria, Australia'. Do not include the work mode here (use work_mode). "
            "Null if the ad gives no location."
        ),
    )
    work_rights_quote: str | None = Field(
        default=None,
        min_length=1,
        max_length=500,
        description=(
            "The sentence from the ad that states the work rights requirement, copied word for word. "
            "Required whenever work_rights is not 'not_stated'. Null when work_rights is 'not_stated'."
        ),
    )
    graduation_requirement: str | None = Field(
        default=None,
        min_length=1,
        max_length=500,
        description=(
            "When the candidate must graduate or be studying, copied as written in the ad, "
            "e.g. 'graduating between Dec 2026 and Aug 2027' or "
            "'Currently enrolled in, or recently graduated from, a Bachelor's or Master's program'. "
            "A degree requirement on its own (e.g. 'Tertiary qualification in computer science') "
            "is not a graduation requirement: use null. Null if not stated."
        ),
    )
    experience_requirement: str | None = Field(
        default=None,
        min_length=1,
        max_length=1500,
        description=(
            "Overall experience required (years, seniority or domain), copied as written in the ad. "
            "Copy ONE line only: if a number of years is given, the first line that states it; "
            "otherwise the first line that states required experience, "
            "e.g. '5+ years building production ML/AI systems'. "
            "Tool-specific experience (e.g. 'Experience with Jira, Git') belongs in the skills lists, "
            "and a degree requirement is not experience. "
            "Null if the ad states no overall experience requirement."
        ),
    )
    closing_date: datetime.date | None = Field(
        default=None,
        description=(
            "Application closing date in YYYY-MM-DD format. Null if not stated. "
            "Do not convert relative dates such as 'in two weeks' or 'end of the month'; use null instead."
        ),
    )
    start_date_text: str | None = Field(
        default=None,
        description="Start date copied as written in the ad, e.g. 'February 2027' or 'ASAP'. Null if not stated.",
    )

    # --- "not_stated" when missing ----------------------------------------
    work_mode: Literal["hybrid", "remote", "on_site", "not_stated"] = Field(
        default="not_stated",
        description=(
            "Work mode the ad states. hybrid: part office, part remote. remote: fully remote. "
            "on_site: fully in the office. not_stated: the ad does not say."
        ),
    )
    work_rights: Literal["student_visa_ok", "full_work_rights", "citizen_pr_only", "not_stated", "open_to_international"] = Field(
        default="not_stated",
        description=(
            "Work rights the ad requires. "
            "student_visa_ok: student visa holders are explicitly accepted. "
            "full_work_rights: unrestricted work rights in Australia are required "
            "(citizens, permanent residents, or visa holders with full work rights such as the 485 visa). "
            "citizen_pr_only: only Australian/NZ citizens or permanent residents, "
            "including citizen-only roles and roles requiring a security clearance. "
            "open_to_international: the ad explicitly welcomes international or overseas candidates, "
            "or offers visa sponsorship. Relocation assistance alone is not visa sponsorship. "
            "not_stated: the ad does not mention work rights."
        ),
    )
    application_status: Literal["open", "closed", "expression_of_interest", "not_stated"] = Field(
        default="not_stated",
        description=(
            "Job-board status lines count as part of the ad. "
            "closed: the ad says applications have closed, e.g. 'No longer accepting applications', "
            "'Not currently accepting applications' or 'this job was removed'. "
            "expression_of_interest: the ad is collecting interest for future roles or a talent pool, "
            "not accepting applications for a specific role yet. "
            "open: only if the ad explicitly says it is accepting applications or gives a future closing date. "
            "not_stated: the ad does not indicate its status. "
            "If both closed and expression_of_interest apply, choose closed."
        ),
    )

    # --- [] when missing ----------------------------------------------------
    required_skills: list[SkillItem] = Field(
        default_factory=list,
        max_length=20,
        description=(
            "Required named technologies. " + SKILL_RULE + PREFERENCE_RULE
            + "Empty list if the ad names no required technologies."
        ),
    )
    preferred_skills: list[SkillItem] = Field(
        default_factory=list,
        max_length=20,
        description=(
            "Preferred named technologies. " + SKILL_RULE + PREFERENCE_RULE
            + "Empty list if there are none."
        ),
    )
    required_capabilities: list[CapabilityItem] = Field(
        default_factory=list,
        max_length=15, 
        description=(
            "Required technical capabilities. " + CAPABILITY_RULE + PREFERENCE_RULE
            + "If one line names technologies and also a broader ability, put the technologies in "
            "the skills lists and the ability here. Empty list if there are none."
        ),
    )
    preferred_capabilities: list[CapabilityItem] = Field(
        default_factory=list,
        max_length=15,
        description=(
            "Preferred technical capabilities. " + CAPABILITY_RULE + PREFERENCE_RULE
            + "Empty list if there are none."
        ),
    )

    # --- input repairs (run on raw input, before type checks) --------------
    @field_validator("work_rights", "application_status", "work_mode", mode="before")
    @classmethod
    def null_to_not_stated(cls, v):
        return "not_stated" if v is None else v

    @field_validator(
        "required_skills",
        "preferred_skills",
        "required_capabilities",
        "preferred_capabilities",
        mode="before",
    )
    @classmethod
    def null_to_empty_list(cls, v):
        return [] if v is None else v

    @field_validator(
        "location",
        "work_rights_quote",
        "graduation_requirement",
        "experience_requirement",
        "start_date_text",
        mode="before",
    )
    @classmethod
    def empty_to_none(cls, v):
        return None if isinstance(v, str) and not v.strip() else v

    # --- rules (run on validated values) -----------------------------------
    @field_validator(
        "required_skills",
        "preferred_skills",
        "required_capabilities",
        "preferred_capabilities",
    )
    @classmethod
    def drop_duplicates(cls, items: list[str]) -> list[str]:
        """Silent repair: remove case-insensitive duplicates, keep the first spelling and the order."""
        seen: set[str] = set()
        unique = []
        for item in items:
            key = item.casefold()
            if key not in seen:
                seen.add(key)
                unique.append(item)
        return unique

    @field_validator("required_capabilities", "preferred_capabilities")
    @classmethod
    def capabilities_are_short(cls, items: list[str]) -> list[str]:
        too_long = [item for item in items if len(item.split()) > MAX_CAPABILITY_WORDS]
        if too_long:
            raise ValueError(
                f"capabilities must be at most {MAX_CAPABILITY_WORDS} words each; "
                f"shorten these to a short noun phrase: {too_long}"
            )
        return items

    @field_validator("work_rights_quote")
    @classmethod
    def quote_must_be_in_ad(cls, v, info: ValidationInfo):
        """Catch hallucinated quotes. Only runs when the ad text is passed as context:
        JobValidator.model_validate(data, context={"ad_text": ad_text})"""
        ad_text = (info.context or {}).get("ad_text")
        if v is not None and ad_text is not None and _normalise(v) not in _normalise(ad_text):
            raise ValueError(
                "work_rights_quote does not appear in the ad: copy the sentence word for word "
                "or set work_rights to 'not_stated' and work_rights_quote to null"
            )
        return v

    @model_validator(mode="after")
    def quote_and_label_agree(self):
        has_quote = self.work_rights_quote is not None
        stated = self.work_rights != "not_stated"

        if has_quote and not stated:
            raise ValueError(
                "work_rights_quote is present but work_rights is 'not_stated': "
                "classify the quote or remove it"
            )
        if stated and not has_quote:
            raise ValueError(
                f"work_rights is '{self.work_rights}' but no work_rights_quote supports it: "
                "add the exact sentence or use 'not_stated'"
            )
        return self

    @model_validator(mode="after")
    def required_and_preferred_do_not_overlap(self):
        """An item cannot be both required and preferred."""
        pairs = [
            ("required_skills", "preferred_skills"),
            ("required_capabilities", "preferred_capabilities"),
        ]
        for required_name, preferred_name in pairs:
            required = {item.casefold() for item in getattr(self, required_name)}
            both = [item for item in getattr(self, preferred_name) if item.casefold() in required]
            if both:
                raise ValueError(
                    f"{both} appear in both {required_name} and {preferred_name}: "
                    "keep each item in one list only, using the preference-wording rule"
                )
        return self
