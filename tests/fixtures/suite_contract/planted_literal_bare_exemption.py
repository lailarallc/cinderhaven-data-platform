"""Planted: an exemption without its reason (lint 2)."""


def check(window_end_revenue_m):
    assert window_end_revenue_m >= 46.7  # contract: not a registry value --
