# schema.py
import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)


def _normalise(text: str) -> str:
    """Collapse all whitespace (spaces, newlines, tabs) to single spaces."""
    return " ".join(text.split())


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
            "City and state as written, e.g. 'Sydney, New South Wales, Australia'. Add '(hybrid)' if the ad says hybrid. "
            "Use 'Remote' for fully remote roles. Null if the ad gives no location."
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
            "Graduation or degree timing requirement, copied as written in the ad, "
            "e.g. 'graduating between Dec 2026 and Aug 2027'. Null if not stated."
        ),
    )
    experience_requirement: str | None = Field(
        default=None,
        min_length=1,
        max_length=1500,
        description=(
            "Experience requirement, copied as written in the ad, "
            "e.g. '0-2 years of industry experience'. Null if not stated."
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
    work_rights: Literal["student_visa_ok", "full_work_rights", "citizen_pr_only", "not_stated", "open_to_international"] = Field(
        default="not_stated",
        description=(
            "Work rights the ad requires. "
            "student_visa_ok: student visa holders are explicitly accepted. "
            "full_work_rights: unrestricted work rights in Australia are required "
            "(citizens, permanent residents, or visa holders with full work rights such as the 485 visa). "
            "citizen_pr_only: only Australian/NZ citizens or permanent residents, e.g. due to security clearance. "
            "open_to_international: international candidates are welcome to apply. "
            "not_stated: the ad does not mention work rights."
        ),
    )
    application_status: Literal["open", "closed", "expression_of_interest", "not_stated"] = Field(
        default="not_stated",
        description=(
            "Job-board status lines count as part of the ad. 'No longer accepting applications' or 'Not currently accepting applications' → closed. Use open only if the ad explicitly says so or gives a future closing date. Otherwise not_stated. "
            "open: the ad is currently accepting applications. "
            "closed: the ad says applications have closed. "
            "expression_of_interest: the ad is collecting interest for a future intake or program, "
            "not accepting applications for a specific role yet. "
            "not_stated: the ad does not indicate its status."
        ),
    )

    # --- [] when missing ----------------------------------------------------
    required_skills: list[str] = Field(
        default_factory=list,
        max_length=20,
        description=" Skills the ad lists as required or essential, as short phrases, e.g. ['Python', 'PyTorch'].Technical skills only, not personal qualities like communication or agency. Required unless the line uses preference wording ('a plus', 'valuable', 'desirable', 'optional', 'advantageous')",
    )
    preferred_skills: list[str] = Field(
        default_factory=list,
        max_length=20,
        description="Skills the ad lists as preferred, desirable or nice to have, as short phrases.",
    )

    # --- input repairs (run on raw input, before type checks) --------------
    @field_validator("work_rights", "application_status", mode="before")
    @classmethod
    def null_to_not_stated(cls, v):
        return "not_stated" if v is None else v

    @field_validator("required_skills", "preferred_skills", mode="before")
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