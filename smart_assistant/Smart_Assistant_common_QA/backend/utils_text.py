# backend/utils_text.py

from typing import Optional

def safe_truncate(text: Optional[str], max_len: int = 300) -> str:
    if not text:
        return ""
    if len(text) <= max_len:
        return text
    return text[:max_len] + "..."
