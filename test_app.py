import asyncio
import main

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

def test_models_are_seven_and_homogeneous():
    m=main.default_models('homogeneous')
    assert len(m)==7 and len({(x['provider'],x['model']) for x in m.values()})==1
