import os
import re
import requests
import fitz  # PyMuPDF
import logging
import urllib3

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
    """Downloads a PDF from the given URL."""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        response = requests.get(url, headers=headers, timeout=60, verify=False)
        response.raise_for_status()
        
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        
        with open(save_path, 'wb') as f:
            f.write(response.content)
        
        logger.info(f"Downloaded PDF to {save_path}")
        return True
    except Exception as e:
        logger.error(f"Error downloading PDF from {url}: {e}")
        return False

def highlight_keyword_in_pdf(input_path, output_path, keyword):
    """
    Opens a PDF, highlights all occurrences of the keyword, and saves to output_path.
    Returns the output path if keyword was found, None otherwise.
    """
    try:
        doc = fitz.open(input_path)
        found = False
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            # Search for the keyword (case insensitive)
            text_instances = page.search_for(keyword, quads=True)
            
            for inst in text_instances:
                # Add highlight annotation
                highlight = page.add_highlight_annot(inst)
                highlight.set_colors(stroke=(1, 1, 0))  # Yellow
                highlight.update()
                found = True
        
        if found:
            doc.save(output_path)
            logger.info(f"Highlighted '{keyword}' in PDF, saved to {output_path}")
            doc.close()
            return output_path
        else:
            logger.info(f"Keyword '{keyword}' not found in PDF for highlighting")
            doc.close()
            return None
            
    except Exception as e:
        logger.error(f"Error processing PDF: {e}")
        return None

def process_result(result, temp_dir):
    """
    Downloads PDF for a search result and highlights the keyword.
    Returns path to highlighted PDF, or original PDF if highlighting fails, or None.
    """
    if not result.get("pdf_url"):
        return None
    
    keyword = result["keyword"]
    edition = sanitize_filename(result["edition"])
    
    # Download original PDF
    original_pdf = os.path.join(temp_dir, f"original_{edition}.pdf")
    if not download_pdf(result["pdf_url"], original_pdf):
        return None
    
    # Create highlighted version
    keyword_safe = sanitize_filename(keyword)
    highlighted_pdf = os.path.join(temp_dir, f"highlighted_{keyword_safe}_{edition}.pdf")
    highlighted_result = highlight_keyword_in_pdf(original_pdf, highlighted_pdf, keyword)
    
    # Return highlighted PDF if successful, otherwise return original PDF
    if highlighted_result:
        return highlighted_result
    else:
        # Return original PDF if keyword couldn't be highlighted (still useful to send)
        return original_pdf
