
"""
VendorFlow AI - External Verification Demo

Simulates responses from a fictional external verification provider.

IMPORTANT:
- No real government database is accessed.
- No real GSTIN or PAN verification takes place.
- All demo records are synthetic.
- Results must never be treated as actual verification.
"""


# ==================================================
# FICTIONAL DEMO REGISTRY
# ==================================================

DEMO_VENDOR_REGISTRY = {

    # Scenario 1: Successful demo match
    "27ABCDE1234F1Z5": {
        "pan": "ABCDE1234F",
        "demo_status": "MATCH",
        "demo_company": "Apex Technologies Private Limited"
    },

    # Scenario 2: Another successful demo match
    "29PQRSX5678L1Z2": {
        "pan": "PQRSX5678L",
        "demo_status": "MATCH",
        "demo_company": "BlueSky Solutions Private Limited"
    },

    # Scenario 3: GSTIN exists, but entered PAN will not match
    "36LMNOP9012Q1Z8": {
        "pan": "LMNOP9012Q",
        "demo_status": "MATCH",
        "demo_company": "GreenField Enterprises"
    }

}


# ==================================================
# NORMALIZE IDENTIFIERS
# ==================================================

def normalize_identifier(value):

    """Remove spaces and convert an identifier to uppercase."""

    if not value:
        return ""

    return "".join(str(value).split()).upper()


# ==================================================
# SIMULATE GSTIN VERIFICATION
# ==================================================

def simulate_gstin_verification(gstin, pan):

    """
    Simulate an external GSTIN verification response.

    Checks the submitted identifiers against fictional
    records in DEMO_VENDOR_REGISTRY.
    """

    normalized_gstin = normalize_identifier(gstin)
    normalized_pan = normalize_identifier(pan)

    demo_record = DEMO_VENDOR_REGISTRY.get(normalized_gstin)

    # ----------------------------------------------
    # CASE 1: GSTIN NOT FOUND
    # ----------------------------------------------

    if demo_record is None:

        return {
            "provider": "VendorFlow Demo Provider",
            "mode": "SIMULATED",
            "status": "NOT_FOUND_IN_DEMO_DATA",
            "verified": False,
            "demo_company": None,
            "message": (
                "The submitted GSTIN was not found in the "
                "fictional demo registry. No live external "
                "verification was performed."
            )
        }

    # ----------------------------------------------
    # CASE 2: GSTIN FOUND, PAN MATCHES
    # ----------------------------------------------

    if demo_record["pan"] == normalized_pan:

        return {
            "provider": "VendorFlow Demo Provider",
            "mode": "SIMULATED",
            "status": "DEMO_MATCH",
            "verified": False,
            "demo_company": demo_record["demo_company"],
            "message": (
                "The submitted GSTIN and PAN match a fictional "
                "demo record. This is a simulated result, "
                "not a real verification."
            )
        }

    # ----------------------------------------------
    # CASE 3: GSTIN FOUND, PAN DOES NOT MATCH
    # ----------------------------------------------

    return {
        "provider": "VendorFlow Demo Provider",
        "mode": "SIMULATED",
        "status": "DEMO_MISMATCH",
        "verified": False,
        "demo_company": None,
        "message": (
            "The GSTIN was found in the fictional demo registry, "
            "but the submitted PAN does not match its demo record. "
            "This is a simulated result, not a real verification."
        )
    }


# ==================================================
# MAIN EXTERNAL VERIFICATION FUNCTION
# ==================================================

def verify_vendor_externally(vendor):

    """
    Main external verification interface.

    A future authorized API integration can replace the
    simulated provider while keeping this output structure.
    """

    gstin = vendor.get("GSTIN", "")
    pan = vendor.get("PAN", "")

    gstin_result = simulate_gstin_verification(
        gstin,
        pan
    )

    return {
        "integration_status": "DEMO_ONLY",
        "live_verification": False,
        "gstin_verification": gstin_result,
        "overall_message": (
            "Demo verification completed. No live external "
            "service or government database was contacted."
        )
    }

