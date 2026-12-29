import io
import shutil

import pymupdf
import pytesseract

from PIL import Image


# ==========================================
# 1. CONFIGURE TESSERACT
# ==========================================

# Try to locate Tesseract automatically.
tesseract_path = shutil.which("tesseract")

# Common Windows installation location.
if not tesseract_path:
    tesseract_path = (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    )

pytesseract.pytesseract.tesseract_cmd = tesseract_path


# ==========================================
# 2. EXTRACT TEXT FROM A PDF
# ==========================================

def extract_pdf_text(uploaded_file):

    result = {
        "filename": uploaded_file.name,
        "status": "FAILED",
        "method": [],
        "text": "",
        "pages_processed": 0,
        "error": None
    }

    try:

        # Read the uploaded PDF directly from memory.
        pdf_bytes = uploaded_file.getvalue()

        if not pdf_bytes:
            raise ValueError("The uploaded PDF is empty.")

        # Open the PDF using PyMuPDF.
        pdf_document = pymupdf.open(
            stream=pdf_bytes,
            filetype="pdf"
        )

        if pdf_document.is_encrypted:
            raise ValueError(
                "This PDF is encrypted or password-protected."
            )

        if len(pdf_document) == 0:
            raise ValueError("The PDF contains no pages.")

        extracted_pages = []

        # Process a maximum of 10 pages for this project.
        total_pages = min(len(pdf_document), 10)

        for page_number in range(total_pages):

            page = pdf_document[page_number]

            # First try ordinary text extraction.
            page_text = page.get_text("text").strip()

            if len(page_text) >= 30:

                extracted_pages.append(page_text)

                if "TEXT EXTRACTION" not in result["method"]:
                    result["method"].append("TEXT EXTRACTION")

            else:

                # If the page has little or no embedded text,
                # render it as an image and use OCR.

                pixmap = page.get_pixmap(
                    matrix=pymupdf.Matrix(2, 2),
                    alpha=False
                )

                image_bytes = pixmap.tobytes("png")

                image = Image.open(
                    io.BytesIO(image_bytes)
                )

                try:

                    ocr_text = pytesseract.image_to_string(
                        image,
                        lang="eng"
                    ).strip()

                    extracted_pages.append(ocr_text)

                    if "OCR" not in result["method"]:
                        result["method"].append("OCR")

                except pytesseract.TesseractNotFoundError:

                    raise RuntimeError(
                        "Tesseract OCR was not found. "
                        "Install Tesseract and check its path."
                    )

            result["pages_processed"] += 1

        pdf_document.close()

        result["text"] = "\n\n".join(extracted_pages)

        if result["text"].strip():

            result["status"] = "SUCCESS"

        else:

            result["status"] = "NO TEXT FOUND"
            result["error"] = (
                "No readable text was extracted from this PDF."
            )

        if len(pdf_bytes) and result["pages_processed"] < len(
            pymupdf.open(stream=pdf_bytes, filetype="pdf")
        ):

            result["error"] = (
                "Only the first 10 pages were processed."
            )

    except Exception as error:

        result["status"] = "FAILED"
        result["error"] = str(error)

    return result


# ==========================================
# 3. PROCESS ALL THREE VENDOR DOCUMENTS
# ==========================================

def process_vendor_documents(documents):

    results = {}

    for document_name, uploaded_file in documents.items():

        if uploaded_file is not None:

            results[document_name] = extract_pdf_text(
                uploaded_file
            )

    return results