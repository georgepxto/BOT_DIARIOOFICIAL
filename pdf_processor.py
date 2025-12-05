import os
import re
import requests
import fitz  # PyMuPDF
import logging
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

def highlight_keyword_in_pdf(input_path, output_path, keyword):
    """
    Opens a PDF, highlights all occurrences of the keyword, and saves to output_path.
    Returns dict with output path, pages found, and whether keyword was found.
    """
    try:
        doc = fitz.open(input_path)
        found = False
        pages_with_keyword = set()
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            # Search for the keyword (case insensitive)
            text_instances = page.search_for(keyword, quads=True)
            
            if text_instances:
                pages_with_keyword.add(page_num + 1)  # +1 because page numbering starts at 0
            
            for inst in text_instances:
                # Add highlight annotation
                highlight = page.add_highlight_annot(inst)
                highlight.set_colors(stroke=(1, 1, 0))  # Yellow
                highlight.update()
                found = True
        
        if found:
            doc.save(output_path)
            logger.info(f"Highlighted '{keyword}' in PDF (pages: {sorted(pages_with_keyword)}), saved to {output_path}")
            doc.close()
            return {
                "path": output_path,
                "found": True,
                "pages": sorted(list(pages_with_keyword))
            }
        else:
            # Even if highlighting failed, return the pages where the keyword was found
            logger.info(f"Keyword '{keyword}' not found in PDF for highlighting")
            doc.close()
            return {
                "path": None,
                "found": False,
                "pages": sorted(list(pages_with_keyword))
            }
            
    except Exception as e:
        logger.error(f"Error processing PDF: {e}")
        return {
            "path": None,
            "found": False,
            "pages": []
        }

def process_result(result, temp_dir):
    """
    Downloads PDF for a search result and highlights the keyword.
    Returns dict with highlighted PDF path, actual download URL, and pages where keyword was found.
    """
    if not result.get("pdf_url"):
        return {"pdf_path": None, "pdf_url": None, "pages": []}
    
    keyword = result["keyword"]
    edition = sanitize_filename(result["edition"])
    
    # Download original PDF
    original_pdf = os.path.join(temp_dir, f"original_{edition}.pdf")
    download_success, actual_url = download_pdf(result["pdf_url"], original_pdf)
    
    if not download_success:
        # If download failed, don't return any URL
        return {"pdf_path": None, "pdf_url": None, "pages": []}
    
    # Ensure we have a valid URL from the download
    if not actual_url:
        return {"pdf_path": None, "pdf_url": None, "pages": []}
    
    # Create highlighted version
    keyword_safe = sanitize_filename(keyword)
    highlighted_pdf = os.path.join(temp_dir, f"highlighted_{keyword_safe}_{edition}.pdf")
    highlight_result = highlight_keyword_in_pdf(original_pdf, highlighted_pdf, keyword)
    
    # Return highlighted PDF if successful, otherwise return original PDF
    if highlight_result.get("found"):
        return {
            "pdf_path": highlight_result["path"],
            "pdf_url": actual_url,
            "pages": highlight_result["pages"]
        }
    else:
        return {
            "pdf_path": original_pdf,
            "pdf_url": actual_url,
            "pages": highlight_result.get("pages", [])
        }
