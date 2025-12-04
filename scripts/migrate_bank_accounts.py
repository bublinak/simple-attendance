"""
Migration script to add bank_account_iban column to users table.
Run this once after updating the code.
"""
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlalchemy import text
from app.database import engine, SessionLocal
from app.utils.bank import normalize_bank_account


def migrate():
    """Add bank_account_iban column and migrate existing data."""
    with engine.connect() as conn:
        # Check if column already exists
        result = conn.execute(text("PRAGMA table_info(users)"))
        columns = [row[1] for row in result.fetchall()]
        
        if 'bank_account_iban' not in columns:
            print("Adding bank_account_iban column...")
            conn.execute(text("ALTER TABLE users ADD COLUMN bank_account_iban VARCHAR(50)"))
            conn.commit()
            print("Column added successfully!")
        else:
            print("Column bank_account_iban already exists.")
        
        # Migrate existing bank accounts
        print("\nMigrating existing bank accounts to IBAN format...")
        result = conn.execute(text("SELECT id, bank_account FROM users WHERE bank_account IS NOT NULL"))
        users = result.fetchall()
        
        migrated = 0
        for user_id, bank_account in users:
            if bank_account:
                display_format, iban = normalize_bank_account(bank_account)
                if iban:
                    conn.execute(
                        text("UPDATE users SET bank_account = :display, bank_account_iban = :iban WHERE id = :id"),
                        {"display": display_format, "iban": iban, "id": user_id}
                    )
                    print(f"  User {user_id}: {bank_account} -> {display_format} (IBAN: {iban})")
                    migrated += 1
                else:
                    print(f"  User {user_id}: {bank_account} -> Could not convert to IBAN")
        
        conn.commit()
        print(f"\nMigration complete! {migrated} bank accounts converted to IBAN.")


if __name__ == "__main__":
    migrate()
