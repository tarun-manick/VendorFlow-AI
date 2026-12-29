import re
from rapidfuzz import fuzz


# ==========================================
# 1. GSTIN FORMAT VALIDATION
# ==========================================

def validate_gstin(gstin):

    pattern = (
        r"^[0-9]{2}[A-Z]{5}[0-9]{4}"
        r"[A-Z][1-9A-Z]Z[0-9A-Z]$"
    )

    gstin = gstin.strip().upper()

    return bool(re.fullmatch(pattern, gstin))


# ==========================================
# 2. PAN FORMAT VALIDATION
# ==========================================

def validate_pan(pan):

    pattern = r"^[A-Z]{5}[0-9]{4}[A-Z]$"

    pan = pan.strip().upper()

    return bool(re.fullmatch(pattern, pan))


# ==========================================
# 3. GSTIN-PAN CROSS VERIFICATION
# ==========================================

def verify_gstin_pan_match(gstin, pan):

    gstin = gstin.strip().upper()
    pan = pan.strip().upper()

    if not validate_gstin(gstin):
        return False

    if not validate_pan(pan):
        return False

    extracted_pan = gstin[2:12]

    return extracted_pan == pan


# ==========================================
# 4. IFSC FORMAT VALIDATION
# ==========================================

def validate_ifsc(ifsc):

    pattern = r"^[A-Z]{4}0[A-Z0-9]{6}$"

    ifsc = ifsc.strip().upper()

    return bool(re.fullmatch(pattern, ifsc))


# ==========================================
# 5. EMAIL VALIDATION
# ==========================================

def validate_email(email):

    pattern = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"

    return bool(
        re.fullmatch(pattern, email.strip())
    )


# ==========================================
# 6. COMPANY NAME NORMALIZATION
# ==========================================

def normalize_name(name):

    name = name.upper().strip()

    # Standardize common legal suffix variations.
    # For example:
    # PRIVATE LIMITED -> PVT LTD
    # PRIV LIMITED -> PVT LTD

    replacements = {
        "PRIVATE": "PVT",
        "PRIV": "PVT",
        "LIMITED": "LTD",
    }

    for old, new in replacements.items():

        name = re.sub(
            rf"\b{old}\b",
            new,
            name
        )

    # Remove punctuation and extra spaces.
    name = re.sub(r"[^A-Z0-9 ]", " ", name)

    name = re.sub(r"\s+", " ", name).strip()

    return name


# ==========================================
# 7. FUZZY BANK ACCOUNT NAME MATCHING
# ==========================================

def compare_account_names(company, account_holder):

    company_name = normalize_name(company)

    bank_name = normalize_name(account_holder)

    if not company_name or not bank_name:

        return {
            "score": 0,
            "result": "MISMATCH",
            "passed": False,
            "message": "One or both account names are empty."
        }

    # Calculate similarity between the two names.
    score = round(
        fuzz.ratio(company_name, bank_name),
        2
    )

    # Apply project-defined thresholds.
    if score >= 90:

        result = "STRONG MATCH"
        passed = True

        message = (
            f"Strong name match. Similarity score: {score}%."
        )

    elif score >= 75:

        result = "MANUAL REVIEW"
        passed = False

        message = (
            f"Names are reasonably similar but require "
            f"manual review. Similarity score: {score}%."
        )

    else:

        result = "MISMATCH"
        passed = False

        message = (
            f"Bank account name differs significantly from "
            f"the company name. Similarity score: {score}%."
        )

    return {
        "score": score,
        "result": result,
        "passed": passed,
        "message": message
    }


# ==========================================
# 8. MAIN VERIFICATION ENGINE
# ==========================================

def verify_vendor(vendor):

    checks = []

    # GSTIN FORMAT

    gstin_valid = validate_gstin(vendor["GSTIN"])

    checks.append({
        "check": "GSTIN Format",
        "passed": gstin_valid,
        "message": (
            "GSTIN format is valid."
            if gstin_valid
            else "Invalid GSTIN format."
        )
    })

    # PAN FORMAT

    pan_valid = validate_pan(vendor["PAN"])

    checks.append({
        "check": "PAN Format",
        "passed": pan_valid,
        "message": (
            "PAN format is valid."
            if pan_valid
            else "Invalid PAN format."
        )
    })

    # GSTIN-PAN CROSS VERIFICATION

    gstin_pan_match = verify_gstin_pan_match(
        vendor["GSTIN"],
        vendor["PAN"]
    )

    checks.append({
        "check": "GSTIN-PAN Cross Verification",
        "passed": gstin_pan_match,
        "message": (
            "PAN extracted from GSTIN matches submitted PAN."
            if gstin_pan_match
            else "PAN inside GSTIN does not match submitted PAN."
        )
    })

    # IFSC FORMAT

    ifsc_valid = validate_ifsc(vendor["IFSC"])

    checks.append({
        "check": "IFSC Format",
        "passed": ifsc_valid,
        "message": (
            "IFSC format is valid."
            if ifsc_valid
            else "Invalid IFSC format."
        )
    })

    # EMAIL FORMAT

    email_valid = validate_email(vendor["Email"])

    checks.append({
        "check": "Email Format",
        "passed": email_valid,
        "message": (
            "Email format is valid."
            if email_valid
            else "Invalid email format."
        )
    })

    # FUZZY BANK ACCOUNT NAME MATCHING

    name_result = compare_account_names(
        vendor["Company"],
        vendor["Account Holder"]
    )

    checks.append({
        "check": "Fuzzy Bank Account Name Matching",
        "passed": name_result["passed"],
        "message": name_result["message"],
        "score": name_result["score"],
        "result": name_result["result"]
    })

    # DOCUMENT AVAILABILITY

    documents = vendor["Documents"]

    documents_valid = (
        len(documents) == 3
        and all(documents)
    )

    checks.append({
        "check": "Document Availability",
        "passed": documents_valid,
        "message": (
            "All required documents are uploaded."
            if documents_valid
            else "Required documents are missing."
        )
    })

    # COUNTRY CHECK

    india_vendor = vendor["Country"] == "India"

    checks.append({
        "check": "Country Eligibility",
        "passed": india_vendor,
        "message": (
            "India-specific verification rules apply."
            if india_vendor
            else "Manual review required for non-Indian vendors."
        )
    })

    # FINAL DECISION

    all_passed = all(
        check["passed"] for check in checks
    )

    status = "APPROVED" if all_passed else "PENDING"

    # RETURN RESULTS

    return {
        "status": status,
        "checks": checks,
        "total_checks": len(checks),
        "passed_checks": sum(
            check["passed"] for check in checks
        ),
        "failed_checks": sum(
            not check["passed"] for check in checks
        )
    }