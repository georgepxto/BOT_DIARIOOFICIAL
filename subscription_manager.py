import os
import config

def load_subscribers():
    """Loads the set of subscriber chat IDs from the file."""
    if os.path.exists(config.SUBSCRIBERS_FILE):
        with open(config.SUBSCRIBERS_FILE, "r") as f:
            return set(line.strip() for line in f if line.strip())
    return set()

def add_subscriber(chat_id):
    """Adds a chat ID to the subscribers file if not already present."""
    subscribers = load_subscribers()
    chat_id_str = str(chat_id)
    if chat_id_str not in subscribers:
        with open(config.SUBSCRIBERS_FILE, "a") as f:
            f.write(f"{chat_id_str}\n")
        return True
    return False

def get_subscribers():
    """Returns a list of subscriber chat IDs."""
    return list(load_subscribers())
