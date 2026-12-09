# CLASSIFICATION-02 — Corrección implementada

2026-12-09, America/Santiago. Autorización: «Ejecuta la correccion propuesta».

## Resultado

Custom CNN del TRAIN33348978-9acf-4fb6-a1da-fefe0aa6f3be ya resuelve su contrato real y ejecuta inferencia aislada sobre un recorte existente del detection run ba52d8ac-31ff-4b59-b912-87b4b398aa50. La verificación usa el resolver productivo y su contrato devuelto, sin inyectar dimensiones/dtype ni reemplazarlo por el contrato de prueba anterior.

Entrada float32 [1,200,200,3]; salida [1,1] con0,0533736795, igual al experimento de auditoría. Mismos deployment, versión, TRAIN, checkpoint, normalización y umbral. [verification.json](verification.json).

## Cambios

-`backend_api/app/repositories/cell_activation.py`: firmas Keras nuevas incluyen dtype acreditado; preprocessing preserva el contrato completo validado. Las firmas OpenCLIP se conservan con su formato específico.
-`backend_api/app/services/cell_activation.py`: activación e idempotencia validan el contrato con el mismo servicio de clasificación, modelo cargado y transformación real de una imagen PNG sintética. La salida debe mantener forma, finitud y rango válidos antes de activar.
-`backend_api/app/services/productive_model.py`: consulta el binding de evaluación ya asociado a la publicación. Para la firma histórica Keras sin dtype, recupera exclusivamente el contrato congelado de esa evaluación verificada y exige coincidencia de TRAIN, SHA, bytes, shape, preprocessing y output. Registra en metadata runtime la procedencia `verified_assessment`, attempt y motivo. Las verificaciones existentes de estado y checksum físico siguen ejecutándose. No utiliza defaults ni datos de BioMedCLIP. Si hay conflicto, rechaza explícitamente.
-Pruebas de serialización/round-trip, rechazo de dtype ausente y validación antes de predict; actualización de fixtures al contrato completo; prueba READ ONLY sobre la publicación activa y rechazo si cambia el SHA del binding.

## Integridad de registros

Se exploró una reparación de metadatos en transacción. PostgreSQL rechazó modificar la versión gobernada por inmutabilidad. Se exploró una versión sucesora con el mismo artefacto: la unicidad `uq_model_versions_checkpoint_artifact` también la rechazó. Ambas transacciones hicieron rollback; no se deshabilitaron triggers, restricciones ni permisos. La implementación final respeta esas restricciones y reconstruye el contrato de evidencia congelada en el resolver, con procedencia explícita.

Los scripts `repair_attempt_immutable.py` y `repair.py` y el log de rechazo son evidencia de esas alternativas descartadas, **no procedimientos de operación recomendados**. No ejecutarlos para recuperación.

No se modificaron registros persistentes, publicaciones, selección activa, versiones históricas, pesos, datasets, calidad, rutas ni extracción celular. El intento fdd2a825-6a93-4d67-b0c2-81ac3fee3cd1 conserva status failed, error y snapshot original sin dtype: comprobado en verification.json.

## Pruebas

```sh
docker exec capstone_backend python -m pytest -q -p no:cacheprovider tests/test_cell_contract_publication.py tests/test_cell_activation_read_only.py tests/test_cell_classification_services.py
docker exec -i capstone_backend python < docs/audits/classification_02_2026-12-09/verify.py
```

50 passed,3 advertencias de deprecación. [tests.log](tests.log). Verificación real del contrato, carga y crop: PASS. Las13 pruebas de activación con base desechable se omitieron en otra ejecución porque no está configurada CONTRACT_TEST_DATABASE_URL; no se declaran pruebas transaccionales integrales aprobadas. La validación real productiva fue READ ONLY y no ejecutó activación.

## Recuperación

No se reintentó clasificación operativa ni se guardaron predicciones. El usuario puede reintentar únicamente clasificación del detection run existente: al conservar deployment/checkpoint/manifest, el mecanismo existente puede crear un nuevo classification run con retry_of_run_id al fallido equivalente. Mantiene batch, imagen, analysis, detecciones y247 crops, sin repetir segmentación. La pantalla debe conservar el fallido en historial; no se cambia su resultado a completed.

## Límites y rollback

La resolución histórica exige binding de evaluación completo y coincidente; no intenta reparar otras publicaciones sin esa evidencia. No se probaron visualmente las vistas v1/v2/v3 ni se ejecutaron todos los modelos históricos. No se atribuye valor clínico a la inferencia de prueba.

Rollback: revertir únicamente los cambios de repositorio/servicios/tests de esta corrección. No hay migración ni modificación de datos que revertir. La publicación histórica volvería entonces a presentar el defecto de dtype; los nuevos contratos completos seguirán siendo compatibles con el consumidor estricto.
