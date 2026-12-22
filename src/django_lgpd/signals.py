"""Signals of django_lgpd. Each is sent after the transaction of its action commits."""

from django.dispatch import Signal

# Sent with sender=ConsentRecord, record=<the ConsentRecord> and subject=<the data subject>.
consent_granted = Signal()
consent_revoked = Signal()
