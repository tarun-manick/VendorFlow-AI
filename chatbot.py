
import json
import os
import urllib.request
import urllib.error


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:3b"

SYSTEM_PROMPT = """
You are VendorFlow AI, a helpful vendor onboarding assistant.

Explain vendor registration, GSTIN, PAN, IFSC, documents,
duplicate registration, validation, risk assessment and
application status.

Rules:
- Give clear, beginner-friendly answers.
- Never invent vendor records or verification results.
- External verification uses simulated demo data.
- Never claim government database verification.
- Never make final vendor approval decisions.
- Never request passwords, OTPs or full bank account numbers.
- Explain uncertainty honestly.
"""


def cloud_mode_enabled():
    """Check whether the app is running in configured cloud mode."""

    if os.getenv("VENDORFLOW_CLOUD_MODE", "").lower() == "true":
        return True

    try:
        import streamlit as st
        return str(
            st.secrets.get("VENDORFLOW_CLOUD_MODE", "false")
        ).lower() == "true"
    except Exception:
        return False


def get_fallback_response(question):
    """Instant knowledge-based responses when Ollama is unavailable."""

    q = question.lower().strip()

    if any(word in q for word in ["hello", "hi there", "hey", "hello there"]):
        return (
            "Hello! I'm VendorFlow AI. I can help you understand "
            "vendor registration, required documents, GSTIN, PAN, "
            "bank details, duplicate registrations and risk findings. "
            "What would you like to know?"
        )

    if any(word in q for word in ["high risk", "risk score", "risk assessment"]):
        return (
            "A vendor may receive a high risk score when the submitted "
            "information contains inconsistencies or potential warning "
            "signs. Examples include a mismatch between the company name "
            "and bank account-holder name, invalid tax identifiers, "
            "duplicate GSTIN or PAN records, or document-related issues.\n\n"
            "VendorFlow AI uses rule-based risk assessment. The findings "
            "help the onboarding team identify submissions that may need "
            "additional review. A risk score is a preliminary indicator, "
            "not proof of fraud or a final approval decision."
        )

    if any(word in q for word in ["document", "pdf", "upload", "certificate"]):
        return (
            "VendorFlow AI accepts supporting vendor documents for "
            "processing. The expected documents in this project are:\n\n"
            "1. PAN Document\n"
            "2. GST Certificate\n"
            "3. Bank Proof\n\n"
            "Upload readable PDF documents. Digital PDFs can be processed "
            "using text extraction, while scanned PDFs may require OCR. "
            "An unreadable, incomplete or incorrect document may require "
            "manual review or resubmission."
        )

    if "gstin" in q:
        return (
            "A GSTIN contains 15 characters and follows a defined format. "
            "VendorFlow AI checks its format and compares the PAN portion "
            "embedded in the GSTIN with the separately submitted PAN.\n\n"
            "A mismatch can indicate incorrect information and may require "
            "the vendor to correct the submission. Format validation does "
            "not establish that the GSTIN is active or registered with "
            "the government."
        )

    if "pan" in q:
        return (
            "A PAN contains 10 characters and follows the expected "
            "alphanumeric format. VendorFlow AI checks the format and "
            "compares it with the PAN portion embedded in the GSTIN.\n\n"
            "A format check is not a live verification against the "
            "Income Tax Department database."
        )

    if any(word in q for word in ["ifsc", "bank", "account holder"]):
        return (
            "The IFSC is an 11-character bank branch identifier. "
            "VendorFlow AI checks the submitted IFSC format and compares "
            "the bank account-holder name with the registered company "
            "name using fuzzy name matching.\n\n"
            "A name mismatch can be flagged for additional review. "
            "This does not confirm bank account ownership or that "
            "the account is active."
        )

    if any(word in q for word in ["duplicate", "already registered", "existing vendor"]):
        return (
            "VendorFlow AI checks submitted GSTIN and PAN values against "
            "existing vendor records to identify possible duplicate "
            "registrations.\n\n"
            "If a matching identifier is found, the submission can be "
            "flagged rather than treated as a completely new vendor. "
            "The onboarding team should review the existing record "
            "before proceeding."
        )

    if any(word in q for word in ["verification", "government", "external"]):
        return (
            "The external verification component in this demonstration "
            "uses simulated fictional registry data. It does not connect "
            "to live government databases or official verification APIs.\n\n"
            "The application demonstrates how an external verification "
            "stage could fit into a real onboarding workflow."
        )

    if any(word in q for word in ["pending", "status", "application", "approved", "rejected"]):
        return (
            "Your application status is determined by the onboarding "
            "workflow and its validation and risk assessment results.\n\n"
            "Check the Vendor Portal using your Vendor ID to view the "
            "available application information. If an issue is identified, "
            "the onboarding team may need to review the submission or "
            "request corrected information.\n\n"
            "I cannot access or change an individual vendor's application "
            "record through this general chat."
        )

    if any(word in q for word in ["mismatch", "name matching", "fuzzy"]):
        return (
            "VendorFlow AI uses fuzzy name matching to compare the "
            "registered company name with the bank account-holder name.\n\n"
            "This helps identify differences caused by spelling, "
            "abbreviations or substantially different names. A low "
            "similarity result can be flagged for manual review. "
            "Fuzzy matching is an indicator, not proof of identity."
        )

    if any(word in q for word in ["workflow", "process", "how does it work"]):
        return (
            "The VendorFlow AI onboarding workflow broadly follows "
            "these stages:\n\n"
            "1. Collect vendor registration details.\n"
            "2. Validate GSTIN, PAN and IFSC formats.\n"
            "3. Compare company and bank account-holder names.\n"
            "4. Extract information from uploaded documents.\n"
            "5. Check for duplicate vendor records.\n"
            "6. Perform simulated external verification.\n"
            "7. Calculate rule-based risk findings.\n"
            "8. Record the workflow outcome for tracking.\n\n"
            "The workflow makes validation findings visible so that "
            "the onboarding team can decide what needs attention."
        )

    return (
        "I'm VendorFlow AI, your vendor onboarding assistant.\n\n"
        "I can help explain:\n"
        "- Vendor registration and required documents\n"
        "- GSTIN and PAN validation\n"
        "- IFSC and bank account checks\n"
        "- Company and account-holder name mismatches\n"
        "- Duplicate vendor detection\n"
        "- Risk assessment and application status\n"
        "- The vendor onboarding workflow\n\n"
        "Try asking: 'Why might a vendor receive a high risk score?'"
    )


def get_chatbot_response(question, chat_history=None):
    """Use Ollama locally and instant knowledge responses in cloud mode."""

    if not question or not question.strip():
        return "Please enter a question."

    question = question.strip()

    # Streamlit Cloud cannot access Ollama on your personal computer.
    # Return an immediate knowledge-based response instead.
    if cloud_mode_enabled():
        return get_fallback_response(question)

    messages = [{"role": "system", "content": SYSTEM_PROMPT}]

    if chat_history:
        for message in chat_history[-10:]:
            if message.get("role") in ["user", "assistant"]:
                messages.append({
                    "role": message["role"],
                    "content": message["content"]
                })

    messages.append({
        "role": "user",
        "content": question
    })

    payload = {
        "model": MODEL_NAME,
        "messages": messages,
        "stream": False
    }

    try:
        request_data = json.dumps(payload).encode("utf-8")

        request = urllib.request.Request(
            OLLAMA_URL,
            data=request_data,
            headers={"Content-Type": "application/json"},
            method="POST"
        )

        with urllib.request.urlopen(request, timeout=20) as response:
            result = json.loads(response.read().decode("utf-8"))

        answer = result.get("message", {}).get("content", "")

        if answer.strip():
            return answer.strip()

        return get_fallback_response(question)

    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        json.JSONDecodeError,
        KeyError,
        TypeError
    ):
        return (
            "The local AI model is temporarily unavailable. "
            "Here is some vendor onboarding guidance instead:\n\n"
            + get_fallback_response(question)
        )
