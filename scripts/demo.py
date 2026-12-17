import httpx,json,time
from pathlib import Path
cfg=dict(line.split('=',1) for line in Path('.env').read_text().splitlines() if '=' in line)
def call(method,path,body=None,role='ADMIN'):
    r=httpx.request(method,'http://127.0.0.1:8000'+path,json=body,headers={'Authorization':'Bearer '+cfg['SYSTEMSIQ_'+role+'_TOKEN']},timeout=120);r.raise_for_status();return r.json()
call('POST','/api/events',{'events':[{'event_id':f'demo-{i}','asset':f'pump-{i%3}','timestamp':1700000000+i*60,'temperature':60+i*.03,'vibration':.2+i*.001,'pressure':100} for i in range(120)]})
m=call('POST','/api/train',{'seed':42});call('POST',f"/api/models/{m['id']}/promote");call('POST','/api/predict',{'features':[.4,.5,.6]});h=call('POST','/api/hazards',{'requirement':'REQ-01: validate sensor schema','hazard':'Invalid measurement enters analysis','severity':'high','evidence':'Schema rejection test'});call('POST',f"/api/hazards/{h['id']}/review",{'status':'needs_work','rationale':'Require independent field verification'},'REVIEWER');call('POST','/api/releases',{'version':'demo-1','pre_release_defects':19,'escaped_defects':1,'tests_passed':20,'tests_total':20});print(json.dumps(call('GET','/api/dashboard'),indent=2));print(call('GET','/api/audit/verify'))
