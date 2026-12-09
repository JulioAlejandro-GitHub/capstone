import os,json,hashlib,traceback,io
from pathlib import Path
from sqlalchemy import create_engine,text
T='33348978-9acf-4fb6-a1da-fefe0aa6f3be'; C='fdd2a825-6a93-4d67-b0c2-81ac3fee3cd1';D='ba52d8ac-31ff-4b59-b912-87b4b398aa50'
engine=create_engine(os.environ['DATABASE_URL'],connect_args={'options':'-c default_transaction_read_only=on'})
queries={
 'classification':f"select * from cell_classification_runs where id='{C}'",
 'events':f"select * from cell_classification_events where classification_run_id='{C}' order by created_at",
 'training':f"select * from runs where id='{T}'",
 'configuration':f"select * from run_configurations where run_id='{T}'",
 'versions':f"select * from model_versions where training_run_id='{T}'",
 'model':f"select * from models where id=(select model_id from runs where id='{T}')",
 'artifacts':f"select * from artifacts where run_id='{T}'",
 'publications':"select * from stage2_model_publications order by published_at",
 'deployments':"select * from deployed_model_versions where environment='stage2' order by deployed_at",
 'publication_events':"select * from stage2_model_publication_events order by event_at",
 'detection':f"select * from cell_detection_runs where id='{D}'",
 'crops':f"select c.*,d.microscopy_image_id,d.detection_run_id from cell_crops c join cell_detections d on d.id=c.cell_detection_id where d.detection_run_id='{D}' order by d.cell_index",
 'history':"select id,model_name,status,error_code,production_model_id,stage2_publication_id,model_snapshot,retry_of_run_id,created_at,completed_at from cell_classification_runs order by created_at",
 'prediction_counts':f"select prediction_status,count(*) from cell_predictions where classification_run_id='{C}' group by prediction_status",
 'analysis':"select * from microscopy_analysis_runs where id='89a1905d-29dc-4103-9191-932d72facb06'",
 'queue':"select * from quality_assessment_queue where id='0e0d85d8-e517-46e9-b6de-ce13d1bf4799'"
}
out={}
with engine.connect() as c:
 for k,q in queries.items():
  try:out[k]=[dict(r) for r in c.execute(text(q)).mappings()]
  except Exception as e:out[k]={'error':type(e).__name__};c.rollback()
 c.rollback()
# Verify crops without modifying them.
from PIL import Image
crop_checks=[]
for r in out['crops']:
 p=Path(os.environ['STORAGE_ROOT'])/r['relative_storage_key']
 try:
  data=p.read_bytes()
  with Image.open(io.BytesIO(data)) as im:
   crop_checks.append({'id':r['id'],'exists':True,'checksum_ok':hashlib.sha256(data).hexdigest()==r['sha256'],'size_ok':len(data)==r['file_size_bytes'],'dimensions_ok':im.size==(r['width_px'],r['height_px']),'format':im.format,'mode':im.mode,'path':str(p)})
 except Exception as e:crop_checks.append({'id':r['id'],'error':str(e)})
out['crop_validation']=crop_checks
from app.services.productive_model import ProductiveModelResolver
from app.services.cell_classification import CellClassificationService
try:
 resolved=ProductiveModelResolver(engine=engine).resolve()
 out['resolved']={k:str(v) if isinstance(v,Path) else v for k,v in vars(resolved).items()}
 try:out['resolved_contract']=CellClassificationService._resolved_input_contract(resolved)
 except Exception:out['contract_traceback']=traceback.format_exc()
except Exception:out['resolver_traceback']=traceback.format_exc()
print(json.dumps(out,default=str,indent=2))
print('',file=__import__('sys').stderr)
