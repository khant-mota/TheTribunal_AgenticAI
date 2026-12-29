import pytest
import main
from fastapi.testclient import TestClient
import json, sqlite3
import asyncio
from types import SimpleNamespace

def test_exactly_seven_agents():
    assert len(main.AGENTS) == 7
    assert [a['id'] for a in main.AGENTS] == ['jon','tyrion','dany','greyworm','kant','mill','arendt']

def test_health_check_reports_database_ready():
    response=TestClient(main.app).get('/healthz')
    assert response.status_code==200
    assert response.json()=={'status':'ok'}

def test_case_contains_authoritative_limits():
    assert 'Real-world criminal law plays no part here.' in main.FACTS
    assert 'Do not use information Jon did not have' not in main.FACTS  # role-specific, appended per agent
    assert 'Not allowed as evidence' in main.FACTS

def test_judge_context_is_independent():
    # The orchestration builds judge calls from the four advocates only.
    assert "context='\\n\\n'.join(a['name']+'\\n'+o['text'] for a,o in zip(AGENTS[:4],advocates))" in open(main.__file__,encoding='utf-8').read()

def test_homogeneous_allocation_uses_one_model():
    r=main.RunReq(strategy='homogeneous',common_model={'provider':'openai','model':'model-x'})
    m=main.validated_models(r)
    assert len(m)==7 and len({(x['provider'],x['model']) for x in m.values()})==1

def test_heterogeneous_requires_all_seven_unique_model_ids():
    configs={a['id']:{'provider':'openai','model':f'model-{i}'} for i,a in enumerate(main.AGENTS)}
    assert len(main.validated_models(main.RunReq(strategy='heterogeneous',models=configs)))==7
    configs['arendt']['model']='model-0'
    with pytest.raises(main.HTTPException) as err:
        main.validated_models(main.RunReq(strategy='heterogeneous',models=configs))
    assert err.value.status_code==422

def test_heterogeneous_rejects_missing_agents():
    with pytest.raises(main.HTTPException) as err:
        main.validated_models(main.RunReq(strategy='heterogeneous',models={'jon':{'provider':'openai','model':'x'}}))
    assert err.value.status_code==422

def test_final_blind_score_requires_all_dimensions():
    with pytest.raises(main.HTTPException) as err:
        main.validate_scores({'evidence_grounding':8},True)
    assert err.value.status_code==422
    main.validate_scores({'evidence_grounding':8},False)
    assert main.SCORE_DIMENSIONS == {'evidence_grounding','reasoning_quality','philosophical_alignment','counterargument_handling','fairness','internal_consistency'}

def test_paired_run_requires_unique_models_before_execution():
    client=TestClient(main.app)
    response=client.post('/api/run-paired',json={'repetitions':1,'models':{}})
    assert response.status_code==422

def test_paired_statistics_keeps_repetitions_as_analysis_units():
    result=main.paired_statistics([4,5,6],[5,6,7])
    assert result['n_pairs']==3
    assert result['mean_difference_b_minus_a']==1
    assert result['ci95_difference']==[1.0,1.0]
    assert result['paired_t_p_value']==0.0

def test_evidence_index_has_nine_unique_ids():
    ids=[item[0] for item in main.EVIDENCE]
    assert ids==[f'F{i:02d}' for i in range(1,10)]

def test_job_progress_is_persisted():
    jid='test-job-persistence'
    main.JOBS[jid]={'id':jid,'status':'running','phase':'Advocates','completed':4,'total':7,'result':None,'error':None}
    main.update_job(jid)
    response=TestClient(main.app).get('/api/jobs/'+jid)
    assert response.status_code==200
    assert response.json()['completed']==4
    main.JOBS.pop(jid,None)

def test_replay_uses_stored_output_without_provider_call():
    eid='test-replay-storage'
    result={'id':eid,'strategy':'homogeneous','outputs':[{'agent':'jon','run':1,'provider':'openai','model':'test-model','started_at':'2026-01-01T00:00:00+00:00','ended_at':'2026-01-01T00:00:01+00:00','status':'success','text':'stored result','error':None}]}
    c=sqlite3.connect(main.DB);c.execute('insert or replace into experiments values(?,?,?,?,?,?)',(eid,'2026-01-01','homogeneous','complete','{}',json.dumps(result)));c.commit();c.close()
    try:
        d=TestClient(main.app).get('/api/replay/'+eid).json()
        assert d['events'][0]['response']=='stored result'
        assert 'no model calls' in d['source']
    finally:
        c=sqlite3.connect(main.DB);c.execute('delete from experiments where id=?',(eid,));c.commit();c.close()

def test_agent_execution_persists_incrementally():
    eid='test-incremental-agent'
    record={'agent':'jon','status':'success','text':'stored incrementally'}
    main.persist_agent_execution(eid,1,record)
    try:
        response=TestClient(main.app).get(f'/api/experiments/{eid}/executions')
        assert response.status_code==200
        assert response.json()['outputs'][0]['text']=='stored incrementally'
    finally:
        c=sqlite3.connect(main.DB);c.execute('delete from agent_executions where experiment_id=?',(eid,));c.commit();c.close()

def test_report_contains_method_results_and_limitations():
    eid='test-report-sections'
    result={'id':eid,'strategy':'homogeneous','created':'2026-01-01T00:00:00Z','repetitions':1,'temperature':0.2,'max_output_tokens':1000,'prompt_version':'test','duration':2,'models':{a['id']:{'provider':'openai','model':'test-model'} for a in main.AGENTS},'outputs':[{'agent':'jon','provider':'openrouter','model':'test-model','duration_seconds':None,'text':None,'error':'empty response'}]}
    c=sqlite3.connect(main.DB);c.execute('insert or replace into experiments values(?,?,?,?,?,?)',(eid,result['created'],'homogeneous','complete','{}',json.dumps(result)));c.commit();c.close()
    try:
        response=TestClient(main.app).get(f'/api/report/{eid}.html')
        assert response.status_code==200
        assert 'research question' in response.text.lower() and 'limitations' in response.text.lower() and 'conclusion' in response.text.lower()
        assert 'empty response' in response.text
    finally:
        c=sqlite3.connect(main.DB);c.execute('delete from experiments where id=?',(eid,));c.commit();c.close()

def test_admin_and_reviewer_api_scopes(monkeypatch):
    monkeypatch.setenv('TRIBUNAL_ADMIN_TOKEN','admin-test-secret')
    monkeypatch.setenv('TRIBUNAL_REVIEW_TOKEN','review-test-secret')
    client=TestClient(main.app)
    assert client.get('/api/experiments').status_code==401
    assert client.get('/api/experiments',headers={'x-tribunal-admin-token':'admin-test-secret'}).status_code==200
    assert client.get('/api/review-decks/unknown').status_code==401
    reviewer=client.get('/api/review-decks/unknown',headers={'x-tribunal-review-token':'review-test-secret'})
    assert reviewer.status_code==404

def test_openrouter_adapter_uses_openrouter_endpoint_and_key(monkeypatch):
    monkeypatch.setenv('OPENROUTER_API_KEY','test-key-only')
    seen={}
    class Response:
        status_code=200
        elapsed=SimpleNamespace(total_seconds=lambda:0.01)
        def raise_for_status(self):pass
        def json(self):return {'choices':[{'message':{'content':'response'}}],'usage':{'prompt_tokens':7,'completion_tokens':5,'total_tokens':12}}
    class Client:
        async def __aenter__(self):return self
        async def __aexit__(self,*args):pass
        async def request(self,method,url,**kwargs):seen.update(method=method,url=url,**kwargs);return Response()
    monkeypatch.setattr(main.httpx,'AsyncClient',lambda **kwargs:Client())
    result=asyncio.run(main.call_model('openrouter','provider/model','system','user',0.2,100))
    assert seen['url']=='https://openrouter.ai/api/v1/chat/completions'
    assert seen['headers']['Authorization']=='Bearer test-key-only'
    assert seen['headers']['X-Title']=='THE TRIBUNAL'
    assert result[0]=='response' and result[1]['total_tokens']==12

def test_model_assignment_ui_uses_real_selects():
    html=(main.ROOT/'index.html').read_text(encoding='utf-8')
    assert 'select id="homModel"' in html
    assert 'select id="model-${a.id}"' in html
    assert 'input id="homModel"' not in html
    assert 'Choose or type model ID' not in html
