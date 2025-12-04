"""
Bank account utilities for Czech bank accounts and IBAN conversion.
"""
import re
from typing import Optional, Tuple


def parse_czech_account(account: str) -> Optional[Tuple[str, str, str]]:
    """
    Parse a Czech bank account number into prefix, account number, and bank code.
    
    Formats supported:
    - 123456789/0800
    - 12-123456789/0800 (with prefix)
    - 000012-0123456789/0800 (with leading zeros)
    
    Returns: (prefix, account_number, bank_code) or None if invalid
    """
    if not account:
        return None
    
    # Remove spaces
    account = account.replace(" ", "")
    
    # Match Czech bank account format: [prefix-]account/bank_code
    pattern = r'^(?:(\d{1,6})-)?(\d{1,10})\/(\d{4})$'
    match = re.match(pattern, account)
    
    if not match:
        return None
    
    prefix = match.group(1) or "0"
    account_number = match.group(2)
    bank_code = match.group(3)
    
    return (prefix, account_number, bank_code)


def is_valid_iban(iban: str) -> bool:
    """
    Validate an IBAN using the mod-97 check.
    """
    if not iban:
        return False
    
    # Remove spaces and convert to uppercase
    iban = iban.replace(" ", "").upper()
    
    # Check basic format
    if not re.match(r'^[A-Z]{2}\d{2}[A-Z0-9]+$', iban):
        return False
    
    # Move first 4 chars to end
    rearranged = iban[4:] + iban[:4]
    
    # Convert letters to numbers (A=10, B=11, ..., Z=35)
    numeric = ""
    for char in rearranged:
        if char.isalpha():
            numeric += str(ord(char) - ord('A') + 10)
        else:
            numeric += char
    
    # Check mod 97
    return int(numeric) % 97 == 1


def is_czech_iban(iban: str) -> bool:
    """Check if the IBAN is a Czech IBAN."""
    if not iban:
        return False
    iban = iban.replace(" ", "").upper()
    return iban.startswith("CZ") and len(iban) == 24


def czech_account_to_iban(account: str) -> Optional[str]:
    """
    Convert a Czech bank account number to IBAN format.
    
    Czech IBAN format: CZ + 2 check digits + 4 bank code + 6 prefix + 10 account
    Total: 24 characters
    
    Args:
        account: Czech bank account in format [prefix-]number/bank_code
        
    Returns:
        IBAN string or None if conversion fails
    """
    parsed = parse_czech_account(account)
    if not parsed:
        return None
    
    prefix, account_number, bank_code = parsed
    
    # Pad prefix to 6 digits, account to 10 digits
    prefix_padded = prefix.zfill(6)
    account_padded = account_number.zfill(10)
    
    # BBAN = bank_code (4) + prefix (6) + account (10) = 20 digits
    bban = bank_code + prefix_padded + account_padded
    
    # Calculate check digits
    # Append CZ00 to BBAN, convert letters to numbers
    temp = bban + "123500"  # CZ = 12 35, 00 for calculation
    check = 98 - (int(temp) % 97)
    check_digits = str(check).zfill(2)
    
    iban = f"CZ{check_digits}{bban}"
    
    # Validate the generated IBAN
    if not is_valid_iban(iban):
        return None
    
    return iban


def iban_to_czech_account(iban: str) -> Optional[str]:
    """
    Convert a Czech IBAN back to the traditional bank account format.
    
    Args:
        iban: Czech IBAN (CZxx + 20 digits)
        
    Returns:
        Bank account in format [prefix-]number/bank_code or None if invalid
    """
    if not iban:
        return None
    
    # Clean and validate
    iban = iban.replace(" ", "").upper()
    
    if not is_czech_iban(iban):
        return None
    
    if not is_valid_iban(iban):
        return None
    
    # Extract parts: CZ + 2 check + 4 bank + 6 prefix + 10 account
    bank_code = iban[4:8]
    prefix = iban[8:14].lstrip("0") or "0"
    account = iban[14:24].lstrip("0")
    
    if not account:
        return None
    
    # Format: prefix-account/bank if prefix exists, otherwise account/bank
    if prefix != "0":
        return f"{prefix}-{account}/{bank_code}"
    else:
        return f"{account}/{bank_code}"


def normalize_bank_account(account: str) -> Tuple[str, Optional[str]]:
    """
    Normalize a bank account input to both display format and IBAN.
    
    Accepts either:
    - Czech bank account format (123456789/0800)
    - IBAN format (CZ6508000000192000145399)
    
    Returns:
        Tuple of (display_format, iban) where:
        - display_format: The user-friendly display format
        - iban: The IBAN for payment systems (None if conversion fails)
    """
    if not account:
        return ("", None)
    
    account = account.strip()
    
    # Check if it's already an IBAN
    clean_account = account.replace(" ", "").upper()
    if clean_account.startswith("CZ") and len(clean_account) == 24:
        if is_valid_iban(clean_account):
            # It's a valid Czech IBAN, convert to display format
            czech_format = iban_to_czech_account(clean_account)
            # Format IBAN with spaces for readability
            formatted_iban = " ".join([clean_account[i:i+4] for i in range(0, len(clean_account), 4)])
            return (czech_format or formatted_iban, clean_account)
    
    # Try to parse as Czech bank account
    if "/" in account:
        iban = czech_account_to_iban(account)
        if iban:
            return (account, iban)
    
    # If it looks like a foreign IBAN, keep it as-is
    if is_valid_iban(clean_account):
        formatted_iban = " ".join([clean_account[i:i+4] for i in range(0, len(clean_account), 4)])
        return (formatted_iban, clean_account)
    
    # Return as-is if we can't parse it
    return (account, None)


def format_iban(iban: str) -> str:
    """Format an IBAN with spaces for readability."""
    if not iban:
        return ""
    iban = iban.replace(" ", "").upper()
    return " ".join([iban[i:i+4] for i in range(0, len(iban), 4)])
