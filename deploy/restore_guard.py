"""Restore activation is blocked until authoritative off-host erasure exists.

A local snapshot, UUID list or operator boolean is NOT deletion authority.
This module deliberately offers no success/bypass flag or pretend journal.
"""


class RestoreBlocked(RuntimeError):
    pass


def require_restore_authority():
    raise RestoreBlocked('durable_deletion_journal_unavailable')
