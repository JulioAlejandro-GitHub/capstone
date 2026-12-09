from types import SimpleNamespace
import pytest
from app.repositories.cell_activation import preprocessing_snapshot, input_signature
from app.services.cell_classification import CellClassificationService
from src.malaria_dl.data.input_contract import make_input_contract


def test_keras_publication_round_trip():
    c=make_input_contract('custom_cnn','1.0',(200,200,3),'rescale_0_1')
    r=SimpleNamespace(preprocessing=preprocessing_snapshot(c),architecture='custom_cnn',
        input_height=200,input_width=200,input_channels=3,input_signature=input_signature(c),
        output_signature=c['output'],label_mapping=c['label_mapping'])
    assert CellClassificationService._resolved_input_contract(r)==c
    r.input_signature={'shape':c['shape']}
    with pytest.raises(Exception,match='contrato de entrada'):
        CellClassificationService._resolved_input_contract(r)


def test_missing_training_dtype_is_not_defaulted():
    c=make_input_contract('custom_cnn','1.0',(200,200,3),'rescale_0_1');del c['dtype']
    with pytest.raises(ValueError):input_signature(c)


def test_openclip_signature_is_preserved():
    c={'input':{'shape':[None,224,224,3],'dtype':'uint8'},'external':{'mode':'openclip_original'}}
    assert input_signature(c)==c['input']
    assert preprocessing_snapshot(c)==c['external']


def test_activation_rejects_unresolvable_signature_before_predict():
    from app.services.cell_activation import CellActivationService
    from src.model_governance.errors import GovernanceStateError
    c=make_input_contract('custom_cnn','1.0',(200,200,3),'rescale_0_1')
    r=SimpleNamespace(framework='keras',preprocessing=preprocessing_snapshot(c),architecture='custom_cnn',
        input_height=200,input_width=200,input_channels=3,input_signature={'shape':c['shape']},
        output_signature=c['output'],label_mapping=c['label_mapping'])
    class Model:
        input_shape=(None,200,200,3)
        def predict(self,*a,**kw):raise AssertionError('must not predict')
    with pytest.raises(GovernanceStateError,match='contrato publicado'):
        CellActivationService._validate_model_contract_and_inference(Model(),r)
