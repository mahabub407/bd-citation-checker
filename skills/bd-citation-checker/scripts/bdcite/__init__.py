"""bdcite: check the Bangladesh laws, sections and case reports cited in a legal draft.

    >>> from bdcite import check_text
    >>> report = check_text("Section 999 of the Penal Code, 1860")
    >>> report.count("error")
    1
"""
from .checker import Checker, Finding, Report, check_text
from .index import Act, ActIndex

__version__ = "0.1.0"
__all__ = ["Act", "ActIndex", "Checker", "Finding", "Report", "check_text", "__version__"]
