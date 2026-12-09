"""Read-only reproduction; alternate signatures exist only in memory."""
import os,json,traceback,hashlib,zipfile
from pathlib import Path
from sqlalchemy import create_engine,text
from app.services.productive_model import ProductiveModelResolver
from app.services.cell_classification import CellClassificationService
engine=create_engine(os.environ['DATABASE_URL'],connect_args={'options':'-c default_transaction_read_only=on'})
r=ProductiveModelResolver(engine=engine);resolved=r.resolve();out={'steps':[]}
with engine.connect() as c:
 row=c.execute(text("select canonical_configuration from run_configurations where run_id='33348978-9acf-4fb6-a1da-fefe0aa6f3be'")).scalar_one();canonical=json.loads(row);contract=canonical['input_contract']
 crop=c.execute(text("select c.* from cell_crops c join cell_detections d on d.id=c.cell_detection_id where d.detection_run_id='ba52d8ac-31ff-4b59-b912-87b4b398aa50' order by d.cell_index limit 1")).mappings().one();c.rollback()
out['steps'].append({'step':'publication_resolution','status':'PASS','train':resolved.source_training_run_id})
try:CellClassificationService._resolved_input_contract(resolved)
except Exception:out['steps'].append({'step':'published_contract','status':'FAIL','traceback':traceback.format_exc()})
try:
 model=r.load(resolved);out['steps'].append({'step':'checkpoint_load','status':'PASS','inputs':str(model.input_shape),'outputs':str(model.output_shape)})
 try:CellClassificationService._validate_loaded_model_contract(model,resolved)
 except Exception:out['loaded_contract_traceback']=traceback.format_exc()
 from src.malaria_dl.data.input_contract import resolve_checkpoint_input,validate_model_input,transform_bytes
 # Reproduce with the TRAIN's complete immutable contract, not defaults.
 signature={'shape':contract['shape'],'dtype':contract['dtype']}
 full={'mode':contract['external']['mode'],'input_contract':contract}
 verified=resolve_checkpoint_input(full,signature,contract['output'],contract['label_mapping'],architecture='custom_cnn')
 validate_model_input(model,verified)
 data=(Path(os.environ['STORAGE_ROOT'])/crop['relative_storage_key']).read_bytes();assert hashlib.sha256(data).hexdigest()==crop['sha256']
 batch=transform_bytes(data,verified)
 import numpy as np
 # transform_bytes returns one HWC crop; add only the batch axis.
 a=np.asarray(batch);a=a[None,...] if a.ndim==3 else a
 prediction=np.asarray(model(a,training=False))
 out['canonical_experiment']={'contract':verified,'input_shape':list(a.shape),'input_dtype':str(a.dtype),'input_min':float(a.min()),'input_max':float(a.max()),'output_shape':list(prediction.shape),'output':prediction.tolist(),'output_finite':bool(np.isfinite(prediction).all()),'range_valid':bool(((prediction>=0)&(prediction<=1)).all()),'crop_id':str(crop['id']),'persisted':False}
except Exception:out['checkpoint_or_inference_traceback']=traceback.format_exc()
with zipfile.ZipFile(resolved.checkpoint_path) as z:
 out['keras_metadata']=json.loads(z.read('metadata.json'))
 out['keras_config']=json.loads(z.read('config.json'))
print(json.dumps(out,default=str,indent=2))
