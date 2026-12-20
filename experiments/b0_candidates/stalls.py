"""Harness test: a rule that never returns. It must time out."""


def rank(f):
    while True:
        pass
