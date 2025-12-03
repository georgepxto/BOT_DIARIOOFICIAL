import os

# Telegram Configuration
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "8597444359:AAFAQafXUQVe0Jzu1cUpTPmgmWCOl1vWlSY")
SUBSCRIBERS_FILE = "subscribers.txt"
KEYWORDS_FILE = "keywords.txt"

# Default keywords (used if keywords.txt doesn't exist)
DEFAULT_KEYWORDS = [
    "Convita",
    "mg gestão ambiental",
    "Bioparque Zoobotânico",
    "r m estrutura e pavimentação",
    "Luiz Francisco do Rego Monteiro",
    "Lumig",
    "Molla"
]

def load_keywords():
    """Load keywords from file, or use defaults if file doesn't exist."""
    if os.path.exists(KEYWORDS_FILE):
        with open(KEYWORDS_FILE, "r", encoding='utf-8') as f:
            keywords = [line.strip() for line in f if line.strip()]
            if keywords:
                return keywords
    # If file doesn't exist or is empty, create it with defaults
    save_keywords(DEFAULT_KEYWORDS)
    return DEFAULT_KEYWORDS.copy()

def save_keywords(keywords):
    """Save keywords to file."""
    with open(KEYWORDS_FILE, "w", encoding='utf-8') as f:
        for keyword in keywords:
            f.write(f"{keyword}\n")

def add_keyword(keyword):
    """Add a new keyword to the list."""
    keywords = load_keywords()
    if keyword not in keywords:
        keywords.append(keyword)
        save_keywords(keywords)
        return True
    return False

def remove_keyword(keyword):
    """Remove a keyword from the list."""
    keywords = load_keywords()
    if keyword in keywords:
        keywords.remove(keyword)
        save_keywords(keywords)
        return True
    return False

def get_keywords():
    """Get the current list of keywords."""
    return load_keywords()

# Temporary directory for downloads
TEMP_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "temp")

# History file to track already notified results
HISTORY_FILE = "notified_history.txt"
