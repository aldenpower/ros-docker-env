import sys


def eprint(*args, **kwargs):
    """Print to standard error, resolved at call time so redirects apply."""
    print(*args, file=sys.stderr, **kwargs)
