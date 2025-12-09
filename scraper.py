import logging
import os
import time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from webdriver_manager.chrome import ChromeDriverManager

logger = logging.getLogger(__name__)

def get_driver():
    """Create and return a Chrome WebDriver instance."""
    options = Options()
    options.add_argument("--headless")
    options.add_argument("--no-sandbox")
    options.add_argument("--disable-dev-shm-usage")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--single-process")
    options.add_argument("--disable-extensions")
    options.add_argument("--remote-debugging-port=9222")
    
    # Check if running on Railway/Linux
    if os.environ.get("RAILWAY_ENVIRONMENT") or os.path.exists("/usr/bin/chromium"):
        options.binary_location = "/usr/bin/chromium"
        service = Service("/usr/bin/chromedriver")
    else:
        # Local development - use webdriver_manager
        options.add_experimental_option("excludeSwitches", ["enable-automation"])
        options.add_experimental_option("useAutomationExtension", False)
        service = Service(ChromeDriverManager().install())
    
    driver = webdriver.Chrome(service=service, options=options)
    return driver

def search_diario(keyword):
    """
    Searches the Diário Oficial do Piauí for a keyword using Selenium.
    Returns a list of results with edition info and PDF links.
    """
    results = []
    driver = None
    
    try:
        logger.info(f"Searching for keyword: '{keyword}' (this may take a while...)")
        driver = get_driver()
        
        # Go to search page
        driver.get("https://www.diario.pi.gov.br/doe/busca")
        time.sleep(2)
        
        # Find and fill the search input
        search_input = WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.ID, "filter_texto"))
        )
        search_input.clear()
        
        # Use quotes for exact phrase search if keyword has multiple words
        if ' ' in keyword:
            search_term = f'"{keyword}"'
        else:
            search_term = keyword
        
        search_input.send_keys(search_term)
        
        # Click search button
        submit_btn = driver.find_element(By.ID, "submit")
        submit_btn.click()
        
        # Wait for results to load (the API can be slow)
        logger.info(f"Waiting for results for '{keyword}'...")
        
        # Wait for loader to disappear and results to appear
        try:
            WebDriverWait(driver, 120).until(
                EC.presence_of_element_located((By.ID, "resposta_busca_avancada"))
            )
            time.sleep(2)  # Give it a moment to fully render
        except:
            logger.info(f"No results found for '{keyword}'")
            return []
        
        # Parse results from the page
        result_div = driver.find_element(By.ID, "resposta_busca_avancada")
        
        # Find all accordion items (each result)
        accordions = result_div.find_elements(By.CLASS_NAME, "accordion")
        
        for accordion in accordions:
            try:
                # Get edition text
                edition_elem = accordion.find_element(By.TAG_NAME, "h4")
                edition_text = edition_elem.text.replace("Edição Nº ", "")
                
                # Get PDF link
                pdf_links = accordion.find_elements(By.TAG_NAME, "a")
                pdf_url = None
                for link in pdf_links:
                    href = link.get_attribute("href")
                    if href and "files/diarios/anexo" in href:
                        # Ensure URL is absolute (has protocol and domain)
                        if href.startswith("http"):
                            pdf_url = href
                        elif href.startswith("/"):
                            pdf_url = f"https://www.diario.pi.gov.br{href}"
                        else:
                            pdf_url = f"https://www.diario.pi.gov.br/doe/{href}"
                        break
                
                if pdf_url:
                    # Extract UUID and reconstruct the correct filename
                    # The URL format is: https://www.diario.pi.gov.br/doe/files/diarios/anexo/{UUID}/{FILENAME}
                    uuid = ""
                    if "/anexo/" in pdf_url:
                        parts = pdf_url.split("/anexo/")
                        if len(parts) == 2:
                            uuid = parts[1].split("/")[0]
                    
                    # Extract edition number and year from edition_text
                    # Format: "134 de 15/07/2025, em ATAS." or similar
                    # First extract just the edition number (before " de ")
                    edition_number = edition_text.split(" de ")[0].strip() if " de " in edition_text else edition_text
                    
                    # Extract year from date (format: DD/MM/YYYY)
                    year = ""
                    if " de " in edition_text:
                        # Get the part after " de " which contains the date
                        date_section = edition_text.split(" de ")[1]  # "15/07/2025, em ATAS." or similar
                        # Extract only the date part (DD/MM/YYYY) - first 10 characters
                        date_match = date_section[:10] if len(date_section) >= 10 else date_section
                        if "/" in date_match:
                            parts_date = date_match.split("/")
                            if len(parts_date) == 3:
                                year = parts_date[2]  # Get year (YYYY)
                    
                    # FILTER: Skip editions before 2024 (they are not available on the server)
                    if year and int(year) < 2024:
                        logger.info(f"Skipping edition {edition_number} de {year} (only 2024+ editions are available)")
                        continue
                    
                    # Construct the correct filename: DOEPI_<edition>_<year>.pdf
                    if edition_number and year and edition_number != "":
                        correct_filename = f"DOEPI_{edition_number}_{year}.pdf"
                        if uuid:
                            pdf_url = f"https://www.diario.pi.gov.br/doe/files/diarios/anexo/{uuid}/{correct_filename}"
                            logger.info(f"Reconstructed URL: {pdf_url}")
                    else:
                        # Fallback: extract filename from URL
                        correct_filename = pdf_url.split("/")[-1] if "/" in pdf_url else ""
                    
                    logger.info(f"Edition: {edition_text} | Edition#: {edition_number} | Year: {year} | UUID: {uuid}")
                    logger.info(f"Final URL to use: {pdf_url}")
                    
                    result = {
                        "keyword": keyword,
                        "edition": edition_text,
                        "matches": keyword,
                        "pdf_url": pdf_url,
                        "pdf_path": correct_filename
                    }
                    results.append(result)
                    
            except Exception as e:
                logger.error(f"Error parsing accordion: {e}")
                continue
        
        logger.info(f"Found {len(results)} results for '{keyword}'")
        
    except Exception as e:
        logger.error(f"Error searching for '{keyword}': {e}")
    finally:
        if driver:
            driver.quit()
    
    return results

def search_all_keywords(keywords):
    """
    Searches for all keywords and returns combined results.
    """
    all_results = []
    for keyword in keywords:
        results = search_diario(keyword)
        all_results.extend(results)
    return all_results
