import unicodedata


def normalize(value: str) -> str:
    """Form used for keyword matching"""
    decomposed = unicodedata.normalize("NFD", value)
    no_accents = "".join(c for c in decomposed if unicodedata.category(c) != "Mn")
    folded = unicodedata.normalize("NFC", no_accents).casefold()
    return " ".join(folded.split())
