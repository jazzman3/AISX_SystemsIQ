import pytest, numpy as np
from fastapi.testclient import TestClient
from app.main import app,db
from app.ml import viterbi,topology,synthetic
@pytest.fixture(scope='module')
def client(tmp_path_factory):
    import os
    os.environ['SYSTEMSIQ_DB']=str(tmp_path_factory.mktemp('sys')/'test.db');os.environ['SYSTEMSIQ_ARTIFACT_KEY']='k'*48
    for role in ['admin','engineer','reviewer','viewer']:os.environ['SYSTEMSIQ_'+role.upper()+'_TOKEN']=role*12
    return TestClient(app)
def headers(role='admin'):return {'Authorization':'Bearer '+role*12}
def post(c,path,data=None,role='admin'):return c.post(path,json=data,headers=headers(role))
def test_health(client):assert client.get('/health').status_code==200
def test_auth(client):assert client.get('/api/dashboard').status_code==401
def test_role(client):assert post(client,'/api/train',{},'viewer').status_code==403
EVENT={'event_id':'a','asset':'pump','timestamp':1,'temperature':60,'pressure':1,'vibration':.1}
def test_ingest(client):assert post(client,'/api/events',{'events':[EVENT]}).json()['added']==1
def test_duplicate(client):assert post(client,'/api/events',{'events':[EVENT]}).json()['added']==0
def test_conflict(client):assert post(client,'/api/events',{'events':[dict(EVENT,temperature=90)]}).status_code==409
def test_invalid(client):assert post(client,'/api/events',{'events':[dict(EVENT,pressure=-1)]}).status_code==422
def test_hmm():assert viterbi([0]*12+[3]*12)==[0]*12+[1]*12
def test_topology(client):
    r=post(client,'/api/topology',{'nodes':[{'id':str(i),'lat':0,'lon':i} for i in range(3)],'edges':[['0','1'],['1','2']]});assert r.json()['articulation_points']==['1']
def test_invalid_graph(client):assert post(client,'/api/topology',{'nodes':[{'id':'a','lat':0,'lon':0}],'edges':[['a','b']]}).status_code==422
def test_no_model(client):assert post(client,'/api/predict',{'features':[.5]*3}).status_code==409
@pytest.fixture(scope='module')
def model(client):
    r=post(client,'/api/train',{'seed':42});assert r.status_code==200;return r.json()
def test_benchmark(model):assert len(model['surrogate'])==5 and model['synthetic']
def test_forecast(model):assert len(model['forecast_curve'])==24 and 'SARIMAX' in model['forecast']
def test_interval(model):assert 0<=model['interval_coverage']<=1
def test_maintenance(model):assert 0<=model['maintenance_auc']<=1
def test_version(model):assert len(model['dataset_version'])==64
def test_promote(client,model):assert post(client,f"/api/models/{model['id']}/promote").status_code==200
def test_predict(client,model):
    r=post(client,'/api/predict',{'features':[.5]*3});assert r.status_code==200 and r.json()['synthetic_only']
def test_ood(client,model):assert post(client,'/api/predict',{'features':[9]*3}).status_code==422
def test_hazard_review(client):
    h=post(client,'/api/hazards',{'requirement':'R1','hazard':'bad sensor','severity':'high','evidence':'test'}).json()['id'];assert post(client,f'/api/hazards/{h}/review',{'status':'needs_work','rationale':'check'},'engineer').status_code==403;assert post(client,f'/api/hazards/{h}/review',{'status':'needs_work','rationale':'check'},'reviewer').json()['certification']==False
def test_release(client):assert post(client,'/api/releases',{'version':'1','pre_release_defects':9,'escaped_defects':1,'tests_passed':8,'tests_total':10}).json()['escape_rate']==.1
def test_release_invalid(client):assert post(client,'/api/releases',{'version':'1','pre_release_defects':0,'escaped_defects':0,'tests_passed':11,'tests_total':10}).status_code==422
def test_dashboard(client):assert client.get('/api/dashboard',headers=headers('viewer')).json()['synthetic_models']
def test_audit(client):assert client.get('/api/audit/verify',headers=headers()).json()['valid']
def test_artifact_tamper(client,model):
    with db() as c:c.execute('UPDATE artifacts SET signature=? WHERE id=?',('bad',model['id']))
    assert post(client,'/api/predict',{'features':[.5]*3}).status_code==503
def test_rollback(client,model):
    second=post(client,'/api/train',{'seed':43}).json();assert post(client,f"/api/models/{second['id']}/promote").status_code==200;assert post(client,f"/api/models/{model['id']}/promote").status_code==200;assert client.get('/api/dashboard',headers=headers()).json()['active']==model['id']
def test_audit_tamper(client):
    with db() as c:c.execute("UPDATE audit SET body='modified' WHERE seq=1")
    assert not client.get('/api/audit/verify',headers=headers()).json()['valid']
