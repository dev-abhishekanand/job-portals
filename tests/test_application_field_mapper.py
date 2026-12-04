from application_assistant.field_mapper import value_for_field


def test_maps_email_by_label():
    assert value_for_field({"label": "Email address"}, {"email": "a@example.com"}) == "a@example.com"


def test_maps_full_name_from_first_and_last_name():
    profile = {"first_name": "Abhishek", "last_name": "Anand"}
    assert value_for_field({"label": "Full Name"}, profile) == "Abhishek Anand"


def test_does_not_guess_salary_or_work_authorization_answers():
    profile = {"email": "a@example.com", "location": "Patna, India"}
    assert value_for_field({"label": "Expected salary"}, profile) is None
    assert value_for_field({"label": "Are you legally authorized to work?"}, profile) is None


def test_does_not_fill_unrecognised_fields():
    assert value_for_field({"label": "Why do you want to join us?"}, {}) is None


def test_maps_linkedin_url():
    profile = {"linkedin_url": "https://linkedin.com/in/example"}
    assert value_for_field({"label": "LinkedIn profile URL"}, profile) == profile["linkedin_url"]
