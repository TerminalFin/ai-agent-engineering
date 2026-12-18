import random
import secrets
import string
from datetime import datetime


def get_current_time():
    """Return the current date and time"""

    return datetime.now().strftime("%d-%m-%Y %l:%M:%S %p")

def roll_dice():
    """Return a random number between 1 and 6."""

    return random.randint(1,6)

def generate_password(length=12):
    """Generates a secure random password."""

    password = ""
    
    characters = (string.ascii_letters + 
                 string.digits + 
                 string.punctuation)
    
    for _ in range(length):
        password += secrets.choice(characters)
    
    return password

def read_text_file(filename):
    try:
        with open(filename, "r") as file:
            content = file.read()
    except FileNotFoundError:
        return "Error: File not found"
    return content