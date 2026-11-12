"""When each design technique became usable in all major browsers (Chrome, Edge, Firefox, Safari).

Dates are the month the last of those browsers shipped it unprefixed, i.e. the web-features "Baseline newly
available" date. They were written from memory on 12 Nov 2026 and are approximate to a few months; check
https://web-platform-dx.github.io/web-features-explorer/ before relying on any single one.

Only the status as of the forecast date is ever shown to a method, so a feature that reached all browsers
after that date reads as "not yet in all browsers", which is what a forecaster would have known.
"""
from datetime import date

ALL_BROWSERS = {
    'd_grid': date(2017, 10, 1),
    'd_tokens': date(2017, 4, 1),            # CSS custom properties
    'd_variable_font': date(2018, 9, 1),
    'd_sticky': date(2019, 9, 1),
    'd_dark_support': date(2020, 1, 1),      # prefers-color-scheme
    'd_fluid_type': date(2020, 4, 1),        # clamp()
    'd_aspect_ratio': date(2021, 9, 1),
    'd_layers': date(2022, 3, 1),            # @layer
    'd_container_queries': date(2023, 2, 1),
    'd_modern_color': date(2023, 5, 1),      # oklch(), color-mix(), color(display-p3)
    'd_has_selector': date(2023, 12, 1),
    'd_glass': date(2024, 9, 1),             # backdrop-filter unprefixed in Safari
    'd_modern_images': date(2024, 1, 1),     # AVIF; WebP was everywhere by 2020
    'd_scroll_motion': date(2025, 10, 1),    # view transitions (same document); scroll timelines later still
}


def status(fid, year):
    """'n/a' for facts that are not browser features, else how long it has worked everywhere at November `year`."""
    since = ALL_BROWSERS.get(fid)
    if since is None:
        return 'n/a'
    years = (date(year, 11, 1) - since).days / 365.25
    if years < 0:
        return 'not yet in all browsers'
    return 'in all browsers under 2 years' if years < 2 else 'in all browsers 2+ years'


def statuses(year):
    from .features import LABEL
    return {fid: status(fid, year) for fid in LABEL}
