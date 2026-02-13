#!/usr/bin/env python3
import os
from telethon.sessions import StringSession, SQLiteSession
from dotenv import load_dotenv

load_dotenv()

def convert_session_to_string():
    session_name = os.getenv("TELEGRAM_SESSION_NAME", "telegram_session")
    session_file = f"{session_name}.session"
    
    if not os.path.exists(session_file):
        print(f"Session file {session_file} not found!")
        return
    
    # Load the existing session
    session = SQLiteSession(session_name)
    session_string = StringSession.save(session)
    
    print(f"\nSession string: {session_string}")
    print(f"\nAdd this to your .env file:")
    print(f"TELEGRAM_SESSION_STRING={session_string}")
    
    # Auto-update .env file
    try:
        with open(".env", "r") as f:
            lines = f.readlines()
        
        updated = False
        for i, line in enumerate(lines):
            if line.startswith("TELEGRAM_SESSION_STRING="):
                lines[i] = f"TELEGRAM_SESSION_STRING={session_string}\n"
                updated = True
                break
        
        if not updated:
            lines.append(f"TELEGRAM_SESSION_STRING={session_string}\n")
        
        with open(".env", "w") as f:
            f.writelines(lines)
        
        print("\n.env file updated!")
    except Exception as e:
        print(f"Error updating .env: {e}")

if __name__ == "__main__":
    convert_session_to_string()