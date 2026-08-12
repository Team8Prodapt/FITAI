# test_security.py
import time
from core.security import generate_jwt, verify_jwt, redact_pii_from_dict

def run_tests():
    print("🧪 RUNNING SECURITY TEST SUITE...\n")
    
    # --- TEST CASE 1: JWT Valid Login ---
    print("Test 1: Valid JWT Generation & Verification")
    token = generate_jwt("sagnik_demo")
    decoded_user = verify_jwt(token)
    assert decoded_user == "sagnik_demo", "❌ JWT failed to verify valid user."
    print("✅ Passed: Token generated and verified successfully.\n")

    # --- TEST CASE 2: JWT Tampering ---
    print("Test 2: JWT Tampering Rejection")
    fake_token = token + "malicious_data"
    rejected_user = verify_jwt(fake_token)
    assert rejected_user is None, "❌ JWT accepted a tampered token!"
    print("✅ Passed: System successfully blocked tampered token.\n")

    # --- TEST CASE 3: PII Redaction (Simple String) ---
    print("Test 3: PII String Scrubbing")
    raw_text = "My doctor is at sghosh@hospital.com. Call +91 73856 44494 or 555-0199."
    safe_text = redact_pii_from_dict(raw_text)
    assert "[EMAIL REDACTED]" in safe_text, "❌ Email was not redacted."
    assert "[PHONE REDACTED]" in safe_text, "❌ Phone was not redacted."
    assert "73856" not in safe_text, "❌ Sensitive numbers leaked!"
    print("✅ Passed: String successfully scrubbed.\n")

    # --- TEST CASE 4: PII Redaction (Nested Dictionary) ---
    print("Test 4: PII Nested Dictionary Scrubbing")
    raw_profile = {
        "fitness_level": "Beginner",
        "goals": ["Lose weight", "Email my trainer at gym@fitness.com"],
        "injuries": {"details": "Knee pain, Aadhaar: 1234 5678 9012"}
    }
    safe_profile = redact_pii_from_dict(raw_profile)
    
    # Verify the nested data was scrubbed
    assert safe_profile["goals"][1] == "Email my trainer at [EMAIL REDACTED]"
    assert "[ID/CARD REDACTED]" in safe_profile["injuries"]["details"]
    assert safe_profile["fitness_level"] == "Beginner" # Normal data should be untouched
    print("✅ Passed: Nested dictionary successfully scrubbed.\n")

    # --- TEST CASE 5: Malformed Token Rejection (Negative Test) ---
    print("Test 5: Malformed Token Rejection")
    # A hacker sends complete gibberish instead of a real JWT
    malformed_token = "this.is.completely.fake.data"
    rejected_user = verify_jwt(malformed_token)
    
    # We ASSERT that the result is None (meaning the bouncer kicked them out)
    # If the app crashes with an error here, the test fails!
    assert rejected_user is None, "❌ System crashed or accepted a completely invalid token format!"
    print("✅ Passed: System safely rejected malformed token without crashing.\n")

    # --- TEST CASE 6: PII Resiliency against Weird Data (Edge Case) ---
    print("Test 6: PII Resiliency against Non-String Data")
    # A user leaves fields blank, or the database returns numbers and Nulls instead of text
    weird_data = {
        "empty_string": "",
        "null_value": None,
        "age": 25,
        "empty_list": []
    }
    
    # Run it through the scrubber
    safe_weird_data = redact_pii_from_dict(weird_data)
    
    # We ASSERT that the scrubber was smart enough to leave numbers and Nulls alone
    # without throwing a Python TypeError
    assert safe_weird_data["age"] == 25, "❌ Middleware improperly altered an integer."
    assert safe_weird_data["null_value"] is None, "❌ Middleware improperly altered a None type."
    assert safe_weird_data["empty_string"] == "", "❌ Middleware failed on empty strings."
    print("✅ Passed: PII middleware handled edge cases without crashing.\n")
    
    print("🚀 ALL SECURITY TESTS PASSED SUCCESSFULLY!")

if __name__ == "__main__":
    run_tests()