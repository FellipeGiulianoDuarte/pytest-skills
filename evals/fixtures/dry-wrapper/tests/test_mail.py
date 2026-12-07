from orders.mail import clean_email, normalize_email
from orders.mail_copy import normalize_email as other


def test_both_normalizers():
    assert normalize_email(" A@B.COM ") == "a@b.com"
    assert clean_email(" A@B.COM ") == "a@b.com"
    assert other(" A@B.COM ") == "a@b.com"
