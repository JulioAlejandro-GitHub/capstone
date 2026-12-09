from PIL import Image, ImageDraw
from app.services.optical_field import identify_field
from app.services.image_quality import _focus
import pytest

@pytest.mark.parametrize('box',[(30,30,230,230),(-40,20,200,240),(60,-30,280,210),(20,60,240,200)])
def test_ellipses(box):
    im=Image.new('RGB',(256,256));ImageDraw.Draw(im).ellipse(box,fill='pink')
    assert identify_field(im) is not None

@pytest.mark.parametrize('kind',['black','rect','border','tiny'])
def test_invalid_or_rectangular(kind):
    im=Image.new('RGB',(256,256),'white' if kind=='rect' else 'black')
    d=ImageDraw.Draw(im)
    if kind=='border':d.rectangle((30,30,225,225),fill='pink')
    if kind=='tiny':d.ellipse((110,110,140,140),fill='pink')
    assert identify_field(im) is None

def test_internal_dark_defect_retained():
    im=Image.new('RGB',(256,256));d=ImageDraw.Draw(im);d.ellipse((20,20,235,235),fill='pink');d.rectangle((80,80,170,170),fill='black')
    mask=identify_field(im)
    assert mask is not None and mask.getpixel((120,120))==255

def test_blur_focus_not_invented():
    assert _focus([.4]*256,16,16,[True]*256)==(0,0)

@pytest.mark.parametrize('kind',['rect','black','tiny','dark_inside','bright_inside','blur','real_border'])
def test_assessor_safety(kind,tmp_path,monkeypatch):
    from types import SimpleNamespace
    from app.services import image_quality as q
    from app.services.quality_profiles import snapshot
    im=Image.new('RGB',(256,256),'black');d=ImageDraw.Draw(im)
    if kind=='rect':d.rectangle((0,0,255,255),fill='pink')
    elif kind=='tiny':d.ellipse((110,110,140,140),fill='pink')
    elif kind=='real_border':d.rectangle((20,20,235,235),fill='pink')
    elif kind in ('blur','dark_inside','bright_inside'):
        d.ellipse((20,20,235,235),fill='white' if kind=='bright_inside' else 'pink')
        if kind=='dark_inside':d.rectangle((30,30,225,225),fill='black')
    p=tmp_path/'image.png';im.save(p)
    monkeypatch.setattr(q,'validate_image',lambda p:SimpleNamespace(width_px=256,height_px=256,detected_format='PNG',channel_count=3,bit_depth=8,color_space='RGB'))
    class Storage:
        def resolve_verified(self,*a,**kw):return p
    record=dict(width_px=256,height_px=256,storage_key='image',file_size_bytes=0,sha256='',detected_format='PNG')
    result=q.assess_image(record,snapshot('manual_microscopy_v2'),Storage())
    if kind in ('black','tiny','dark_inside','real_border'):assert result['quality_verdict']=='fail'
    if kind=='bright_inside':assert 'EXPOSURE_BRIGHT' in result['failure_codes']
    if kind=='blur':assert 'LOW_LAPLACIAN_FOCUS' in result['warning_codes']
    if kind=='rect':
        old=q.assess_image(record,snapshot('manual_microscopy_v1'),Storage())
        assert result['failure_codes']==old['failure_codes'] and result['warning_codes']==old['warning_codes']
