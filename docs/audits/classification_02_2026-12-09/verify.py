import os,json,hashlib
from pathlib import Path
from sqlalchemy import create_engine,text
from app.services.productive_model import ProductiveModelResolver
from app.services.cell_classification import CellClassificationService
from app.services.cell_activation import CellActivationService
from src.malaria_dl.data.input_contract import transform_bytes
engine=create_engine(os.environ['DATABASE_URL'],connect_args={'options':'-c default_transaction_read_only=on'})
r=ProductiveModelResolver(engine=engine);resolved=r.resolve();contract=CellClassificationService._resolved_input_contract(resolved)
model=r.load(resolved);CellActivationService._smoke(model,resolved)
with engine.connect() as c:
 crop=c.execute(text("select cr.* from cell_crops cr join cell_detections d on d.id=cr.cell_detection_id where d.detection_run_id='ba52d8ac-31ff-4b59-b912-87b4b398aa50' order by d.cell_index limit 1")).mappings().one()
 failed=c.execute(text("select status,error_code,model_snapshot from cell_classification_runs where id='fdd2a825-6a93-4d67-b0c2-81ac3fee3cd1'")).mappings().one()
 c.rollback()
data=(Path(os.environ['STORAGE_ROOT'])/crop['relative_storage_key']).read_bytes();assert hashlib.sha256(data).hexdigest()==crop['sha256']
a=transform_bytes(data,contract).numpy()[None,...];value=model(a,training=False).numpy()
print(json.dumps({'status':'PASS','deployment_id':resolved.deployment_id,'model_version_id':resolved.model_version_id,'train':resolved.source_training_run_id,'contract':contract,'provenance':resolved.deployment_metadata.get('input_contract_resolution'),'crop_id':str(crop['id']),'input_shape':a.shape,'output':value.tolist(),'historical_run_status':failed['status'],'historical_error_code':failed['error_code'],'historical_signature':failed['model_snapshot']['input_signature'],'persisted_predictions':False},default=str,indent=2))
