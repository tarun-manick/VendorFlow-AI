import streamlit as st
import pandas as pd
import os

from database import (
    init_db,
    find_duplicate,
    save_vendor,
    get_all_vendors,
    start_workflow_run,
    update_workflow_stage,
    complete_workflow_run,
    fail_workflow_run,
    get_all_workflow_runs,
    get_workflow_run,
    get_vendor_by_tracking_id,
    get_vendor_updates
)

from verification import verify_vendor
from document_processing import process_vendor_documents
from risk_assessment import assess_vendor_risk
from external_verification import verify_vendor_externally
from chatbot import get_chatbot_response


# =========================================================
# 1. CONFIGURATION
# =========================================================

st.set_page_config(
    page_title="VendorFlow AI",
    page_icon="🏢",
    layout="wide",
    initial_sidebar_state="expanded"
)

init_db()


# =========================================================
# 2. CUSTOM UI STYLING
# =========================================================

st.markdown("""
<style>

    .block-container {
        max-width: 1450px;
        padding-top: 2rem;
        padding-bottom: 3rem;
    }

    [data-testid="stSidebar"] {
        background-color: #101B35;
    }

    [data-testid="stSidebar"] * {
        color: #F1F5F9;
    }

    [data-testid="stSidebar"] [data-testid="stRadio"] label {
        padding: 8px;
        border-radius: 8px;
    }

    [data-testid="stMetric"] {
        background: white;
        border: 1px solid #E5EAF2;
        padding: 18px;
        border-radius: 12px;
        box-shadow: 0 2px 8px rgba(15, 23, 42, 0.04);
    }

    [data-testid="stMetricLabel"] {
        color: #64748B;
        font-weight: 600;
    }

    [data-testid="stMetricValue"] {
        color: #172033;
        font-weight: 700;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid #E5EAF2;
        border-radius: 10px;
        overflow: hidden;
    }

    div[data-testid="stForm"] {
        background: white;
        border: 1px solid #E5EAF2;
        padding: 22px;
        border-radius: 14px;
    }

    div[data-testid="stChatMessage"] {
        border-radius: 12px;
    }

    .dashboard-subtitle {
        color: #64748B;
        font-size: 14px;
        margin-top: -12px;
    }

    .section-heading {
        color: #172033;
        font-weight: 700;
        font-size: 20px;
    }

    .small-muted {
        color: #64748B;
        font-size: 12px;
    }

</style>
""", unsafe_allow_html=True)


# =========================================================
# 3. SESSION STATE
# =========================================================

defaults = {
    "submission_result": None,
    "duplicate_review": None,
    "chat_history": [],
    "selected_workflow_run": None,
    "portal_vendor": None,
    "portal_tracking_id": ""
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# =========================================================
# 4. HELPER FUNCTIONS
# =========================================================

def get_vendor_action(check_name):

    actions = {
        "GSTIN Format":
            "Check that your GSTIN has 15 characters and follows the expected format.",

        "PAN Format":
            "Check that your PAN has 10 characters and follows the expected format.",

        "GSTIN-PAN Cross Verification":
            "Confirm that the PAN embedded in your GSTIN matches the PAN you entered.",

        "IFSC Format":
            "Check the IFSC entered against your bank branch information.",

        "Email Format":
            "Enter a valid business email address.",

        "Fuzzy Bank Account Name Matching":
            "Make sure the account holder name matches your registered business name.",

        "Document Availability":
            "Upload all required documents in PDF format.",

        "Country Eligibility":
            "Contact the onboarding team to confirm supported country requirements."
    }

    return actions.get(
        check_name,
        "Review the information entered and contact the onboarding team if you need help."
    )


def record_stage(run_id, name, status, details):

    update_workflow_stage(
        run_id,
        name,
        status,
        details
    )


def show_status_badge(status):

    colors = {
        "APPROVED": "success",
        "PENDING": "warning",
        "REJECTED": "danger",
        "COMPLETED": "success",
        "FAILED": "danger",
        "RUNNING": "info",
        "ERROR": "danger"
    }

    color = colors.get(status, "secondary")

    st.markdown(
        f":{color}[**{status}**]"
    )


def show_workflow_timeline(stages):

    if not stages:
        st.info("No stage history is available.")
        return

    for index, stage in enumerate(stages, start=1):

        status = stage.get("status", "UNKNOWN")

        icons = {
            "SUCCESS": "✅",
            "RUNNING": "🔄",
            "WARNING": "⚠️",
            "FAILED": "❌",
            "SKIPPED": "⏭️"
        }

        icon = icons.get(status, "ℹ️")

        with st.container(border=True):

            left, right = st.columns([4, 1])

            left.markdown(
                f"**{index}. {stage.get('stage_name', 'Stage')}**"
            )

            right.write(f"{icon} {status}")

            st.write(stage.get("details", ""))

            st.caption(
                f"Recorded: {stage.get('timestamp', 'N/A')}"
            )



def show_vendor_submission(result):

    st.markdown("## Submission outcome")

    st.markdown(
        """
        <div style="text-align:center; padding:18px 12px 8px;">
            <div style="font-size:64px; line-height:1.1; color:#16A34A;">✓</div>
            <div style="font-size:24px; font-weight:700; color:#172033;">
                Submission received
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    decision = result.get("decision_status", "FAILED")
    decision_styles = {
        "APPROVED": ("#15803D", "#DCFCE7"),
        "PENDING": ("#B45309", "#FEF3C7"),
        "FAILED": ("#B91C1C", "#FEE2E2")
    }
    decision_color, decision_background = decision_styles.get(
        decision, decision_styles["FAILED"]
    )

    st.markdown(
        f"""
        <div style="text-align:center; padding:22px; margin:12px 0 20px;
                    border-radius:14px; background:{decision_background};
                    border:1px solid {decision_color};">
            <div style="font-size:15px; font-weight:600; color:{decision_color};">
                FINAL PRELIMINARY DECISION
            </div>
            <div style="font-size:38px; font-weight:800; letter-spacing:1px;
                        color:{decision_color};">
                {decision}
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    if decision == "FAILED":
        st.error("The onboarding workflow could not be completed. Please contact the support team.")
    elif result.get("duplicate_found"):

        st.error(
            "Potential duplicate vendor detected. "
            "Your submission requires manual review."
        )

        duplicate_records = result.get("duplicate_records", [])

        if duplicate_records:

            st.markdown("### Existing vendor matches")

            submitted_gstin = "".join(
                str(result.get("submitted_gstin", "")).upper().split()
            )

            submitted_pan = "".join(
                str(result.get("submitted_pan", "")).upper().split()
            )

            for duplicate in duplicate_records:

                existing_gstin = "".join(
                    str(duplicate.get("gstin", "")).upper().split()
                )

                existing_pan = "".join(
                    str(duplicate.get("pan", "")).upper().split()
                )

                matching_fields = []

                if submitted_gstin and submitted_gstin == existing_gstin:
                    matching_fields.append("GSTIN")

                if submitted_pan and submitted_pan == existing_pan:
                    matching_fields.append("PAN")

                with st.container(border=True):

                    st.write(
                        f"**Existing company:** "
                        f"{duplicate.get('company', 'Unknown')}"
                    )

                    st.write(
                        f"**Vendor ID:** "
                        f"VF-{int(duplicate['vendor_id']):05d}"
                    )

                    st.write(
                        f"**Matched using:** "
                        f"{', '.join(matching_fields) if matching_fields else 'Identifier match'}"
                    )

                    st.write(
                        f"**Existing status:** "
                        f"{duplicate.get('status', 'N/A')}"
                    )

                    st.write(
                        f"**Submitted on:** "
                        f"{duplicate.get('submitted_at', 'N/A')}"
                    )

        else:

            st.warning(
                "A duplicate was detected, but the matching vendor details "
                "are unavailable."
            )

        st.info(
            "Please review the existing vendor record before proceeding "
            "with this submission."
        )

    elif result["decision_status"] == "APPROVED":

        st.success(
            "Your submission passed the configured preliminary checks."
        )

    else:

        st.warning(
            "Your submission requires attention before onboarding can proceed."
        )

    st.info(f"Workflow reference: {result['run_id']}")

    if result.get("vendor_id"):

        st.info(
            f"Vendor reference: VF-{result['vendor_id']:05d}"
        )

    st.markdown("### Information validation")

    for check in result.get("verification_checks", []):

        if check["passed"]:

            st.success(
                f"**{check['check']}** — Passed configured format check."
            )

        else:

            st.warning(
                f"**{check['check']}** — {get_vendor_action(check['check'])}"
            )

    st.markdown("### Document processing")

    for name, document in result.get("document_results", {}).items():

        if document.get("status") == "SUCCESS":

            st.success(
                f"{name}: Extraction successful "
                f"({document.get('method', 'PDF processing')})."
            )

            st.caption(
                f"Pages processed: {document.get('pages_processed', 'N/A')}"
            )

        else:

            st.warning(
                f"{name}: Extraction unsuccessful. Please check the PDF."
            )

    st.markdown("### External verification")

    external = result.get("external_result", {})

    gstin_result = external.get("gstin_verification", {})

    if gstin_result:

        st.info(
            "Simulated integration only. No live government database was contacted."
        )

        st.write("**Provider:**", gstin_result.get("provider", "N/A"))
        st.write("**Mode:**", gstin_result.get("mode", "N/A"))
        st.write("**Status:**", gstin_result.get("status", "N/A"))
        st.write("**Result:**", gstin_result.get("message", "N/A"))

    st.caption(
        "Passing preliminary checks does not independently prove "
        "that submitted information or documents are genuine."
    )

    st.markdown("### Need assistance?")
    with st.container(border=True):
        st.markdown("**VendorFlow support team**")
        st.write("Phone: +91 8523020116")
        st.write("Email: VendorFlowassist@gmail.com")


def get_run_risk_score(run, vendors_by_id):

    vendor_id = run.get("vendor_id")
    if vendor_id in vendors_by_id:
        score = vendors_by_id[vendor_id].get("risk_score")
        if score is not None:
            return score

    for stage in run.get("stages", []):
        if stage.get("stage_name") == "Risk Assessment":
            details = str(stage.get("details", ""))
            try:
                score_text = details.split("Score:", 1)[1].split("/100", 1)[0]
                return int(score_text.strip())
            except (IndexError, ValueError):
                return None

    return None


def make_run_dataframe(runs):

    rows = []

    for run in runs:

        rows.append({
            "Run ID": run["run_id"][:8],
            "Company": run.get("company"),
            "Execution": run.get("run_status"),
            "Decision": run.get("decision_status"),
            "Started": run.get("started_at"),
            "Duration (sec)": (
                round(run["duration_seconds"], 2)
                if run.get("duration_seconds") is not None
                else None
            )
        })

    return pd.DataFrame(rows)


# =========================================================
# 5. SIDEBAR
# =========================================================
st.markdown("""
<style>
[data-testid="stSidebar"] [data-testid="stImage"] {
    background-color: white;
    padding: 12px;
    border-radius: 12px;
    margin-bottom: 15px;
}
</style>
""", unsafe_allow_html=True)
with st.sidebar:

    st.image("vendorflow_logo.png", width=220)

    st.caption("INTELLIGENT VENDOR OPERATIONS")

    st.divider()

    page = st.radio(
        "WORKSPACE",
        [
            "Overview",
            "Vendor Portal",
            "Vendor Onboarding",
            "Workflow History",
            "AI Assistant",
            "Admin Dashboard"
        ],
        label_visibility="visible"
    )

    st.divider()

    st.markdown("**System information**")

if os.getenv("DATABASE_URL") or "DATABASE_URL" in st.secrets:
    st.caption("Database: Supabase PostgreSQL")
else:
    st.caption("Database: Local SQLite")

    st.caption("AI Model: Groq Cloud (GPT-OSS-20B)")
    st.caption("Verification: Demo integration")

    st.divider()

    st.caption(
        "Demonstration application. Admin pages are not protected "
        "by authentication. Use synthetic information."
    )


# =========================================================
# 6. OVERVIEW DASHBOARD
# =========================================================

if page == "Overview":

    vendors = get_all_vendors()
    runs = get_all_workflow_runs()

    total_vendors = len(vendors)
    total_runs = len(runs)

    approved = sum(
        1 for run in runs
        if run.get("decision_status") == "APPROVED"
    )

    pending = sum(
        1 for run in runs
        if run.get("decision_status") == "PENDING"
    )

    failed = sum(
        1 for run in runs
        if run.get("run_status") == "FAILED"
    )

    st.title("Operations Overview")

    st.markdown(
        '<p class="dashboard-subtitle">'
        'Monitor vendor onboarding, automated checks and workflow activity.'
        '</p>',
        unsafe_allow_html=True
    )

    st.divider()

    # KPI CARDS

    c1, c2, c3, c4 = st.columns(4)

    c1.metric(
        "Total Vendors",
        total_vendors,
        help="Total vendor records stored in the database."
    )

    c2.metric(
        "Workflow Runs",
        total_runs,
        help="Total onboarding executions recorded."
    )

    c3.metric(
        "Approved Runs",
        approved
    )

    c4.metric(
        "Pending Runs",
        pending
    )

    st.divider()

    # PERFORMANCE AND OUTCOMES

    left, right = st.columns([1.4, 1])

    with left:

        st.subheader("Workflow activity")

        if runs:

            recent = make_run_dataframe(runs[:7])

            st.dataframe(
                recent,
                width="stretch",
                hide_index=True
            )

        else:

            st.info(
                "No workflow executions yet. Start by registering a vendor."
            )

    with right:

        st.subheader("Decision distribution")

        if runs:

            decision_data = pd.DataFrame({
                "Decision": ["Approved", "Pending", "Failed"],
                "Runs": [
                    approved,
                    pending,
                    failed
                ]
            })

            st.bar_chart(
                decision_data.set_index("Decision")
            )

        else:

            st.info("Decision analytics will appear after submissions.")

    st.divider()

    # CAPABILITIES

    st.subheader("Platform capabilities")

    features = [
        ("📋", "Vendor registration", "Collect business and bank information."),
        ("📄", "Document intelligence", "PDF extraction and OCR processing."),
        ("🔍", "Validation engine", "GSTIN, PAN, IFSC and name checks."),
        ("♻️", "Duplicate detection", "Identify possible duplicate registrations."),
        ("🧠", "Risk assessment", "Rule-based screening and recommendations."),
        ("🤖", "AI-powered assistant", "Groq Cloud AI for intelligent vendor onboarding support.")
    ]

    feature_columns = st.columns(3)

    for index, feature in enumerate(features):

        with feature_columns[index % 3]:

            with st.container(border=True):

                st.markdown(f"### {feature[0]} {feature[1]}")

                st.caption(feature[2])

    st.divider()

    st.caption(
        "VendorFlow AI | Automated Vendor Onboarding Demonstration"
    )


# =========================================================
# 7. VENDOR PORTAL
# =========================================================

elif page == "Vendor Portal":

    st.title("Vendor Portal")
    st.markdown(
        '<p class="dashboard-subtitle">'
        'Track the progress of your own vendor onboarding application.'
        '</p>',
        unsafe_allow_html=True
    )

    st.info(
        "Demo access: enter your Vendor ID (for example, VF-00001). "
        "A Vendor ID alone is not secure authentication. Do not use this "
        "demo portal for confidential or real vendor information."
    )

    with st.form("vendor_tracking_form"):
        tracking_id = st.text_input(
            "Vendor ID",
            placeholder="Example: VF-00001"
        )
        lookup_submitted = st.form_submit_button(
            "Track my application",
            width="stretch"
        )

    if lookup_submitted:
        vendor_record = get_vendor_by_tracking_id(tracking_id)
        st.session_state["portal_vendor"] = vendor_record
        st.session_state["portal_tracking_id"] = tracking_id.strip()

    vendor_record = st.session_state.get("portal_vendor")

    if st.session_state.get("portal_tracking_id") and not vendor_record:
        st.error("No vendor application was found for that ID. Please check it and try again.")

    if vendor_record:
        vendor_id = vendor_record["vendor_id"]
        updates = get_vendor_updates(vendor_id)
        latest_update = updates[0] if updates else None

        st.divider()
        st.subheader("Your application")

        c1, c2, c3 = st.columns(3)
        c1.metric("Vendor ID", f"VF-{vendor_id:05d}")
        c2.metric("Company", vendor_record.get("company") or "Not provided")
        c3.metric("Submitted", vendor_record.get("submitted_at") or "N/A")

        st.markdown("### Application status")
        application_status = (
            latest_update.get("decision_status")
            if latest_update
            else vendor_record.get("status", "PENDING")
        )
        if application_status == "APPROVED":
            st.success("Preliminary checks passed. Final human review may still be required.")
        elif application_status in ("PENDING", "PROCESSING"):
            st.warning("Your application is pending review or requires attention.")
        elif application_status in ("ERROR", "REJECTED"):
            st.error("Your application needs attention. Please contact the onboarding team.")
        else:
            st.info(f"Current status: {application_status}")

        st.caption(
            "This is the recorded preliminary workflow outcome, not a guarantee "
            "of final vendor approval."
        )

        st.markdown("### Verification progress")
        if latest_update and latest_update.get("stages"):
            stages = latest_update["stages"]
            completed_stages = sum(
                1 for stage in stages
                if stage.get("status") in ("SUCCESS", "WARNING", "SKIPPED")
            )
            st.progress(completed_stages / max(len(stages), 1))
            st.caption(f"{completed_stages} of {len(stages)} recorded workflow stages completed.")
            show_workflow_timeline(stages)
        else:
            st.info("No workflow stage history is linked to this vendor record yet.")

        st.markdown("### Recent application updates")
        if updates:
            for update in updates:
                with st.container(border=True):
                    st.write(f"**Workflow started:** {update.get('started_at', 'N/A')}")
                    st.write(f"**Outcome:** {update.get('decision_status', 'PROCESSING')}")
                    st.write(update.get("decision_reason") or "No additional update is available.")
        else:
            st.info("No additional application updates are available yet.")

        st.caption(
            "For privacy, this portal does not display internal risk scores, "
            "PAN, GSTIN, bank details or other vendors' information."
        )


# =========================================================
# 8. VENDOR ONBOARDING
# =========================================================

elif page == "Vendor Onboarding":

    st.title("Vendor Onboarding")

    st.markdown(
        '<p class="dashboard-subtitle">'
        'Register a vendor and monitor each automated processing stage.'
        '</p>',
        unsafe_allow_html=True
    )

    st.divider()

    with st.form("vendor_registration_form"):

        st.subheader("01 — Business information")

        company = st.text_input("Company / Business Name")

        email = st.text_input("Business Email")

        country = st.selectbox(
            "Country",
            ["India", "Other"]
        )

        col1, col2 = st.columns(2)

        with col1:
            gstin = st.text_input("GSTIN")

        with col2:
            pan = st.text_input("PAN")

        st.divider()

        st.subheader("02 — Bank information")

        account_holder = st.text_input(
            "Bank Account Holder Name"
        )

        col1, col2 = st.columns(2)

        with col1:

            account_number = st.text_input(
                "Bank Account Number",
                type="password"
            )

        with col2:

            ifsc = st.text_input("IFSC Code")

        st.caption(
            "The account number is collected for this demo form "
            "but is not saved in the database."
        )

        st.divider()

        st.subheader("03 — Supporting documents")

        col1, col2, col3 = st.columns(3)

        with col1:

            pan_document = st.file_uploader(
                "PAN Document",
                type=["pdf"],
                key="pan_document"
            )

        with col2:

            gst_document = st.file_uploader(
                "GST Certificate",
                type=["pdf"],
                key="gst_document"
            )

        with col3:

            bank_document = st.file_uploader(
                "Bank Proof",
                type=["pdf"],
                key="bank_document"
            )

        st.divider()

        submitted = st.form_submit_button(
            "🚀 Start Vendor Onboarding",
            width="stretch"
        )

    if submitted:

        st.session_state.submission_result = None
        st.session_state.duplicate_review = None

        required = {
            "Company Name": company,
            "Business Email": email,
            "GSTIN": gstin,
            "PAN": pan,
            "Account Holder": account_holder,
            "Account Number": account_number,
            "IFSC": ifsc
        }

        missing = [
            name for name, value in required.items()
            if not value.strip()
        ]

        if missing:

            st.error(
                "Please complete: " + ", ".join(missing)
            )

        elif not all([
            pan_document,
            gst_document,
            bank_document
        ]):

            st.error("Please upload all three required PDF documents.")

        else:

            vendor_data = {
                "Company": company.strip(),
                "Email": email.strip(),
                "Country": country,
                "GSTIN": gstin.strip(),
                "PAN": pan.strip(),
                "Account Holder": account_holder.strip(),
                "IFSC": ifsc.strip(),
                "Documents": [
                    pan_document,
                    gst_document,
                    bank_document
                ]
            }

            document_files = {
                "PAN Document": pan_document,
                "GST Certificate": gst_document,
                "Bank Proof": bank_document
            }

            run_id = start_workflow_run(
                vendor_data["Company"]
            )

            st.divider()

            st.subheader("Live workflow execution")

            st.code(run_id)

            workflow_status = st.status(
                "Processing vendor submission...",
                expanded=True
            )

            try:

                with workflow_status:

                    # STAGE 1

                    st.write("1. Receiving vendor submission...")

                    record_stage(
                        run_id,
                        "Submission Received",
                        "SUCCESS",
                        "Vendor information and supporting documents received."
                    )

                    st.write("✅ Submission received")

                    # STAGE 2

                    st.write("2. Processing documents...")

                    document_results = process_vendor_documents(
                        document_files
                    )

                    document_success = all(
                        result.get("status") == "SUCCESS"
                        for result in document_results.values()
                    )

                    document_details = ", ".join(
                        f"{name}: {result.get('status', 'UNKNOWN')}"
                        for name, result in document_results.items()
                    )

                    record_stage(
                        run_id,
                        "Document Processing",
                        "SUCCESS" if document_success else "WARNING",
                        document_details
                    )

                    st.write(
                        "✅ Document processing completed"
                        if document_success
                        else "⚠️ Some documents need attention"
                    )

                    # STAGE 3

                    st.write("3. Validating vendor information...")

                    verification_result = verify_vendor(
                        vendor_data
                    )

                    passed = verification_result.get(
                        "passed_checks", 0
                    )

                    total = verification_result.get(
                        "total_checks", 0
                    )

                    record_stage(
                        run_id,
                        "Information Validation",
                        "SUCCESS"
                        if verification_result["status"] == "APPROVED"
                        else "WARNING",
                        f"{passed} of {total} configured checks passed."
                    )

                    st.write("✅ Information validation completed")

                    # STAGE 4

                    st.write("4. Checking duplicate registrations...")

                    duplicate_records = find_duplicate(
                        vendor_data["GSTIN"],
                        vendor_data["PAN"]
                    )

                    duplicate_found = bool(duplicate_records)

                    if duplicate_found:

                        duplicate_details = []

                        for duplicate in duplicate_records:

                            existing_gstin = "".join(
                                str(duplicate.get("gstin", "")).upper().split()
                            )

                            existing_pan = "".join(
                                str(duplicate.get("pan", "")).upper().split()
                            )

                            matching_fields = []

                            if (
                                vendor_data["GSTIN"].upper().strip()
                                == existing_gstin
                            ):
                                matching_fields.append("GSTIN")

                            if (
                                vendor_data["PAN"].upper().strip()
                                == existing_pan
                            ):
                                matching_fields.append("PAN")

                            duplicate_details.append(
                                f"VF-{int(duplicate['vendor_id']):05d} - "
                                f"{duplicate.get('company', 'Unknown')} "
                                f"(Matched: {', '.join(matching_fields)})"
                            )

                        duplicate_stage_details = (
                            "Possible duplicate vendor(s) found: "
                            + "; ".join(duplicate_details)
                        )

                    else:

                        duplicate_stage_details = (
                            "No matching GSTIN or PAN found."
                        )

                    record_stage(
                        run_id,
                        "Duplicate Detection",
                        "WARNING" if duplicate_found else "SUCCESS",
                        duplicate_stage_details
                    )

                    st.write(
                        "⚠️ Possible duplicate found"
                        if duplicate_found
                        else "✅ No duplicate found"
                    )

                    # STAGE 5

                    st.write("5. Running external verification demo...")

                    external_result = verify_vendor_externally(
                        vendor_data
                    )

                    record_stage(
                        run_id,
                        "External Verification",
                        "SUCCESS",
                        "Simulated external verification completed. "
                        "No live government database was contacted."
                    )

                    st.write("✅ Demo external verification completed")

                    # STAGE 6

                    st.write("6. Calculating screening assessment...")

                    risk_assessment = assess_vendor_risk(
                        verification_result,
                        document_results,
                        duplicate_found=duplicate_found
                    )

                    record_stage(
                        run_id,
                        "Risk Assessment",
                        "SUCCESS",
                        (
                            f"Score: {risk_assessment['risk_score']}/100. "
                            f"Category: {risk_assessment['risk_category']}."
                        )
                    )

                    st.write("✅ Screening assessment completed")

                    # STAGE 7

                    st.write("7. Generating preliminary decision...")

                    if duplicate_found:

                        decision_status = "PENDING"

                        decision_reason = (
                            "Possible duplicate registration. "
                            "Manual review is required."
                        )

                    elif (
                        verification_result["status"] == "APPROVED"
                        and document_success
                    ):

                        decision_status = "APPROVED"

                        decision_reason = (
                            "Configured validation checks passed and "
                            "document extraction completed successfully. "
                            "Final human review is still required."
                        )

                    else:

                        decision_status = "PENDING"

                        decision_reason = (
                            "One or more validation or document processing "
                            "checks require attention."
                        )

                    record_stage(
                        run_id,
                        "Final Decision",
                        "SUCCESS",
                        f"{decision_status}: {decision_reason}"
                    )

                    st.write(
                        f"✅ Preliminary outcome: {decision_status}"
                    )

                    # SAVE VENDOR

                    vendor_id = None

                    if not duplicate_found:

                        vendor_id = save_vendor(
                            vendor_data,
                            verification_result["status"],
                            risk_assessment
                        )

                    # COMPLETE RUN

                    complete_workflow_run(
                        run_id,
                        decision_status,
                        decision_reason,
                        vendor_id
                    )

                    workflow_status.update(
                        label="Workflow execution completed",
                        state="complete",
                        expanded=True
                    )

                st.session_state.submission_result = {
                    "run_id": run_id,
                    "verification_status": verification_result["status"],
                    "decision_status": decision_status,
                    "verification_checks": verification_result["checks"],
                    "document_results": document_results,
                    "duplicate_found": duplicate_found,
                    "duplicate_records": duplicate_records,
                    "submitted_gstin": vendor_data["GSTIN"],
                    "submitted_pan": vendor_data["PAN"],
                    "vendor_id": vendor_id,
                    "external_result": external_result
                }

                if duplicate_found:

                    st.session_state.duplicate_review = {
                        "company": company.strip(),
                        "risk_assessment": risk_assessment,
                        "duplicate_records": duplicate_records
                    }

                st.success(
                    "Workflow completed and saved successfully."
                )

            except Exception as error:

                fail_workflow_run(
                    run_id,
                    str(error)
                )

                workflow_status.update(
                    label="Workflow execution failed",
                    state="error",
                    expanded=True
                )

                st.session_state.submission_result = {
                    "run_id": run_id,
                    "decision_status": "FAILED",
                    "duplicate_found": False,
                    "duplicate_records": [],
                    "verification_checks": [],
                    "document_results": {},
                    "external_result": {},
                    "vendor_id": None
                }

                st.error(
                    "Workflow execution failed. The error was recorded."
                )

                st.exception(error)

    if st.session_state.submission_result:

        st.markdown('<div id="vendorflow-submission-result"></div>', unsafe_allow_html=True)
        st.components.v1.html(
            """
            <script>
                const target = window.parent.document.getElementById(
                    "vendorflow-submission-result"
                );
                if (target) {
                    target.scrollIntoView({behavior: "smooth", block: "start"});
                }
            </script>
            """,
            height=0
        )

        st.divider()

        show_vendor_submission(
            st.session_state.submission_result
        )


# =========================================================
# 8. WORKFLOW HISTORY
# =========================================================

elif page == "Workflow History":

    st.title("Workflow History")

    st.markdown(
        '<p class="dashboard-subtitle">'
        'Search, filter and inspect previous onboarding executions.'
        '</p>',
        unsafe_allow_html=True
    )

    runs = get_all_workflow_runs()

    if not runs:

        st.info("No workflow executions have been recorded yet.")

    else:

        col1, col2 = st.columns(2)

        with col1:

            statuses = sorted({
                run.get("decision_status", "UNKNOWN")
                for run in runs
            })

            selected_status = st.selectbox(
                "Filter by decision",
                ["All"] + statuses
            )

        with col2:

            search_company = st.text_input(
                "Search company"
            )

        filtered_runs = runs

        if selected_status != "All":

            filtered_runs = [
                run for run in filtered_runs
                if run.get("decision_status") == selected_status
            ]

        if search_company:

            filtered_runs = [
                run for run in filtered_runs
                if search_company.lower()
                in (run.get("company") or "").lower()
            ]

        st.subheader("Execution records")

        if filtered_runs:

            st.dataframe(
                make_run_dataframe(filtered_runs),
                width="stretch",
                hide_index=True
            )

            st.divider()

            st.subheader("Execution details")

            options = {
                (
                    f"{run['run_id'][:8]} | "
                    f"{run.get('company')} | "
                    f"{run.get('decision_status')}"
                ): run["run_id"]
                for run in filtered_runs
            }

            selected_label = st.selectbox(
                "Select a workflow run",
                list(options.keys())
            )

            selected_run = get_workflow_run(
                options[selected_label]
            )

            if selected_run:

                a, b, c = st.columns(3)

                a.metric(
                    "Execution",
                    selected_run.get("run_status")
                )

                b.metric(
                    "Decision",
                    selected_run.get("decision_status")
                )

                duration = selected_run.get("duration_seconds")

                c.metric(
                    "Duration",
                    f"{duration:.2f}s"
                    if duration is not None
                    else "N/A"
                )

                st.write("**Full Run ID:**", selected_run["run_id"])
                st.write("**Company:**", selected_run.get("company"))
                st.write("**Started:**", selected_run.get("started_at"))
                st.write("**Completed:**", selected_run.get("completed_at"))
                st.write(
                    "**Decision reason:**",
                    selected_run.get("decision_reason")
                )

                st.divider()

                st.subheader("Recorded stage timeline")

                show_workflow_timeline(
                    selected_run.get("stages", [])
                )

        else:

            st.info("No runs match your filters.")


# =========================================================
# 9. AI ASSISTANT
# =========================================================



elif page == "AI Assistant":

    st.title("VendorFlow AI Assistant")

    st.markdown(
        '<p class="dashboard-subtitle">'
        'Meet FlowBot, your intelligent vendor onboarding companion.'
        '</p>',
        unsafe_allow_html=True
    )

    # ---------------------------------
    # CHAT AND ANIMATION STYLING
    # ---------------------------------

    st.markdown("""
    <style>
    [data-testid="stChatMessage"] {
        border-radius: 16px;
        padding: 14px;
        margin-bottom: 12px;
        border: 1px solid #E2E8F0;
    }

    [data-testid="stChatMessage"]:has(
        [data-testid="chatAvatarIcon-user"]
    ) {
        background: #EAF2FF;
        border-color: #BFDBFE;
    }

    [data-testid="stChatMessage"]:has(
        [data-testid="chatAvatarIcon-assistant"]
    ) {
        background: #FFFFFF;
        border-color: #E2E8F0;
    }

    .quick-question-title {
        color: #334155;
        font-size: 15px;
        font-weight: 600;
        margin-bottom: 10px;
    }

    div.stButton > button {
        border-radius: 12px;
        border: 1px solid #BFDBFE;
        background: white;
        color: #1D4ED8;
        min-height: 48px;
        font-size: 13px;
    }

    div.stButton > button:hover {
        background: #EFF6FF;
        border-color: #2563EB;
        color: #1D4ED8;
    }

    .flowbot-wrapper {
        display: flex;
        justify-content: center;
        padding: 25px 10px 10px;
    }

    .flowbot {
        position: relative;
        width: 145px;
        height: 145px;
        background: linear-gradient(145deg, #60A5FA, #2563EB);
        border-radius: 42px;
        box-shadow: 0 12px 28px rgba(37, 99, 235, 0.25);
        display: flex;
        flex-direction: column;
        align-items: center;
        justify-content: center;
        animation: floatBot 2.5s ease-in-out infinite;
    }

    .antenna {
        position: absolute;
        top: -22px;
        left: 68px;
        width: 8px;
        height: 25px;
        background: #2563EB;
        border-radius: 10px;
    }

    .antenna::after {
        content: "";
        position: absolute;
        top: -9px;
        left: -4px;
        width: 16px;
        height: 16px;
        background: #FBBF24;
        border-radius: 50%;
        animation: glow 1.5s infinite alternate;
    }

    .eyes {
        display: flex;
        gap: 27px;
        margin-top: 10px;
    }

    .eye {
        width: 17px;
        height: 23px;
        background: white;
        border-radius: 50%;
        animation: blink 4s infinite;
    }

    .mouth {
        width: 28px;
        height: 12px;
        border-bottom: 4px solid white;
        border-radius: 50%;
        margin-top: 12px;
    }

    .bot-label {
        text-align: center;
        color: #2563EB;
        font-weight: 700;
        font-size: 18px;
        margin-top: 18px;
    }

    .bot-subtitle {
        text-align: center;
        color: #64748B;
        font-size: 13px;
        margin-top: 3px;
    }

    @keyframes floatBot {
        0%, 100% { transform: translateY(0); }
        50% { transform: translateY(-10px); }
    }

    @keyframes blink {
        0%, 45%, 48%, 100% { transform: scaleY(1); }
        46%, 47% { transform: scaleY(0.1); }
    }

    @keyframes glow {
        from { opacity: 0.5; }
        to { opacity: 1; }
    }
    </style>

    <div class="flowbot-wrapper">
        <div class="flowbot">
            <div class="antenna"></div>
            <div class="eyes">
                <div class="eye"></div>
                <div class="eye"></div>
            </div>
            <div class="mouth"></div>
        </div>
    </div>

    <div class="bot-label">Hi! I'm FlowBot 👋</div>
    <div class="bot-subtitle">
        Your friendly vendor onboarding assistant
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    st.success("Powered by Groq Cloud AI")

    st.caption(
       "VendorFlow AI uses a hosted language model "
    "to answer vendor onboarding questions."
    )

    st.divider()

    # ---------------------------------
    # SUGGESTED QUESTIONS
    # ---------------------------------

    st.markdown(
        '<div class="quick-question-title">'
        '✨ Try asking FlowBot'
        '</div>',
        unsafe_allow_html=True
    )

    col1, col2, col3 = st.columns(3)

    selected_question = None

    with col1:
        if st.button(
            "📄 Required documents",
            key="quick_documents",
            width="stretch"
        ):
            selected_question = (
                "What documents are required for vendor onboarding?"
            )

    with col2:
        if st.button(
            "🔍 GSTIN verification",
            key="quick_gstin",
            width="stretch"
        ):
            selected_question = (
                "How does GSTIN verification work?"
            )

    with col3:
        if st.button(
            "⚠️ Risk assessment",
            key="quick_risk",
            width="stretch"
        ):
            selected_question = (
                "Why might a vendor receive a high risk score?"
            )

    st.divider()

    # ---------------------------------
    # WELCOME MESSAGE AND CHAT HISTORY
    # ---------------------------------

    if not st.session_state.chat_history:

        with st.chat_message("assistant", avatar="🤖"):

            st.markdown("""
            **Hey there! I'm FlowBot 👋**

            I'm here to make vendor onboarding easier.

            You can ask me about:

            - Vendor registration
            - Required documents
            - GSTIN and PAN verification
            - Bank detail checks
            - Vendor risk assessment

            How can I help you today? 💙
            """)

    for message in st.session_state.chat_history:

        avatar = (
            "🧑" if message["role"] == "user"
            else "🤖"
        )

        with st.chat_message(
            message["role"],
            avatar=avatar
        ):
            st.write(message["content"])

    # ---------------------------------
    # CHAT INPUT
    # ---------------------------------

    question = st.chat_input(
        "Ask FlowBot about vendor onboarding..."
    )

    if selected_question:
        question = selected_question

    if question:

        with st.chat_message("user", avatar="🧑"):
            st.write(question)

        with st.chat_message("assistant", avatar="🤖"):

            with st.spinner("🤖 FlowBot is thinking..."):

                response = get_chatbot_response(
                    question,
                    st.session_state.chat_history
                )

            st.write(response)

        st.session_state.chat_history.append({
            "role": "user",
            "content": question
        })

        st.session_state.chat_history.append({
            "role": "assistant",
            "content": response
        })

    # ---------------------------------
    # CLEAR CONVERSATION
    # ---------------------------------

    if st.button("🗑️ Clear conversation"):

        st.session_state.chat_history = []

        st.rerun()



# =========================================================
# 10. ADMIN DASHBOARD
# =========================================================

elif page == "Admin Dashboard":

    st.title("Admin Operations Dashboard")

    st.markdown(
        '<p class="dashboard-subtitle">'
        'Monitor vendor records, screening assessments and execution performance.'
        '</p>',
        unsafe_allow_html=True
    )

    st.warning(
        "Demonstration admin interface. Authentication is not implemented. "
        "Do not use real sensitive vendor data."
    )

    vendors = get_all_vendors()
    runs = get_all_workflow_runs()

    total_runs = len(runs)

    approved = sum(
        1 for run in runs
        if run.get("decision_status") == "APPROVED"
    )

    pending = sum(
        1 for run in runs
        if run.get("decision_status") == "PENDING"
    )

    failed = sum(
        1 for run in runs
        if run.get("run_status") == "FAILED"
    )

    st.subheader("Workflow performance")

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Runs", total_runs)
    c2.metric("Approved", approved)
    c3.metric("Pending", pending)
    c4.metric("Failed", failed)

    durations = [
        run["duration_seconds"]
        for run in runs
        if run.get("duration_seconds") is not None
        and run.get("run_status") == "COMPLETED"
    ]

    if durations:

        st.metric(
            "Average processing duration",
            f"{sum(durations) / len(durations):.2f} seconds"
        )

    st.divider()

    st.subheader("Decision analytics")

    if runs:

        counts = {}

        for run in runs:

            decision = run.get(
                "decision_status",
                "UNKNOWN"
            )

            counts[decision] = counts.get(decision, 0) + 1

        chart_data = pd.DataFrame({
            "Decision": list(counts.keys()),
            "Runs": list(counts.values())
        })

        st.bar_chart(
            chart_data.set_index("Decision")
        )

    else:

        st.info("Analytics will appear after workflow executions.")

    st.divider()

    st.subheader("Vendor decision queue")
    st.caption(
        "Review workflow submissions by decision, risk score, and submission time. "
        "Duplicate submissions are included even when no new vendor record was created."
    )

    if runs:
        vendors_by_id = {
            vendor.get("vendor_id"): vendor
            for vendor in vendors
            if vendor.get("vendor_id") is not None
        }

        decision_values = sorted({
            run.get("decision_status", "UNKNOWN")
            for run in runs
        })
        queue_filter_col, queue_sort_col = st.columns(2)

        with queue_filter_col:
            queue_decision = st.selectbox(
                "Filter by decision",
                ["PENDING", "All"] + [
                    value for value in decision_values
                    if value not in ("PENDING", "All")
                ],
                key="admin_queue_decision_filter"
            )

        with queue_sort_col:
            queue_sort = st.selectbox(
                "Sort submissions by",
                [
                    "Risk score: highest first",
                    "Risk score: lowest first",
                    "Submission time: newest first",
                    "Submission time: oldest first"
                ],
                key="admin_queue_sort"
            )

        queue_runs = [
            run for run in runs
            if queue_decision == "All"
            or run.get("decision_status") == queue_decision
        ]

        for run in queue_runs:
            run["_queue_risk_score"] = get_run_risk_score(run, vendors_by_id)

        if queue_sort == "Risk score: highest first":
            queue_runs.sort(
                key=lambda item: (
                    item.get("_queue_risk_score") is not None,
                    item.get("_queue_risk_score") if item.get("_queue_risk_score") is not None else -1
                ),
                reverse=True
            )
        elif queue_sort == "Risk score: lowest first":
            queue_runs.sort(
                key=lambda item: (
                    item.get("_queue_risk_score") is not None,
                    -(item.get("_queue_risk_score") if item.get("_queue_risk_score") is not None else 0)
                ),
                reverse=True
            )
        elif queue_sort == "Submission time: oldest first":
            queue_runs.sort(key=lambda item: item.get("started_at") or "")
        else:
            queue_runs.sort(
                key=lambda item: item.get("started_at") or "",
                reverse=True
            )

        if queue_runs:
            queue_rows = []
            for run in queue_runs:
                linked_vendor = vendors_by_id.get(run.get("vendor_id"), {})
                score = run.get("_queue_risk_score")
                queue_rows.append({
                    "Workflow ID": str(run.get("run_id", ""))[:8],
                    "Vendor ID": (
                        f"VF-{int(run['vendor_id']):05d}"
                        if run.get("vendor_id") is not None
                        else "Not assigned (review)"
                    ),
                    "Company": run.get("company") or "Unknown",
                    "Decision": run.get("decision_status") or "UNKNOWN",
                    "Risk Score": f"{score}/100" if score is not None else "N/A",
                    "Risk Category": linked_vendor.get("risk_category", "See workflow stages"),
                    "Submitted": run.get("started_at") or "N/A",
                    "Decision Reason": run.get("decision_reason") or ""
                })

            st.dataframe(
                pd.DataFrame(queue_rows),
                width="stretch",
                hide_index=True
            )
        else:
            st.info("No workflow submissions match this decision filter.")
    else:
        st.info("No workflow submissions are available for the decision queue.")

    st.divider()

    st.subheader("Vendor records")

    if not vendors:

        st.info("No vendor records have been saved yet.")

    else:

        vendor_rows = []

        for vendor in vendors:

            vendor_rows.append({
                "Vendor ID": vendor.get("vendor_id"),
                "Company": vendor.get("company"),
                "Email": vendor.get("email"),
                "Country": vendor.get("country"),
                "Status": vendor.get("status"),
                "Risk Score": vendor.get("risk_score"),
                "Risk Category": vendor.get("risk_category"),
                "Submitted": vendor.get("submitted_at")
            })

        st.dataframe(
            pd.DataFrame(vendor_rows),
            width="stretch",
            hide_index=True
        )

        st.divider()

        st.subheader("Individual vendor review")

        vendor_options = {
            (
                f"VF-{vendor['vendor_id']:05d} — "
                f"{vendor.get('company', 'Unknown')}"
            ): vendor
            for vendor in vendors
        }

        selected_label = st.selectbox(
            "Choose a vendor",
            list(vendor_options.keys())
        )

        vendor = vendor_options[selected_label]

        col1, col2 = st.columns(2)

        with col1:

            st.markdown("**Business information**")

            st.write("Company:", vendor.get("company"))
            st.write("Email:", vendor.get("email"))
            st.write("Country:", vendor.get("country"))
            st.write("GSTIN:", vendor.get("gstin"))

        with col2:

            st.markdown("**Bank information**")

            st.write("PAN:", vendor.get("pan"))
            st.write("Account holder:", vendor.get("account_holder"))
            st.write("IFSC:", vendor.get("ifsc"))
            st.write("Status:", vendor.get("status"))

        st.divider()

        st.subheader("Internal screening assessment")

        risk_score = int(vendor.get("risk_score") or 0)

        risk_category = vendor.get(
            "risk_category",
            "NOT ASSESSED"
        )

        r1, r2 = st.columns(2)

        r1.metric(
            "Screening score",
            f"{risk_score}/100"
        )

        r2.metric(
            "Risk category",
            risk_category
        )

        st.progress(
            min(max(risk_score, 0), 100) / 100
        )

        findings = vendor.get("risk_findings", [])

        if findings:

            for finding in findings:

                st.warning(
                    f"**{finding.get('issue', 'Issue')}** — "
                    f"{finding.get('description', '')}"
                )

        elif risk_category == "NOT ASSESSED":

            st.info(
                "This older vendor record has no stored screening assessment."
            )

        else:

            st.success(
                "No issues were detected by configured screening checks."
            )

        st.markdown("**Uploaded documents**")

        for document in vendor.get("documents", []):
            st.write(f"- {document}")

    st.divider()

    st.subheader("Execution overview")

    if runs:

        st.dataframe(
            make_run_dataframe(runs),
            width="stretch",
            hide_index=True
        )

        st.caption(
            "Visit Workflow History to inspect the full stage-by-stage timeline."
        )

    else:

        st.info("No execution records available yet.")


# =========================================================
# END OF APPLICATION
# =========================================================