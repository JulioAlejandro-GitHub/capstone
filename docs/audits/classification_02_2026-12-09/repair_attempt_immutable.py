"""Explicit, guarded metadata repair authorized by CLASSIFICATION-01 follow-up.
Does not retry classification or edit historical run snapshots.
"""
import os,json
from sqlalchemy import create_engine,text
from starlette.requests import Request
from app.audit import record_event
from app.repositories.cell_activation import preprocessing_snapshot,input_signature,lock_selection
from app.services.productive_model import ProductiveModelResolver
from app.services.cell_activation import CellActivationService
T='33348978-9acf-4fb6-a1da-fefe0aa6f3be';V='695ce57d-6504-425e-ac41-050b2ec57f1d';D='4dcd7189-f359-4e45-81ab-5155142c372c'
engine=create_engine(os.environ['DATABASE_URL']);resolver=ProductiveModelResolver(engine=engine)
with engine.begin() as c:
 lock_selection(c,'malaria')
 rows=resolver._fetch_candidates(connection=c);assert len(rows)==1
 before=resolver._safe_validate(rows[0],require_active=True)
 assert (before.source_training_run_id,before.model_version_id,before.deployment_id)==(T,V,D)
 canonical=c.execute(text('select canonical_configuration from run_configurations where run_id=:t'),{'t':T}).scalar_one()
 contract=json.loads(canonical)['input_contract']
 assessment=c.execute(text("select i.identity->'model'->'input_contract' from assessment_attempts a join assessment_identities i on i.id=a.identity_id where a.id=:a"),{'a':before.source_evaluation_attempt_id}).scalar_one()
 assert assessment==contract
 old_signature=before.input_signature;old_preprocessing=before.preprocessing
 assert old_signature=={'shape':contract['shape']}
 assert old_preprocessing==contract['external']
 signature=input_signature(contract);preprocessing=preprocessing_snapshot(contract)
 # Test the corrected snapshot in memory before touching metadata.
 from dataclasses import replace
 proposed=replace(before,input_signature=signature,preprocessing=preprocessing)
 CellActivationService._smoke(resolver.load(proposed),proposed)
 c.execute(text('update model_versions set input_signature=CAST(:sig AS jsonb),preprocessing_profile_snapshot=CAST(:pre AS jsonb) where id=:v'),{'v':V,'sig':json.dumps(signature),'pre':json.dumps(preprocessing)})
 c.execute(text('update deployed_model_versions set preprocessing_profile_snapshot=CAST(:pre AS jsonb) where id=:d'),{'d':D,'pre':json.dumps(preprocessing)})
 after=resolver._safe_validate(resolver._fetch_candidates(connection=c)[0],require_active=True)
 CellActivationService._smoke(resolver.load(after),after)
 record_event(event_type='scientific.model.input_contract.repaired',action='repair',principal=None,
  request=Request({'type':'http','method':'POST','path':'/maintenance/classification-01-contract-repair','headers':[],'path_params':{}}),
  success=True,connection=c,resource_type='model_version',resource_id=V,
  before_state={'input_signature':old_signature,'preprocessing':old_preprocessing},
  after_state={'input_signature':signature,'preprocessing':preprocessing},
  metadata={'authorization':'Usuario: Ejecuta la correccion propuesta','training_run_id':T,'deployment_id':D,'checkpoint_sha256':before.checkpoint_sha256,'historical_snapshots_modified':False})
 print(json.dumps({'status':'validated_pending_commit','version':V,'deployment':D,'checkpoint_sha256':after.checkpoint_sha256,'input_signature':after.input_signature}))
print('COMMITTED')
