"""Same names as cryptography.exceptions, so `except InvalidSignature` reads the same."""


class InvalidSignature(Exception):
    pass


class InvalidTag(Exception):
    pass


class InvalidKey(Exception):
    pass
