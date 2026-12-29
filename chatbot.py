
import os

GROQ_MODEL = "openai/gpt-oss-20b"

SYSTEM_PROMPT = """
You are VendorFlow AI, a helpful vendor onboarding assistant.

Your responsibilities:
1. Explain vendor registration.
2. Explain GSTIN and PAN requirements.
3. Explain IFSC and bank details.
4. Explain required documents (PAN Document, GST Certificate and Bank Proof are the three necessary ones).
5. Help vendors understand duplicate registration messages.
6. Explain preliminary validation and application status.
7. Explain risk assessment findings.
8. Answer questions politely and simply.

Important rules:
- Give clear, beginner-friendly answers.
- Do not invent vendor records or verification results.
- Never claim that GSTIN or PAN was verified against a
  government database.
- External verification uses simulated demo data.
- Never ask users to share passwords, OTPs or full bank
  account numbers.
- Do not make final vendor approval decisions.
- If you do not know an answer, say so.
"""


def get_secret(name, default=None):
    """Read a secret from environment variables or Streamlit Secrets."""

    value = os.getenv(name)

    if value:
        return value

    try:
        import streamlit as st
        return st.secrets.get(name, default)
    except Exception:
        return default


def get_fallback_response(question):
    """Basic guidance if the Groq service is unavailable."""

    q = question.lower().strip()

    if q in ["hi", "hello", "hey", "hi there", "hello there"]:
        return (
            "Hello! I'm VendorFlow AI. I can help with "
            "vendor registration, documents, GSTIN, PAN, "
            "bank details, duplicate detection and risk assessment."
        )

    if any(x in q for x in ["risk", "risk score", "high risk"]):
        return (
            "VendorFlow AI uses rule-based risk assessment. "
            "Potential findings include invalid tax identifiers, "
            "bank account-holder name mismatches, duplicate records "
            "and document issues. These findings help reviewers "
            "identify submissions requiring additional attention. "
            "A risk score is not proof of fraud or a final decision."
        )

    if "document" in q or "pdf" in q:
        return (
            "The expected documents are PAN Document, GST Certificate "
            "and Bank Proof. Digital PDFs are processed through text "
            "extraction, while scanned PDFs may require OCR. "
            "Unreadable or incomplete documents may require review."
        )

    if "gstin" in q:
        return (
            "A GSTIN contains 15 characters. VendorFlow AI checks "
            "its format and compares the PAN embedded in the GSTIN "
            "with the separately entered PAN. This is format "
            "validation, not live government verification."
        )

    if "pan" in q:
        return (
            "A PAN contains 10 characters and follows a defined "
            "alphanumeric format. VendorFlow AI checks its format "
            "and consistency with the PAN embedded in the GSTIN."
        )

    if any(x in q for x in ["ifsc", "bank", "account holder"]):
        return (
            "VendorFlow AI checks the IFSC format and compares "
            "the registered company name with the bank "
            "account-holder name using fuzzy matching. "
            "A mismatch may require manual review."
        )

    if "duplicate" in q:
        return (
            "VendorFlow AI checks GSTIN and PAN against existing "
            "vendor records. A matching identifier can indicate "
            "a possible duplicate that should be reviewed."
        )

    if "verification" in q or "government" in q:
        return (
            "The external verification feature uses simulated "
            "fictional registry data. It does not contact live "
            "government databases."
        )

    return (
        "I can help explain vendor registration, documents, "
        "GSTIN, PAN, IFSC, duplicate detection, risk assessment "
        "and workflow tracking. Please try asking about one "
        "of these topics."
    )


def get_groq_response(question, chat_history=None):
    """Generate a hosted LLM response using Groq."""

    from groq import Groq

    api_key = get_secret("GROQ_API_KEY")

    if not api_key:
        raise ValueError("Groq API key is not configured.")

    client = Groq(
        api_key=api_key,
        timeout=30.0,
        max_retries=1
    )

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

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

    completion = client.chat.completions.create(
        model=GROQ_MODEL,
        messages=messages,
        temperature=0.4,
        max_completion_tokens=700
    )

    answer = completion.choices[0].message.content

    if answer and answer.strip():
        return answer.strip()

    return get_fallback_response(question)


def get_chatbot_response(question, chat_history=None):
    """Generate responses exclusively through Groq."""

    if not question or not question.strip():
        return "Please enter a question."

    question = question.strip()

    try:
        return get_groq_response(question, chat_history)

    except Exception:
        return (
            "The hosted AI service is temporarily unavailable. "
            "Here is some basic guidance instead:\n\n"
            + get_fallback_response(question)
        )
