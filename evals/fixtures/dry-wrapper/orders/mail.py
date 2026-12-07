def normalize_email(value):
    return value.strip().lower()


def clean_email(value):
    return normalize_email(value)
