#!/usr/bin/env python3
"""
Generate Telegram Session String
Run this to get a session string for your new API ID/Hash
"""
from telethon.sync import TelegramClient
from telethon.sessions import StringSession

print("=" * 50)
print("Telegram Session String Generator")
print("=" * 50)

# Get credentials
api_id = input("\nEnter your API ID: ").strip()
api_hash = input("Enter your API HASH: ").strip()

if not api_id or not api_hash:
    print("❌ API ID and Hash are required!")
    exit(1)

try:
    api_id = int(api_id)
except:
    print("❌ API ID must be a number!")
    exit(1)

print("\n🔐 Connecting to Telegram...")
print("You will receive a code on your Telegram app/SMS")

# Create client with StringSession
with TelegramClient(StringSession(), api_id, api_hash) as client:
    print("\n✅ Connected!")
    
    # Get session string
    session_string = client.session.save()
    
    # Get user info
    me = client.get_me()
    
    print("\n" + "=" * 50)
    print("✅ SUCCESS!")
    print("=" * 50)
    print(f"\nLogged in as: {me.first_name}")
    if me.username:
        print(f"Username: @{me.username}")
    
    print("\n📋 Your Session String:")
    print("-" * 50)
    print(session_string)
    print("-" * 50)
    
    print("\n📝 Add to your .env file:")
    print(f"TELEGRAM_API_ID={api_id}")
    print(f"TELEGRAM_API_HASH={api_hash}")
    print(f"TELEGRAM_SESSION_STRING={session_string}")
    
    # Ask to save to .env
    save = input("\n💾 Save to .env file? (y/n): ").strip().lower()
    
    if save == 'y':
        try:
            # Read existing .env
            try:
                with open(".env", "r", encoding="utf-8") as f:
                    lines = f.readlines()
            except:
                lines = []
            
            # Update or add values
            updated_api_id = False
            updated_api_hash = False
            updated_session = False
            
            for i, line in enumerate(lines):
                if line.startswith("TELEGRAM_API_ID="):
                    lines[i] = f"TELEGRAM_API_ID={api_id}\n"
                    updated_api_id = True
                elif line.startswith("TELEGRAM_API_HASH="):
                    lines[i] = f"TELEGRAM_API_HASH={api_hash}\n"
                    updated_api_hash = True
                elif line.startswith("TELEGRAM_SESSION_STRING="):
                    lines[i] = f"TELEGRAM_SESSION_STRING={session_string}\n"
                    updated_session = True
            
            # Add missing values
            if not updated_api_id:
                lines.append(f"TELEGRAM_API_ID={api_id}\n")
            if not updated_api_hash:
                lines.append(f"TELEGRAM_API_HASH={api_hash}\n")
            if not updated_session:
                lines.append(f"TELEGRAM_SESSION_STRING={session_string}\n")
            
            # Write back
            with open(".env", "w", encoding="utf-8") as f:
                f.writelines(lines)
            
            print("✅ .env file updated!")
            print("\n🚀 You can now run: python main.py")
        
        except Exception as e:
            print(f"❌ Error saving to .env: {e}")
            print("Please copy the values manually.")
    else:
        print("\n📋 Copy the values above to your .env file manually.")

print("\n" + "=" * 50)
print("Done!")
print("=" * 50)
