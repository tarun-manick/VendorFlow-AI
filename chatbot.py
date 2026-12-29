
import json
import urllib.request
import urllib.error


OLLAMA_URL = "http://localhost:11434/api/chat"
MODEL_NAME = "llama3.2:3b"


SYSTEM_PROMPT = """
You are VendorFlow AI, a helpful vendor onboarding assistant.

Your responsibilities:
1. Explain vendor registration.
2. Explain GSTIN and PAN requirements.
3. Explain IFSC and bank details.
4. Explain required documents.
5. Help vendors understand duplicate registration messages.
6. Explain preliminary validation and application status.
7. Answer questions politely and simply.

Important rules:
- Give clear, beginner-friendly answers.
- Do not invent vendor records or verification results.
- Never claim that a GSTIN or PAN has been verified against a
  government database.
- Explain that the current external verification feature uses
  simulated demo data.
- Do not ask users to share passwords, OTPs, or full bank
  account numbers in chat.
- If you do not know an answer, say so.
- Do not make final vendor approval decisions.
"""


def get_fallback_response(question):
    """Rule-based fallback if Ollama is unavailable."""

    question = question.lower().strip()

    if "document" in question or "pdf" in question:
        return (
            "The required documents are PAN Document, "
            "GST Certificate, and Bank Proof. Upload all three "
            "as readable PDF files."
        )

    elif "gstin" in question:
        return (
            "Please enter a GSTIN with 15 characters. "
            "The PAN embedded in the GSTIN should match "
            "the PAN entered separately."
        )

    elif "pan" in question:
        return (
            "A PAN should contain 10 characters and follow "
            "the expected format. Check that it matches "
            "the PAN embedded in your GSTIN."
        )

    elif "ifsc" in question or "bank" in question:
        return (
            "Check your IFSC code and ensure that the bank "
            "account holder name matches your registered "
            "business name."
        )

    elif "duplicate" in question:
        return (
            "A possible duplicate registration requires "
            "manual review by the onboarding team."
        )

    elif "verification" in question:
        return (
            "The current external verification feature uses "
            "fictional demo data. It does not contact a live "
            "government database."
        )

    else:
        return (
            "Please check your registration details and "
            "uploaded documents. You can ask about GSTIN, "
            "PAN, IFSC, documents, or duplicate registration."
        )


def get_chatbot_response(question, chat_history=None):
    """
    Generate a response using the locally running Ollama model.

    Falls back to rule-based responses if Ollama is unavailable.
    """

    if not question or not question.strip():
        return "Please enter a question."

    messages = [
        {
            "role": "system",
            "content": SYSTEM_PROMPT
        }
    ]

    # Include recent conversation history for context.
    if chat_history:
        for message in chat_history[-10:]:
            if message.get("role") in ["user", "assistant"]:
                messages.append({
                    "role": message["role"],
                    "content": message["content"]
                })

    # Add the latest question.
    messages.append({
        "role": "user",
        "content": question.strip()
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
            headers={
                "Content-Type": "application/json"
            },
            method="POST"
        )

        with urllib.request.urlopen(request, timeout=120) as response:
            result = json.loads(response.read().decode("utf-8"))

        answer = result.get("message", {}).get("content", "")

        if answer.strip():
            return answer.strip()

        return get_fallback_response(question)

    except (urllib.error.URLError, TimeoutError, OSError):
        return (
            "I couldn't connect to the local AI model right now. "
            "Here is some basic help instead:\n\n"
            + get_fallback_response(question)
        )

    except (json.JSONDecodeError, KeyError, TypeError):
        return (
            "I encountered a problem reading the AI response. "
            "Please try asking your question again."
        )
