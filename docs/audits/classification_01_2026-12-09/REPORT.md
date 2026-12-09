# CLASSIFICATION-01 — Causa raíz de fallo Custom CNN

2026-12-09, America/Santiago. Investigación terminada; corrección y recuperación **no ejecutadas**. Único cambio del workspace: esta carpeta. Todas las conexiones de investigación usan `default_transaction_read_only=on`; no se modificó modelo activo, registros, código funcional ni calidad.

## Conclusión

El classification run `fdd2a825-6a93-4d67-b0c2-81ac3fee3cd1` seleccionó inequívocamente **Custom CNN del TRAIN33348978-9acf-4fb6-a1da-fefe0aa6f3be**, no BioMedCLIP. Conserva snapshot y falla con `MODEL_INPUT_SIGNATURE_SNAPSHOT_CONFLICT`. La firma publicada es `{"shape":[null,200,200,3]}`: **falta `dtype`**. El contrato original de entrenamiento sí declara `float32`.

La causa de origen está en la serialización de la publicación por evaluación: `backend_api/app/repositories/cell_activation.py:34` guarda solo `shape` para Keras y `contract['external']` como preprocessing, descartando el contrato completo. El resolver productivo inicial valida dimensiones y modo, pero no exige dtype. La prueba de activación usa ceros float32 y verifica forma/rango de salida; no ejecuta el validador estricto que se usa después al clasificar crops. Por ello puede activar una publicación que no es resoluble por el consumidor real.

No es falta de capacidad de Custom CNN, no hay dependencia residual de BioMedCLIP en el snapshot fallido y no es una regresión del control de calidad. Existen fallos idénticos desde octubre y éxitos históricos Custom CNN con dtype explícito.

## Identidades y secuencia temporal

Todos los IDs solicitados quedan relacionados en [case_timeline.json](case_timeline.json) y [case_resources.json](case_resources.json): batch `a2988522…`, image `b8525184…`, analysis `89a1905d…`, queue `0e0d85d8…`, detection `ba52d8ac…`, classification `fdd2a825…`. La imagen del caso se llama **IMG_20150608_162835.jpg**,5312×2988, SHA `f8eddda2a415e0dcb9ca3ba271d239d1e8ad6aa3b348b9e57a158cc78f853768`; no se debe confundir con las dos adjuntas de IMG-FROTIS-01/02.

Horas locales Santiago (UTC−3):

| Evento | Hora |
|---|---|
| TRAIN seleccionado inicia |2026-10-28 17:46:53|
| TRAIN termina completed |2026-10-28 18:04:00|
| Custom CNN se publica; BioMedCLIP se desactiva |2026-12-09 09:17:38.726573|
| Classification creado |2026-12-09 09:21:42.616099|
| Classification iniciado |2026-12-09 09:21:42.852494|
| Fallo del contrato |2026-12-09 09:21:42.855008|

La evidencia JSON conserva timestamps originales UTC. Publicación activa `632228d3-f59d-4934-b593-f7efe1c44920`; deployment `4dcd7189-f359-4e45-81ab-5155142c372c`, slot `stage2/default`; model version `695ce57d-6504-425e-ac41-050b2ec57f1d`; artefacto `6d489084-a2b2-55ca-8ed0-1385697fbea5`. El resolver recién instanciado devuelve las mismas identidades: no hace falta atribuirlo a caché viejo. La versión tiene `version_number=null` y `framework_version=null`; no se inventaron esos valores. La identidad estable es el UUID/checkpoint SHA.

El run tiene247 entradas elegibles y0 procesadas; no existen predicciones asociadas al intento fallido. Se conservaron los eventos created/started/failed y el snapshot de contrato/modelo.

## Error exacto y momento del fallo

Endpoint: `POST /api/v1/cell-classification/classification-runs`, `routes/cell_classification.py:74`, que llama `CellClassificationService.execute_classification`.

Secuencia en `services/cell_classification.py:2227`: cargar checkpoint → `_validate_loaded_model_contract` → `_resolved_input_contract` → `resolve_checkpoint_input`. Este último, `malaria_dl_local_project/src/malaria_dl/data/input_contract.py:162`, comprueba:

```python
signature.get('dtype') != c['dtype']
```

Aquí `None != 'float32'`. Se lanza `InputContractError('INPUT_SIGNATURE_SNAPSHOT_CONFLICT')`; `cell_classification.py:1591` lo envuelve en `CellClassificationError(409, 'El contrato de entrada del modelo publicado no es resoluble.', 'MODEL_INPUT_SIGNATURE_SNAPSHOT_CONFLICT')`.

El fallo es **posterior a cargar el checkpoint y anterior a transformar los crops para inferencia**. La ausencia del evento model.loaded no prueba que la carga no ocurrió: se registra después de validar el contrato. En el flujo real sí puede haber acceso previo a recortes para comprobar elegibilidad, integridad y dimensiones (`cell_classification.py:950–983`); no es correcto afirmar que el fallo precede a toda lectura de crops.

[reproduction.json](reproduction.json) conserva el traceback original de resolución y el de validación del modelo cargado, no un traceback operativo inventado. [evidence.json](evidence.json) conserva el error/eventos operativos; la BD no almacena el stack completo de ese intento.

## TRAIN y checkpoint

TRAIN `custom_cnn:sgd:seed47`, estado completed,23 épocas, dataset `d8c0cab5-09dd-597f-9de7-7ca01aee2ec2`. Arquitectura `custom_cnn`, SGD con LR0,001, momentum0,9, seed47, batch32, sin pesos preentrenados, sin fine tuning. Configuración canónica y su hash están conservados en `run_configurations`, incluyendo el contrato `malaria_input_v1`, adapter1.0. [custom_cnn_training_contract.json](custom_cnn_training_contract.json).

Checkpoint seleccionado: `outputs/campaign_runs/33348978-9acf-4fb6-a1da-fefe0aa6f3be/epoch_11.keras`. El artefacto conserva su ruta host absoluta y el resolver la remapea al montaje `/app/malaria_dl_local_project/…`.3456430 bytes; SHA `8eeb5443bafa88e7a2b9ca69e071631fb54503dc3e08896f2c06f124e2f88d27`. Carga real mediante `ProductiveModelResolver.load` con verificación de bytes y copia temporal: correcta. El ZIP Keras registra Keras3.15.1; no se confunde ese dato con el framework_version ausente del registro publicado. Configuración y metadata internas del checkpoint están en reproduction.json.

El entrenamiento sí contiene evidencia suficiente del contrato determinista y el checkpoint es utilizable. No se reprodujo entrenamiento ni se verificó ejecución muestra por muestra de las23 épocas. Las augmentations de entrenamiento no se trasladan a inferencia.

## Matriz de contratos

| Campo | Entrenamiento acreditado | Publicación / snapshot fallido | Resolución |
|---|---|---|---|
| Dimensiones |200×200×3|200×200×3|Correctas; no224|
| Layout |NHWC; crop HWC antes del batch|Shape NHWC implícito|Correcto en experimento canónico|
| Dtype |float32|**Ausente** en input_signature|Primer error estricto|
| Decoder/color |tf_decode_image_rgb_v1, RGB3|Contrato completo no guardado; mode RGB externo|Derivación legacy en consumidor|
| Rango fuente |0–255|No explícito|Contrato TRAIN acredita fuente|
| Resize |TensorFlow bilinear, antialias=false|No explícito|Contrato derivado coincide en esta prueba|
| Normalización |rescale_0_1 externa en loader|Mode rescale_0_1 explícito|Coincide; no es supuesto genérico|
| Preprocessing interno |none|null/ausente en publicación|Contrato TRAIN y modelo validados|
| Salida |float32 [null,1], sigmoid, probability_parasitized|Coincidente|Salida aislada válida|
| Clases |0 uninfected,1 parasitized, positiva1|Coincidente|Correcto|
| Adapter/version |custom_cnn,1.0|Arquitectura guardada; full contract ausente|Se deriva legacy_publication_v1 si falta contrato|

[input_contract_comparison.json](input_contract_comparison.json) conserva los valores fuente; `resolved=null` significa que la resolución productiva abortó, no que no exista evidencia del valor de entrenamiento.

La publicación no está correctamente formada para su consumidor estricto aunque su checkpoint y selección sean correctos. `register_evidence` guarda solo `contract['external']`; `create_deployment` hace lo mismo. No basta con que un smoke de predicción pase.

## Reproducción aislada

Se ejecutaron `collect.py` y `reproduce.py` mediante `docker exec -i capstone_backend python`, con motores SQL en READ ONLY, sin endpoints mutantes. Resolución TRAIN/modelo/versión/publicación: correcta. Resolución del contrato publicado: falla reproduciblemente. Carga del checkpoint: correcta. Validación estricta del modelo cargado contra publicación: reproduce la misma excepción.

Experimento diagnóstico posterior, **solo en memoria**: recuperar el contrato completo de la configuración canónica TRAIN, formar firma con su shape y dtype explícitos, usar `resolve_checkpoint_input` y `validate_model_input`, transformar un crop existente con `transform_bytes`, añadir eje batch y ejecutar modelo con `training=False`. No se cambió el contrato productivo ni se introdujo un valor arbitrario.

Resultado: input `[1,200,200,3]`,float32, rango observado0,510667–0,939597; output `[1,1]`, valor0,0533736795, finito y entre0 y1. Es una comprobación técnica, sin interpretación clínica y sin persistencia. La prueba demuestra que no es necesario reentrenar para resolver este error. Logs TensorFlow: [reproduction.log](reproduction.log).

## Recortes e historial

Detection run `ba52d8ac…`: completed_with_warnings,247 detecciones y247 crops. Se verificaron todos: existencia física, tamaño de archivo, checksum, dimensiones, PNG RGB y asociación a la imagen del caso. [crop_validation.json](crop_validation.json). No se repitió segmentación ni se regeneraron archivos.

El TRAIN seleccionado aparece en4 clasificaciones fallidas y ninguna exitosa en los32 registros actuales consultados. Otra Custom CNN, TRAIN `bbbd5b60-afaa-4034-a504-a60ed642aafe`, tiene7 fallos iguales desde2026-10-08 y6 éxitos posteriores. Sus snapshots fallidos omiten dtype; los exitosos lo incluyen como float32, incluso con el mismo deployment. Esto acredita coexistencia histórica de contratos distintos; no acredita por sí solo quién reparó el metadato ni qué código corría en cada fecha.

Otras versiones publicadas por este mecanismo (`densenet121`, `vgg16`, otra `custom_cnn`) también carecen de dtype. Son susceptibles al mismo guard estricto; no se afirma que se haya ejecutado reproducción individual de todas. BioMedCLIP usa `pytorch_openclip` y su transformación específica, evita esta ruta de validación Keras y conserva entradas224. Existen clasificaciones exitosas BioMedCLIP. El resolver soporta ambos frameworks mediante ramas explícitas, sin dependencia del modelo previamente activo. Comparación de versiones/publicaciones completa: [publication_resolution.json](publication_resolution.json).

## Relación con calidad y prevención

IMG-FROTIS-02 no cambia `cell_activation`, `productive_model`, `cell_classification` ni `input_contract`. El error idéntico ya está registrado en octubre. El cambio a una nueva publicación Keras incompleta vuelve a exponer el defecto; que calidad permita llegar a clasificación no convierte el fallo contractual en regresión de calidad. No se propone revertirlo.

La activación ya verifica TRAIN/evaluación elegibles, binding/checkpoint, integridad, dimensiones y salida de una predicción sobre ceros, todo dentro de su transacción. La carencia concreta es **no validar la resolubilidad del contrato serializado mediante el mismo camino de clasificación**, ni transformar un crop de prueba con ese contrato antes de activar. El paso `_smoke` en `services/cell_activation.py:61` no llama `_resolved_input_contract`/`resolve_checkpoint_input`.

## Corrección mínima propuesta, sin implementar

1. Corregir la serialización de la ruta de activación por evaluación: conservar el contrato completo congelado y una input_signature con dtype acreditado, además de shape. No usar defaults de otra arquitectura.
2. Antes de activar, validar el contrato que realmente se persistirá con el mismo validador del consumidor y modelo cargado, incluyendo transformación y salida de una muestra controlada. El smoke de ceros por sí solo no basta.
3. Para la publicación actual, preparar una operación gobernada y auditable basada en el contrato TRAIN/assessment ya existente. Elegir reparación explícita o publicación sucesora según política de inmutabilidad vigente; no actualizar directamente snapshots de clasificaciones históricas ni realizar un UPDATE masivo. La corrección de esta investigación permanece pendiente de aprobación.
4. No relajar la exigencia de dtype ni añadir fallback silencioso al resolver. No cambiar pesos, normalización, tamaño ni umbral calibrado0,08004379272460938.

Plan de pruebas: round-trip TRAIN→publicación→resolver para Custom CNN; fallo atómico si falta/conflicta dtype; rechazo de shape/preprocessing/clases incompatibles; activación con contrato completo sin cambiar matemáticas; cobertura Keras/VGG/DenseNet y ramas OpenCLIP; checksum/missing artifact; prueba real sobre crop con salida válida; cache con identidad de versión/checksum; preservación de snapshots y publicación activa previa si falla la validación.

## Recuperación propuesta, sin ejecutar

No reabrir el run fallido ni sustituir analysis/detection. Después de corregir y validar publicación, invocar por acción explícita el endpoint existente con `detection_run_id=ba52d8ac…`. `cell_classification.py:1369–1405` busca fallidos equivalentes y crea **nuevo classification run** con `retry_of_run_id` cuando coinciden deployment, versión, checksum, inference_version y manifest. El fallido permanece intacto. Si se usa deployment sucesor, esa equivalencia puede no encontrar el run anterior: hay que preservar la relación explícita mediante el contrato gobernado apropiado antes de ejecutar, sin prometer retry_of automático entre deployments distintos.

Verificar antes247 inputs y0 predicciones del intento fallido; conservar batch, imagen, analysis, detection y crops; después verificar nuevo snapshot, conteos terminales, referencias y ausencia de duplicados. Los runs activos/completados equivalentes se reutilizan mediante idempotencia existente. No se ejecutó el reintento operativo.

## Evidencia y alcance

[root_cause.json](root_cause.json), [case_timeline.json](case_timeline.json), [readonly_queries.sql](readonly_queries.sql), scripts y evidencias de esta carpeta. Las primeras consultas exploratorias detectaron nombres de tablas no vigentes para batch/queue; se corrigieron a `image_ingestion_batches` y `quality_assessment_queue_items`, consultadas en case_resources.json. No se ocultaron esos errores de descubrimiento en evidence.json.

No se inspeccionaron datasets masivamente ni TEST, no se alteraron publicaciones y no se escribieron predicciones. El stack obtenido es de reproducción actual; las causas históricas se comparan por snapshots/códigos, sin inventar traces históricos. Las propuestas requieren aprobación antes de modificar el sistema.
