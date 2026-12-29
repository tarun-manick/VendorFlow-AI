
def calculate_risk_score(verification_result, document_results, duplicate_found=False):
    risk_score = 0
    findings = []

    weights = {
        "GSTIN Format": 20,
        "PAN Format": 20,
        "GSTIN-PAN Cross Verification": 25,
        "IFSC Format": 10,
        "Email Format": 5,
        "Fuzzy Bank Account Name Matching": 15,
        "Document Availability": 10,
        "Country Eligibility": 10
    }

    for check in verification_result["checks"]:
        if not check["passed"]:
            weight = weights.get(check["check"], 10)
            risk_score += weight

            findings.append({
                "issue": check["check"],
                "description": check["message"],
                "risk_points": weight
            })

    for document_name, result in document_results.items():
        if result["status"] != "SUCCESS":
            risk_score += 10
            findings.append({
                "issue": "Document Extraction",
                "description": f"{document_name} could not be processed.",
                "risk_points": 10
            })

    if duplicate_found:
        risk_score += 35
        findings.append({
            "issue": "Duplicate Vendor",
            "description": "A matching GSTIN or PAN exists in the database.",
            "risk_points": 35
        })

    risk_score = min(risk_score, 100)

    if risk_score < 25:
        category = "LOW"
    elif risk_score < 60:
        category = "MEDIUM"
    else:
        category = "HIGH"

    return {
        "risk_score": risk_score,
        "risk_category": category,
        "findings": findings
    }


def generate_ai_explanation(risk_data):
    findings = risk_data["findings"]

    if not findings:
        explanation = (
            "No issues were detected by the configured validation checks. "
            "The vendor has a low screening risk. This does not guarantee "
            "that the vendor's details are genuine."
        )
    else:
        explanation = (
            f"The vendor received a {risk_data['risk_category']} risk "
            f"screening score of {risk_data['risk_score']}/100.\n\n"
            "Issues requiring attention:\n"
        )

        for finding in findings:
            explanation += (
                f"\n- {finding['issue']}: "
                f"{finding['description']}"
            )

        explanation += (
            "\n\nRecommended action: Review the listed issues and "
            "verify supporting information before onboarding approval."
        )

    return {
        "available": True,
        "explanation": explanation
    }


def assess_vendor_risk(
    verification_result,
    document_results,
    duplicate_found=False
):
    risk_data = calculate_risk_score(
        verification_result,
        document_results,
        duplicate_found
    )

    explanation = generate_ai_explanation(risk_data)

    return {
        "risk_score": risk_data["risk_score"],
        "risk_category": risk_data["risk_category"],
        "findings": risk_data["findings"],
        "ai_available": explanation["available"],
        "ai_explanation": explanation["explanation"]
    }
