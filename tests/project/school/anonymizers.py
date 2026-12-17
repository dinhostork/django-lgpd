from django_lgpd import anon


class Fake(anon.Anonymizer):
    """Stand-in for the anonymisers that the package will provide."""


CPF = Fake()
NAME = Fake()
EMAIL = Fake()
TEXT = Fake()
