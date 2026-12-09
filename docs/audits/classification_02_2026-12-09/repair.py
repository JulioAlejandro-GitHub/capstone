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
 from uuid import uuid4
 from app.repositories import cell_activation as repo
 new_version=str(uuid4())
 c.execute(text("""INSERT INTO model_versions(id,model_id,training_run_id,checkpoint_artifact_id,model_name,
 artifact_sha256,artifact_size_bytes,artifact_hash_reuse_justification,framework,framework_version,
 preprocessing_profile_snapshot,class_mapping,input_signature,output_signature,status,lineage_status,metadata)
 SELECT :new,model_id,training_run_id,checkpoint_artifact_id,model_name,artifact_sha256,artifact_size_bytes,
 :reason,framework,framework_version,CAST(:pre AS jsonb),class_mapping,CAST(:sig AS jsonb),output_signature,
 'candidate','resolved',metadata || CAST(:meta AS jsonb) FROM model_versions WHERE id=:old"""),
 {'new':new_version,'old':V,'pre':json.dumps(preprocessing),'sig':json.dumps(signature),
 'reason':'CLASSIFICATION-01: metadata-only successor; identical TRAIN-owned checkpoint',
 'meta':json.dumps({'supersedes_model_version_id':V,'contract_repair':'CLASSIFICATION-01'})})
 binding={'model_version_id':new_version,'checkpoint_artifact_id':before.checkpoint_artifact_id,
          'sha256':before.checkpoint_sha256,'bytes':before.checkpoint_size_bytes}
 stored=repo.assessment_contract(c,before.source_evaluation_attempt_id)
 new_deployment=repo.create_deployment(c,binding,before.source_evaluation_attempt_id,stored['decision'],contract,'codex-authorized-user')
 repo.publish_assessment(c,T,binding,before.source_evaluation_attempt_id,'malaria','codex-authorized-user','CLASSIFICATION-01 contract repair')
 snapshot={'production_model_id':new_deployment,'model_registry_id':new_version,
 'checkpoint_artifact_id':before.checkpoint_artifact_id,'checkpoint_sha256':before.checkpoint_sha256}
 # Validate successor while still pending; activation is atomic with the checks.
 rows=resolver._fetch_candidates(connection=c)
 # Fetch against publication and pending deployment explicitly.
 publication=c.execute(text('select id from stage2_model_publications where model_version_id=:v and is_active'),{'v':new_version}).scalar_one()
 snapshot['stage2_publication_id']=str(publication)
 candidate=resolver._safe_validate(resolver._fetch_candidates(snapshot=snapshot,connection=c)[0],require_active=False)
 CellActivationService._smoke(resolver.load(candidate),candidate)
 repo.activate_deployment(c,new_deployment,'codex-authorized-user','CLASSIFICATION-01 contract repair')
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
