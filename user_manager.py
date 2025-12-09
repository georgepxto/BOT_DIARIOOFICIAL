import os
import json
import logging

logger = logging.getLogger(__name__)

USERS_FILE = "users_data.json"

def load_users_data():
    """Load all users data from JSON file."""
    if os.path.exists(USERS_FILE):
        try:
            with open(USERS_FILE, "r", encoding='utf-8') as f:
                return json.load(f)
        except (json.JSONDecodeError, IOError) as e:
            logger.error(f"Error loading users data: {e}")
            return {}
    return {}

def save_users_data(data):
    """Save users data to JSON file."""
    try:
        with open(USERS_FILE, "w", encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except IOError as e:
        logger.error(f"Error saving users data: {e}")

def register_user(chat_id, username=None, first_name=None):
    """Register a new user or update existing user info."""
    users = load_users_data()
    chat_id_str = str(chat_id)
    
    if chat_id_str not in users:
        users[chat_id_str] = {
            "username": username,
            "first_name": first_name,
            "keywords": [],
            "active": True
        }
        save_users_data(users)
        logger.info(f"New user registered: {chat_id} ({first_name or username})")
        return True
    else:
        # Update user info if changed
        users[chat_id_str]["username"] = username
        users[chat_id_str]["first_name"] = first_name
        users[chat_id_str]["active"] = True
        save_users_data(users)
        return False

def get_user_keywords(chat_id):
    """Get keywords for a specific user."""
    users = load_users_data()
    chat_id_str = str(chat_id)
    
    if chat_id_str in users:
        return users[chat_id_str].get("keywords", [])
    return []

def add_user_keyword(chat_id, keyword):
    """Add a keyword for a specific user."""
    users = load_users_data()
    chat_id_str = str(chat_id)
    
    if chat_id_str not in users:
        users[chat_id_str] = {"keywords": [], "active": True}
    
    keywords = users[chat_id_str].get("keywords", [])
    
    # Check if keyword already exists (case insensitive)
    if keyword.lower() not in [k.lower() for k in keywords]:
        keywords.append(keyword)
        users[chat_id_str]["keywords"] = keywords
        save_users_data(users)
        return True
    return False

def remove_user_keyword(chat_id, keyword):
    """Remove a keyword for a specific user."""
    users = load_users_data()
    chat_id_str = str(chat_id)
    
    if chat_id_str in users:
        keywords = users[chat_id_str].get("keywords", [])
        # Case insensitive removal
        for k in keywords:
            if k.lower() == keyword.lower():
                keywords.remove(k)
                users[chat_id_str]["keywords"] = keywords
                save_users_data(users)
                return True
    return False

def get_all_active_users():
    """Get all active users with their keywords."""
    users = load_users_data()
    active_users = {}
    
    for chat_id, data in users.items():
        if data.get("active", True) and data.get("keywords"):
            active_users[chat_id] = data
    
    return active_users

def get_all_keywords_with_users():
    """Get all unique keywords and which users want them.
    Returns: dict with keyword -> list of chat_ids
    """
    users = load_users_data()
    keywords_map = {}
    
    for chat_id, data in users.items():
        if data.get("active", True):
            for keyword in data.get("keywords", []):
                keyword_lower = keyword.lower()
                if keyword_lower not in keywords_map:
                    keywords_map[keyword_lower] = {
                        "keyword": keyword,  # Keep original case
                        "users": []
                    }
                keywords_map[keyword_lower]["users"].append(chat_id)
    
    return keywords_map

def deactivate_user(chat_id):
    """Mark a user as inactive (stopped bot)."""
    users = load_users_data()
    chat_id_str = str(chat_id)
    
    if chat_id_str in users:
        users[chat_id_str]["active"] = False
        save_users_data(users)
        return True
    return False
