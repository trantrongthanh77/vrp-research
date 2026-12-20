"""Harness test: a rule that fails. It must be counted, not dropped."""


def rank(f):
    return f["no_such_feature"]
