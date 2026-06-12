"""Generate a cryptographically secure JWT secret key.

Usage:
    python generate_secret.py

Copy the output to your .env file as APP_SECRET_KEY.
"""
import secrets

key = secrets.token_urlsafe(48)
print(f"\nGenerated secret key:\n{key}\n")
print("Add this to your .env file:")
print(f"APP_SECRET_KEY={key}\n")
