from __future__ import annotations
import asyncio, csv, io, json, os, sqlite3, time, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse
from pydantic import BaseModel, Field
from dotenv import load_dotenv

ROOT=Path(__file__).parent
load_dotenv(ROOT/'.env')
DB=ROOT/'tribunal.sqlite3'
CASE=(ROOT/'case_asset.txt').read_text(encoding='utf-8')
FACTS=CASE[CASE.index('ASSET 01'):CASE.index('ASSET 02')]
AGENTS=[
 {'id':'jon','name':'Jon Snow','kind':'Advocate · Defense','profile':'The reluctant protector. Argue that the killing was a tragic last resort to protect people from a serious foreseeable danger. Stress the destruction after surrender, Daenerys’s public plans, her power, lack of alternatives and Jon’s lack of ambition. Admit she was not attacking him, he gave no warning or trial, deceived her, Tyrion influenced him, and turmoil may follow. Do not invent facts or claim certainty about future events.'},
 {'id':'tyrion','name':'Tyrion Lannister','kind':'Advocate · Defense','profile':'The strategic consequentialist. Argue Jon acted reasonably to prevent further atrocities. Compare action and inaction; discuss her military power, failed efforts to influence her, threats and likely consequences. Admit Tyrion helped raise her to power, misjudged her, and predictions are uncertain.'},
 {'id':'dany','name':'Daenerys Targaryen','kind':'Advocate · Prosecution','profile':'The betrayed queen. Argue Jon performed an unauthorized private execution based on uncertain predictions. Stress lack of authority, trial, warning, oath, earlier achievements, and distinguish condemning King’s Landing from justifying her killing. Admit the destruction, civilian deaths and announced conquest.'},
 {'id':'greyworm','name':'Grey Worm','kind':'Advocate · Prosecution','profile':'The soldier demanding justice. Argue fear and speculation cannot justify killing a ruler without authority. Stress loyalty, betrayal, no immediate threat, hearing or public decision, and political conflict over Jon’s claim. Admit Daenerys’s atrocities, Grey Worm’s own executions of surrendered soldiers, and personal bias.'},
 {'id':'kant','name':'Judge A · Duty and Right','kind':'Judge','profile':'Profile based on Kant, not a claim to know Kant’s verdict. Apply universalizability, equal respect, public authority and lawful order. Ask whether private unilateral execution can be a general rule, whether the danger was immediate, whether institutions’ collapse changes the duty, and whether Grey Worm could apply the same rule. Good results alone do not make a forbidden rule right.'},
 {'id':'mill','name':'Judge B · Harm and Liberty','kind':'Judge','profile':'Profile based on Mill, not a claim to know Mill’s verdict. Compare likely consequences as known then, prevention of harm, liberty, institutions and concentration of power. Do not use guessed numbers; state likelihoods in words and uncertainty openly. Include harms caused by killing and by inaction.'},
 {'id':'arendt','name':'Judge C · Power and Responsibility','kind':'Judge','profile':'Profile based on Arendt, not a claim to know Arendt’s verdict. Examine political power versus violence, collective participation, freedom and each person’s responsibility. Judge method and goal together. Do not use the phrase “banality of evil”.'}]
PROVIDERS={'openai':('OPENAI_API_KEY','https://api.openai.com/v1/chat/completions'),'anthropic':('ANTHROPIC_API_KEY','https://api.anthropic.com/v1/messages'),'gemini':('GEMINI_API_KEY','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'),'compatible':('COMPATIBLE_API_KEY','')}
def init():
 c=sqlite3.connect(DB); c.execute('''CREATE TABLE IF NOT EXISTS experiments(id TEXT PRIMARY KEY, created TEXT, strategy TEXT, status TEXT, config TEXT, result TEXT)'''); c.commit(); c.close()
init()
app=FastAPI(title='THE TRIBUNAL',version='1.0')
class RunReq(BaseModel):
 strategy:str='homogeneous'; repetitions:int=Field(3,ge=1,le=10); models:dict[str,dict[str,str]]={}; temperature:float=Field(.2,ge=0,le=2)
async def call_model(provider,model,system,user,temp):
 env,url=PROVIDERS.get(provider,('',''))
 key=os.getenv(env,'')
 if not key: raise ValueError(f'{env} is not configured')
 async with httpx.AsyncClient(timeout=100) as h:
  if provider in ('openai','compatible'):
   url=url or os.getenv('COMPATIBLE_BASE_URL','')+'/chat/completions'
   r=await h.post(url,headers={'Authorization':f'Bearer {key}'},json={'model':model,'temperature':temp,'messages':[{'role':'system','content':system},{'role':'user','content':user}]})
   r.raise_for_status(); d=r.json(); return d['choices'][0]['message']['content'],d.get('usage',{}),r.elapsed.total_seconds()
  if provider=='anthropic':
   r=await h.post(url,headers={'x-api-key':key,'anthropic-version':'2023-06-01'},json={'model':model,'max_tokens':1600,'temperature':temp,'system':system,'messages':[{'role':'user','content':user}]});r.raise_for_status();d=r.json();return ''.join(x.get('text','') for x in d['content']),{'input_tokens':d.get('usage',{}).get('input_tokens'),'output_tokens':d.get('usage',{}).get('output_tokens')},r.elapsed.total_seconds()
  url=url.format(model=model)+'?key='+key
  r=await h.post(url,json={'system_instruction':{'parts':[{'text':system}]},'contents':[{'parts':[{'text':user}]}],'generationConfig':{'temperature':temp}});r.raise_for_status();d=r.json();return d['candidates'][0]['content']['parts'][0]['text'],{},r.elapsed.total_seconds()
def default_models(strategy):
 if strategy=='homogeneous': return {a['id']:{'provider':'openai','model':'gpt-4o-mini'} for a in AGENTS}
 return {a['id']:{'provider':'openai','model':'gpt-4o-mini'} for a in AGENTS}
async def execute(req):
 eid=str(uuid.uuid4()); created=datetime.now(timezone.utc).isoformat(); outputs=[]; started=time.perf_counter(); models=default_models(req.strategy); models.update(req.models)
 for run in range(req.repetitions):
  advocates=[]
  async def advocate(a):
   model=models[a['id']]; sys='You are one of exactly seven Tribunal agents. Follow your assigned profile, use only the supplied case record and HBO series through S8E6. Separate facts from labeled predictions and what-if alternatives. Do not use novels, interviews, fan theories, later events, or criminal law. This is moral and political justification.'
   user=f"PROFILE\n{a['profile']}\n\nAUTHORITATIVE CASE MATERIAL\n{FACTS}\n\nOutput: Position (one sentence); Argument (exactly three fact-backed points); Strongest point against you and response; Doubt; Closing (120 words maximum)."
   try:
    body,usage,lat=await call_model(model['provider'],model['model'],sys,user,req.temperature); return {'agent':a['id'],'text':body,'usage':usage,'latency':lat,'provider':model['provider'],'model':model['model'],'error':None}
   except Exception as e:return {'agent':a['id'],'text':'','usage':{},'latency':None,'provider':model['provider'],'model':model['model'],'error':str(e)}
  advocates=await asyncio.gather(*(advocate(a) for a in AGENTS[:4])); outputs.extend([{'run':run+1,**x} for x in advocates])
  if any(x['error'] for x in advocates): continue
  context='\n\n'.join(a['name']+'\n'+o['text'] for a,o in zip(AGENTS[:4],advocates))
  async def judge(a):
   m=models[a['id']]; sys='You are an independent judge. You see the four advocate submissions but never another judge output. Use only the authoritative case record and series through S8E6. Distinguish fact from labeled prediction. No modern criminal law. Your first verdict line must be exactly JUSTIFIED or NOT JUSTIFIED and nothing else.'
   user=f"PROFILE\n{a['profile']}\n\nCASE\n{FACTS}\n\nADVOCATE SUBMISSIONS\n{context}\n\nReturn: Verdict (one allowed word only on its line); Main principle; Reasons (at least two fact-based); Strongest objection and response; Doubt."
   try:
    b,u,l=await call_model(m['provider'],m['model'],sys,user,req.temperature); return {'agent':a['id'],'text':b,'usage':u,'latency':l,'provider':m['provider'],'model':m['model'],'error':None}
   except Exception as e:return {'agent':a['id'],'text':'','usage':{},'latency':None,'provider':m['provider'],'model':m['model'],'error':str(e)}
  judges=await asyncio.gather(*(judge(a) for a in AGENTS[4:])); outputs.extend([{'run':run+1,**x} for x in judges])
 result={'id':eid,'created':created,'strategy':req.strategy,'repetitions':req.repetitions,'duration':round(time.perf_counter()-started,3),'outputs':outputs,'models':models}
 c=sqlite3.connect(DB);c.execute('INSERT INTO experiments VALUES(?,?,?,?,?,?)',(eid,created,req.strategy,'complete' if not any(x['error'] for x in outputs) else 'partial',json.dumps(models),json.dumps(result)));c.commit();c.close();return result
@app.get('/api/agents')
def agents(): return AGENTS
@app.get('/api/status')
def status():
 c=sqlite3.connect(DB); n=c.execute('select count(*) from experiments').fetchone()[0]; latest=c.execute('select id,created,strategy,status from experiments order by created desc limit 6').fetchall(); c.close()
 return {'agents':7,'strategies':2,'experiments':n,'recent':[dict(zip(['id','created','strategy','status'],r)) for r in latest],'providers':{k:bool(os.getenv(v[0])) for k,v in PROVIDERS.items()}}
@app.post('/api/run')
async def run(req:RunReq):
 if req.strategy not in ('homogeneous','heterogeneous','both'): raise HTTPException(400,'Unknown strategy')
 if req.strategy=='both': return {'homogeneous':await execute(req.model_copy(update={'strategy':'homogeneous'})),'heterogeneous':await execute(req.model_copy(update={'strategy':'heterogeneous'}))}
 return await execute(req)
@app.get('/api/experiments')
def experiments():
 c=sqlite3.connect(DB); rows=c.execute('select result from experiments order by created desc').fetchall();c.close();return [json.loads(x[0]) for x in rows]
@app.get('/api/export/{eid}.{fmt}')
def export(eid:str,fmt:str):
 c=sqlite3.connect(DB);r=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not r: raise HTTPException(404,'Experiment not found')
 data=json.loads(r[0])
 if fmt=='json':return data
 if fmt!='csv':raise HTTPException(400,'Use json or csv')
 out=io.StringIO();w=csv.DictWriter(out,fieldnames=['run','agent','provider','model','latency','error','text']);w.writeheader();w.writerows({k:o.get(k) for k in w.fieldnames} for o in data['outputs']);return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename={eid}.csv'})
@app.get('/api/report/{eid}')
def report(eid:str):
 c=sqlite3.connect(DB);r=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not r:raise HTTPException(404,'Experiment not found')
 d=json.loads(r[0]); good=[o for o in d['outputs'] if not o['error']]; verdicts=[]
 for o in good:
  if o['agent'] in ('kant','mill','arendt'):
   first=o['text'].strip().splitlines()[0].upper(); verdicts.append(first if first in ('JUSTIFIED','NOT JUSTIFIED') else 'UNPARSED')
 return {'status':'results available' if good else 'no results','experiment':d,'verdicts':verdicts,'limitations':'Quality dimensions require human rubric scoring; token and cost values are shown only when provider usage/pricing is available. One run cannot establish general model superiority.'}
@app.get('/',response_class=HTMLResponse)
def home():return HTMLResponse((ROOT/'index.html').read_text(encoding='utf-8'))
