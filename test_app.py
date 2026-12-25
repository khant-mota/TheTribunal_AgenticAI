import pytest
import main
from fastapi.testclient import TestClient

def test_exactly_seven_agents():
    assert len(main.AGENTS) == 7
    assert [a['id'] for a in main.AGENTS] == ['jon','tyrion','dany','greyworm','kant','mill','arendt']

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
