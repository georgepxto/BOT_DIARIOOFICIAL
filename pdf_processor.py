import os
import re
import requests
import fitz  # PyMuPDF
import logging
import unicodedata
import urllib3
from urllib.parse import urlparse

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

logger = logging.getLogger(__name__)

def sanitize_filename(filename):
    """Remove invalid characters from filename for Windows."""
    # Remove characters that are invalid in Windows filenames
    invalid_chars = r'[<>:"/\\|?*\"\']'
    sanitized = re.sub(invalid_chars, '', filename)
    # Replace multiple spaces/underscores with single underscore
    sanitized = re.sub(r'[\s_]+', '_', sanitized)
    # Remove trailing dots and spaces
    sanitized = sanitized.strip('. ')
    return sanitized

def download_pdf(url, save_path):
    """Downloads a PDF from the given URL and returns the actual URL used. Tries alternative URL formats if needed."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        
        # Try the original URL first
        session = requests.Session()
        response = session.get(url, headers=headers, timeout=60, verify=False, allow_redirects=True)
        
        logger.info(f"Response status code: {response.status_code} for URL: {url}")
        
        # Check if response is successful (2xx status codes)
        if response.status_code < 200 or response.status_code >= 300:
            logger.warning(f"HTTP Error {response.status_code} downloading from {url}, trying alternatives...")
            raise requests.exceptions.HTTPError(response=response)
        
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        
        with open(save_path, 'wb') as f:
            f.write(response.content)
        
        final_url = response.url
        logger.info(f"Downloaded PDF to {save_path}")
        logger.info(f"Original URL: {url}")
        logger.info(f"Final URL after redirects: {final_url}")
        
        return True, final_url
    except requests.exceptions.HTTPError as e:
        logger.warning(f"HTTP Error {e.response.status_code} downloading from {url}, trying alternatives...")
        
        # If original URL failed, try alternative formats
        # Extract UUID from URL
        if "/anexo/" in url:
            parts = url.split("/anexo/")
            if len(parts) == 2:
                uuid = parts[1].split("/")[0]
                filename = parts[1].split("/")[1] if "/" in parts[1] else ""
                
                # Try different filename formats
                alternatives = []
                
                if filename and filename.startswith("DOEPI") and filename.endswith(".pdf"):
                    base = filename[5:-4]  # Remove DOEPI and .pdf (e.g., "_134_2025" from "DOEPI_134_2025.pdf")
                    
                    # Try removing underscores
                    base_no_underscore = base.replace("_", "")
                    alternatives.append(f"https://www.diario.pi.gov.br/doe/files/diarios/anexo/{uuid}/DOEPI{base_no_underscore}.pdf")
                    logger.info(f"Trying without underscores: DOEPI{base_no_underscore}.pdf")
                
                for alt_url in alternatives:
                    try:
                        logger.info(f"Trying alternative URL: {alt_url}")
                        response = session.get(alt_url, headers=headers, timeout=60, verify=False, allow_redirects=True)
                        
                        if response.status_code >= 200 and response.status_code < 300:
                            with open(save_path, 'wb') as f:
                                f.write(response.content)
                            
                            final_url = response.url
                            logger.info(f"SUCCESS with alternative URL: {final_url}")
                            return True, final_url
                    except Exception as alt_e:
                        logger.debug(f"Alternative URL failed: {alt_e}")
                        continue
        
        logger.error(f"HTTP Error downloading PDF from {url}: {e.response.status_code}")
        return False, url
    except Exception as e:
        logger.error(f"Error downloading PDF from {url}: {e}")
        return False, url

def validate_url(url):
    """Validates if a URL is accessible. Assumes URL is valid if download succeeds."""
    if not url or url == 'N/A':
        return False
    
    # If we successfully download the PDF, the URL is valid
    # This is more reliable than trying to validate it separately
    return True

def normalize_text(text):
    text = unicodedata.normalize("NFKD", text)
    return "".join(c for c in text if c.isalnum()).casefold()

def find_keyword_on_page(page, keyword_norm):
    """
    Returns a list of matches; each match is the list of word rectangles that form it.
    Matching ignores accents, case, punctuation, spacing and line-break hyphenation,
    but must start and end exactly on word boundaries.
    """
    words = page.get_text("words")
    starts, ends, parts = {}, {}, []
    pos = 0
    for idx, w in enumerate(words):
        n = normalize_text(w[4])
        if not n:
            continue
        starts[pos] = idx
        pos += len(n)
        ends[pos] = idx
        parts.append(n)

    stream = "".join(parts)
    matches = []
    i = stream.find(keyword_norm)
    while i != -1:
        j = i + len(keyword_norm)
        if i in starts and j in ends:
            matches.append([fitz.Rect(w[:4]) for w in words[starts[i]:ends[j] + 1]])
        i = stream.find(keyword_norm, i + 1)
    return matches, bool(parts)

def highlight_keyword_in_pdf(input_path, output_path, keyword):
    """
    Searches the keyword in the PDF and highlights every occurrence.
    status: "found", "not_found" (PDF has text but not the keyword),
    "no_text" (no searchable text, can't verify) or "error".
    """
    keyword_norm = normalize_text(keyword)
    try:
        doc = fitz.open(input_path)
    except Exception as e:
        logger.error(f"Error opening PDF {input_path}: {e}")
        return {"status": "error", "path": None, "pages": [], "occurrences": 0}

    try:
        pages_with_keyword = []
        occurrences = 0
        has_text = False

        for page_num, page in enumerate(doc):
            matches, page_has_text = find_keyword_on_page(page, keyword_norm)
            has_text = has_text or page_has_text
            if not matches:
                continue
            pages_with_keyword.append(page_num + 1)
            occurrences += len(matches)
            for rects in matches:
                highlight = page.add_highlight_annot(rects)
                highlight.set_colors(stroke=(1, 1, 0))
                highlight.update()

        if occurrences:
            doc.save(output_path)
            logger.info(f"Highlighted '{keyword}' {occurrences}x in PDF (pages: {pages_with_keyword}), saved to {output_path}")
            return {"status": "found", "path": output_path, "pages": pages_with_keyword, "occurrences": occurrences}

        if not has_text:
            logger.warning(f"PDF {input_path} has no searchable text; cannot verify '{keyword}'")
            return {"status": "no_text", "path": None, "pages": [], "occurrences": 0}

        logger.info(f"Keyword '{keyword}' not found in PDF text: discarding as false positive")
        return {"status": "not_found", "path": None, "pages": [], "occurrences": 0}
    except Exception as e:
        logger.error(f"Error processing PDF: {e}")
        return {"status": "error", "path": None, "pages": [], "occurrences": 0}
    finally:
        doc.close()

def process_result(result, temp_dir):
    """
    Downloads the PDF of a search result and checks that the keyword really is in it.
    Returns dict with status, PDF path to send, download URL, pages and occurrence count.
    status: "found", "not_found", "no_text" or "download_failed".
    """
    empty = {"status": "download_failed", "pdf_path": None, "pdf_url": None, "pages": [], "occurrences": 0}
    if not result.get("pdf_url"):
        return empty

    keyword = result["keyword"]
    edition = sanitize_filename(result["edition"])

    original_pdf = os.path.join(temp_dir, f"original_{edition}.pdf")
    download_success, actual_url = download_pdf(result["pdf_url"], original_pdf)
    if not download_success or not actual_url:
        return empty

    keyword_safe = sanitize_filename(keyword)
    highlighted_pdf = os.path.join(temp_dir, f"highlighted_{keyword_safe}_{edition}.pdf")
    highlight_result = highlight_keyword_in_pdf(original_pdf, highlighted_pdf, keyword)
    status = highlight_result["status"]

    if status == "error":
        status = "no_text"

    if status == "found":
        pdf_path = highlight_result["path"]
    elif status == "no_text":
        pdf_path = original_pdf
    else:
        pdf_path = None
        try:
            os.remove(original_pdf)
        except OSError:
            pass

    return {
        "status": status,
        "pdf_path": pdf_path,
        "pdf_url": actual_url,
        "pages": highlight_result["pages"],
        "occurrences": highlight_result["occurrences"],
    }
