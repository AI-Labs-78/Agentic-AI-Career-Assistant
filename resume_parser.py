
"""Extract readable text from PDF resumes and analyse them with Gemini."""

import pymupdf

from src.llm_utils import invoke_llm_json
from src.prompts import RESUME_ANALYSIS_PROMPT


def extract_resume_text(pdf_bytes: bytes) -> str:
    """Extract text from an uploaded PDF resume.

    Args:
        pdf_bytes: PDF file contents as bytes.

    Returns:
        Extracted text from all readable PDF pages.
    """
    if not pdf_bytes:
        raise ValueError("The uploaded PDF is empty.")

    try:
        with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
            if pdf.is_encrypted:
                raise ValueError("Password-protected PDFs are not supported.")

            extracted_pages = []
            for page in pdf:
                page_text = page.get_text("text")
                if page_text.strip():
                    extracted_pages.append(page_text)

            resume_text = "\n".join(extracted_pages).strip()
            if not resume_text:
                raise ValueError(
                    "No readable text found. This may be a scanned PDF."
                )

            return resume_text

    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            "Unable to read this PDF. Please upload a valid resume."
        ) from exc


def analyze_resume(resume_text: str) -> dict:
    """Analyse extracted resume text using Gemini and return structured data."""
    if not isinstance(resume_text, str) or not resume_text.strip():
        raise ValueError("Resume text cannot be empty.")

    prompt = RESUME_ANALYSIS_PROMPT.replace("{resume_text}", resume_text.strip())
    return invoke_llm_json(prompt, task_label="resume analysis")
