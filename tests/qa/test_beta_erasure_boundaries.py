"""Opt-in privacy acceptance probes. Known gaps fail; no real stores touched."""
import json
import os
from pathlib import Path
from uuid import uuid4

import pytest
from app.ai.rag.schemas import IndexedDocument, RagCollection
from tests.qa.test_audit_regressions import audit_services as audit_services

pytestmark = pytest.mark.skipif(os.environ.get('ASSORTI_RUN_ERASURE_PROBES') != '1',
    reason='opt-in synthetic cross-process/historical erasure acceptance probes')


# The original regression now uses a genuinely shared temporary relational DB.
from tests.qa.test_durable_account_erasure import shared as shared


def test_deletion_prevents_other_process_from_republishing_snapshot(shared):
    from tests.qa.test_durable_account_erasure import (
        test_original_independent_process_cannot_retrieve_or_republish as verify,
    )
    verify(shared)


def test_historical_cleanup_acceptance_is_met_separately_from_current_deletion(audit_services):
    c = audit_services
    old_owner = uuid4()
    historical = c.root/'unopened-historical-copy.json'
    historical.write_text(json.dumps([IndexedDocument(id='synthetic-historical',user_id=old_owner,
        collection=RagCollection.WARDROBE_METADATA,text='Synthetic historical wardrobe').model_dump(mode='json')]))
    c.auth.delete_account(c.user)
    retained = bool(json.loads(historical.read_text()))
    result = {'current_account_deletion_completed':True,'historical_file_retained':retained,
              'historical_owner_has_no_current_account':True,'synthetic_data_only':True}
    (Path(os.environ.get('ASSORTI_QA_EVIDENCE_DIR', 'docs/qa/evidence/beta-e2e')) / 'historical.json').write_text(json.dumps(result,indent=2))
    assert not retained, 'Historical cleanup acceptance unmet: current-session deletion is not an orphan-purge process'
