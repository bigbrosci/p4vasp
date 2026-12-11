"""p4vasp-py3 release version: the single source of the version number.

Semantic Versioning (MAJOR.MINOR.PATCH). Until the user releases 1.0.0 the
version is '1.0.0-dev' with no release date; changes collect under
[Unreleased] in CHANGELOG.md at the repository root.
"""
VERSION = '1.0.0-dev'
RELEASE_DATE = None   # 'YYYY-MM-DD' once released


def version_text():
    return 'p4vasp %s (%s)' % (VERSION, RELEASE_DATE or 'pre-release')
