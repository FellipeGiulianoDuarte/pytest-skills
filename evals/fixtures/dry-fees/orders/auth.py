def session_is_active(token):
    return token.strip() == "ok"


def token_is_active(token):
    return token == "ok"
