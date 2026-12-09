BEGIN READ ONLY;
-- classification
select * from cell_classification_runs where id='fdd2a825-6a93-4d67-b0c2-81ac3fee3cd1';
-- events
select * from cell_classification_events where classification_run_id='fdd2a825-6a93-4d67-b0c2-81ac3fee3cd1' order by created_at;
-- training
select * from runs where id='33348978-9acf-4fb6-a1da-fefe0aa6f3be';
-- configuration
select * from run_configurations where run_id='33348978-9acf-4fb6-a1da-fefe0aa6f3be';
-- versions
select * from model_versions where training_run_id='33348978-9acf-4fb6-a1da-fefe0aa6f3be';
-- model
select * from models where id=(select model_id from runs where id='33348978-9acf-4fb6-a1da-fefe0aa6f3be');
-- artifacts
select * from artifacts where run_id='33348978-9acf-4fb6-a1da-fefe0aa6f3be';
-- publications
select * from stage2_model_publications order by published_at;
-- deployments
select * from deployed_model_versions where environment='stage2' order by deployed_at;
-- publication_events
select * from stage2_model_publication_events order by event_at;
-- detection
select * from cell_detection_runs where id='ba52d8ac-31ff-4b59-b912-87b4b398aa50';
-- crops
select c.*,d.microscopy_image_id,d.detection_run_id from cell_crops c join cell_detections d on d.id=c.cell_detection_id where d.detection_run_id='ba52d8ac-31ff-4b59-b912-87b4b398aa50' order by d.cell_index;
-- history
select id,model_name,status,error_code,production_model_id,stage2_publication_id,model_snapshot,retry_of_run_id,created_at,completed_at from cell_classification_runs order by created_at;
-- prediction_counts
select prediction_status,count(*) from cell_predictions where classification_run_id='fdd2a825-6a93-4d67-b0c2-81ac3fee3cd1' group by prediction_status;
-- analysis
select * from microscopy_analysis_runs where id='89a1905d-29dc-4103-9191-932d72facb06';
-- queue
select * from quality_assessment_queue_items where id='0e0d85d8-e517-46e9-b6de-ce13d1bf4799';
ROLLBACK;
