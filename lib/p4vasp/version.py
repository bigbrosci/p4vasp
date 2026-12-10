"""p4vasp-py3 release version: the single source of the version number.

Semantic Versioning (MAJOR.MINOR.PATCH); every published update bumps it.
Rules and history: CHANGELOG.md at the repository root.
"""
VERSION = '1.1.0'
RELEASE_DATE = '2026-12-10'


def version_text():
    return 'p4vasp %s (%s)' % (VERSION, RELEASE_DATE)
