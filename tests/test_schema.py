import pytest
from schema import JobValidator
from pydantic import ValidationError

@pytest.fixture
def valid_data():
    """Provide a dictionary with valid data for the JobValidator model."""
    return {
        "job_title": "Graduate Machine Learning Engineer",
        "organization": "Canva",
        "role_category": "ml_ai",
    }


def test_only_required_fields(valid_data):
    """Test to check if only required fields are accepted and validated correctly."""
    #arrange
    test_data = {**valid_data}

    #act
    job = JobValidator(**test_data)

    #assert
    assert job.job_title == "Graduate Machine Learning Engineer"
    assert job.organization == "Canva"
    assert job.role_category == "ml_ai"

def test_nulls(valid_data):
    """Test to check if null values for optional fields are handled correctly."""
    #arrange
    test_data = {**valid_data, "application_status": None}

    #act
    job = JobValidator(**test_data)

    #assert
    assert job.application_status == "not_stated"

def test_nulls_to_empty_list(valid_data):
    """Test to check if null values for required_skills are converted to an empty list."""
    #arrange
    test_data = {**valid_data, "required_skills": None}

    #act
    job = JobValidator(**test_data)

    #assert
    assert job.required_skills == []


def test_location_with_spaces(valid_data):
    """Test to check if location with only spaces is treated as None."""

    #arrange
    test_data = {**valid_data, "location": "      "}

    #act
    job = JobValidator(**test_data)

    #assert 
    assert job.location == None

def test_line_breaks_in_work_rights_quote_accepted(valid_data):
    """Test to check if line breaks in work_rights_quote are accepted and normalized."""

    #arrange
    test_data = {**valid_data,"work_rights": "full_work_rights", "work_rights_quote": "Need full working rights. No student visa applicants."}

    #act
    job = JobValidator.model_validate(test_data, context={"ad_text": "Need full\n\n working rights.\n\n No student visa applicants."})

    #assert
    assert job.work_rights_quote == "Need full working rights. No student visa applicants."

def test_label_present_quote_notpresent_rejected(valid_data):
    """Test to check if mismatched work_rights_quote is rejected when work_rights is not the same."""
    #arrange
    test_data = {**valid_data,"work_rights": "full_work_rights", "work_rights_quote": None}

    #act
    with pytest.raises(ValidationError, match="no work_rights_quote supports it"):
        JobValidator.model_validate(test_data)

def test_label_not_present_quote_present_rejected(valid_data):
    """Test to check if mismatched work_rights_quote is rejected when work_rights is not the same."""

    #arrange
    test_data = {**valid_data,"work_rights": "not_stated", "work_rights_quote": "Need full working rights. No student visa applicants."}

    #act
    with pytest.raises(ValidationError, match="classify the quote or remove it"):
        job = JobValidator.model_validate(test_data, context={"ad_text": "Need full working rights. No student visa applicants."})


def test_madeup_quote(valid_data):
    """Test to check if a made up work_rights_quote is rejected when it does not appear in the ad text."""
    #arrange
    test_data = {**valid_data,"work_rights": "full_work_rights", "work_rights_quote": "This is a made up quote."}

    #act
    with pytest.raises(ValidationError, match="does not appear in the ad"):
        job = JobValidator.model_validate(test_data, context={"ad_text": "Need full working rights. No student visa applicants."})

def test_closing_date_text_rejected(valid_data):
    """Test to check if closing_date_text is rejected when it is not a valid date or datetime."""
    #arrange
    test_data = {**valid_data,"closing_date": "Applications close next Friday."}

    #act
    with pytest.raises(ValidationError, match="Input should be a valid date or datetime"):
        job = JobValidator.model_validate(test_data)


def test_extra_fields_ignored(valid_data):
    """Test to check if extra fields not defined in the schema are rejected."""
    #arrange
    test_data = {**valid_data,"extra_field": "This field is not defined in the schema."}

    #act
    with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
        job = JobValidator.model_validate(test_data)
    
