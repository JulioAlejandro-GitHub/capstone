"""Read-only verification of the actual checkpoint; no publications or scientific runs."""
from uuid import UUID
import hashlib
from types import SimpleNamespace
from sqlalchemy import text
from app.db import read_only_transaction
from app.services.cell_activation import CellActivationService
from app.services.productive_model import ProductiveModelResolver
from src.malaria_dl.governance.services.deployment_service import _project_path


def test_real_selected_checkpoint_loads_without_registering_or_activating():
    with read_only_transaction('malaria') as c:
        binding = c.execute(text("""SELECT i.identity->'model' FROM assessment_attempts a
          JOIN assessment_identities i ON i.id=a.identity_id
          WHERE a.id=:id AND a.state='verified'"""),
          {'id': UUID('dded6222-12ae-407a-82c6-601e265e3f7d')}).scalar_one()
    path = _project_path(binding['path'])
    assert path.stat().st_size == binding['bytes']
    assert hashlib.sha256(path.read_bytes()).hexdigest() == binding['sha256']
    resolver = ProductiveModelResolver()
    contract = binding['input_contract']
    shape = contract['shape']
    resolved = SimpleNamespace(checkpoint_path=path, checkpoint_size_bytes=binding['bytes'],
        checkpoint_sha256=binding['sha256'], input_height=shape[1], input_width=shape[2],
        input_channels=shape[3], output_signature=contract['output'])
    from app.repositories.cell_activation import preprocessing_snapshot, input_signature
    resolved.framework = 'keras'
    resolved.architecture = contract['architecture']
    resolved.preprocessing = preprocessing_snapshot(contract)
    resolved.input_signature = input_signature(contract)
    resolved.label_mapping = contract['label_mapping']
    model = resolver._load_verified_copy(resolved)
    CellActivationService._validate_model_contract_and_inference(model, resolved)


def test_active_contract_resolves_from_verified_evidence_without_mutation():
    from app.services.cell_classification import CellClassificationService
    from app.services.productive_model import ProductiveModelError
    import copy
    import pytest
    with read_only_transaction('malaria') as c:
        resolver=ProductiveModelResolver()
        rows=resolver._fetch_candidates(connection=c)
        if len(rows)!=1 or rows[0].get('model_name')!='custom_cnn':
            pytest.skip('Requires active Custom CNN reproduction case')
        row=rows[0]
        resolved=resolver._safe_validate(row,require_active=True)
        assert CellClassificationService._resolved_input_contract(resolved)['dtype']=='float32'
        if 'dtype' not in row['input_signature']:
            assert resolved.deployment_metadata['input_contract_resolution']['source']=='verified_assessment'
            wrong=copy.deepcopy(row)
            wrong['assessment_model']['sha256']='0'*64
            with pytest.raises(ProductiveModelError):resolver._safe_validate(wrong,require_active=True)
