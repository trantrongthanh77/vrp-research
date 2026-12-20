"""Charge driving and service seconds as well as meters, at a driver wage."""


def rank(f):
    return f["cost"] + 15 * f["delta_s"]  # about 54,000 ₫ per hour
