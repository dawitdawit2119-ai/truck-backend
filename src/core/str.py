import re


def add_space_between_camel_cast(text: str) -> str:
    return re.sub(r"([a-z])([A-Z])", r"\1 \2", text)


def normalize_whitespace(string: str) -> str:
    return " ".join(string.strip().split())
