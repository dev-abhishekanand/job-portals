from gmail_integration.classifier import classify_email

def test_classifies_interview_invitation():
    result = classify_email("Interview invitation - Frontend Engineer", "Recruiting <hr@example.com>", "Please schedule an interview")
    assert result["category"] == "interview_invitation"
    assert result["proposed_status"] == "interview"

def test_classifies_assessment_and_rejection():
    assessment = classify_email("Technical assessment", snippet="Please complete the coding assessment")
    rejection = classify_email("Update on your application", snippet="We regret to inform you that we will not be proceeding")
    assert assessment["proposed_status"] == "assessment"
    assert rejection["proposed_status"] == "rejected"

def test_classifies_application_confirmation():
    result = classify_email("Thank you for applying", snippet="We received your application")
    assert result["category"] == "application_confirmation"
    assert result["proposed_status"] == "applied"

def test_unknown_email_does_not_propose_status():
    result = classify_email("Hello", snippet="Here is the monthly company newsletter")
    assert result["category"] == "other"
    assert result["proposed_status"] is None
