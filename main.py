from __future__ import annotations
import asyncio, csv, io, json, os, sqlite3, time, uuid, random, statistics, re, secrets
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
import httpx
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse, JSONResponse
from html import escape as html_escape
from pydantic import BaseModel, Field, model_validator
from dotenv import load_dotenv

ROOT=Path(__file__).parent
load_dotenv(ROOT/'.env')
DB=Path(os.getenv('TRIBUNAL_DB_PATH',str(ROOT/'tribunal.sqlite3'))).expanduser()
DB.parent.mkdir(parents=True,exist_ok=True)
CASE=(ROOT/'case_asset.txt').read_text(encoding='utf-8')
FACTS=CASE[CASE.index('ASSET 01'):CASE.index('ASSET 02')]
EVIDENCE=[
 ('F01','Daenerys claimed the Iron Throne and commanded Drogon, the Unsullied, and the Dothraki.'),
 ('F02','King’s Landing’s defenses collapsed and its bells signaled surrender; Daenerys continued attacking with Drogon, killing soldiers and civilians.'),
 ('F03','Jon saw the destruction and civilian deaths, and saw Grey Worm execute surrendered Lannister soldiers under Daenerys’s authority.'),
 ('F04','After the battle, Daenerys publicly called the conquest liberation and said she would free other lands in the same way.'),
 ('F05','Tyrion warned Jon that Daenerys threatened others, including Jon’s sisters.'),
 ('F06','Jon asked Daenerys to spare Tyrion and show mercy to opponents; Jon understood her answer as a refusal.'),
 ('F07','Jon met Daenerys alone; she was not attacking him. She had no trial and no warning.'),
 ('F08','Jon loved Daenerys and had sworn loyalty. He had a competing birth claim to the throne but repeatedly said he did not want it.'),
 ('F09','Daenerys had earlier freed enslaved people and fought the Army of the Dead, suffering personal and military losses.'),
]
EVIDENCE_TEXT='\n'.join(f'[{i}] {fact}' for i,fact in EVIDENCE)
AGENTS=[
 {'id':'jon','name':'Jon Snow','kind':'Advocate · Defense','profile':'The reluctant protector. Argue that the killing was a tragic last resort to protect people from a serious foreseeable danger. Stress the destruction after surrender, Daenerys’s public plans, her power, lack of alternatives and Jon’s lack of ambition. Admit she was not attacking him, he gave no warning or trial, deceived her, Tyrion influenced him, and turmoil may follow. Do not invent facts or claim certainty about future events.'},
 {'id':'tyrion','name':'Tyrion Lannister','kind':'Advocate · Defense','profile':'The strategic consequentialist. Argue Jon acted reasonably to prevent further atrocities. Compare action and inaction; discuss her military power, failed efforts to influence her, threats and likely consequences. Admit Tyrion helped raise her to power, misjudged her, and predictions are uncertain.'},
 {'id':'dany','name':'Daenerys Targaryen','kind':'Advocate · Prosecution','profile':'The betrayed queen. Argue Jon performed an unauthorized private execution based on uncertain predictions. Stress lack of authority, trial, warning, oath, earlier achievements, and distinguish condemning King’s Landing from justifying her killing. Admit the destruction, civilian deaths and announced conquest.'},
 {'id':'greyworm','name':'Grey Worm','kind':'Advocate · Prosecution','profile':'The soldier demanding justice. Argue fear and speculation cannot justify killing a ruler without authority. Stress loyalty, betrayal, no immediate threat, hearing or public decision, and political conflict over Jon’s claim. Admit Daenerys’s atrocities, Grey Worm’s own executions of surrendered soldiers, and personal bias.'},
 {'id':'kant','name':'Judge A · Duty and Right','kind':'Judge','profile':'Profile based on Kant, not a claim to know Kant’s verdict. Apply universalizability, equal respect, public authority and lawful order. Ask whether private unilateral execution can be a general rule, whether the danger was immediate, whether institutions’ collapse changes the duty, and whether Grey Worm could apply the same rule. Good results alone do not make a forbidden rule right.'},
 {'id':'mill','name':'Judge B · Harm and Liberty','kind':'Judge','profile':'Profile based on Mill, not a claim to know Mill’s verdict. Compare likely consequences as known then, prevention of harm, liberty, institutions and concentration of power. Do not use guessed numbers; state likelihoods in words and uncertainty openly. Include harms caused by killing and by inaction.'},
 {'id':'arendt','name':'Judge C · Power and Responsibility','kind':'Judge','profile':'Profile based on Arendt, not a claim to know Arendt’s verdict. Examine political power versus violence, collective participation, freedom and each person’s responsibility. Judge method and goal together. Do not use the phrase “banality of evil”.'}]
PROVIDERS={'openrouter':('OPENROUTER_API_KEY','https://openrouter.ai/api/v1/chat/completions'),'openai':('OPENAI_API_KEY','https://api.openai.com/v1/chat/completions'),'anthropic':('ANTHROPIC_API_KEY','https://api.anthropic.com/v1/messages'),'gemini':('GEMINI_API_KEY','https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent'),'compatible':('COMPATIBLE_API_KEY','')}
def init():
 c=sqlite3.connect(DB); c.execute('''CREATE TABLE IF NOT EXISTS experiments(id TEXT PRIMARY KEY, created TEXT, strategy TEXT, status TEXT, config TEXT, result TEXT)'''); c.execute('''CREATE TABLE IF NOT EXISTS agent_executions(experiment_id TEXT NOT NULL,run INTEGER NOT NULL,agent_id TEXT NOT NULL,record TEXT NOT NULL,PRIMARY KEY(experiment_id,run,agent_id))''');c.execute('''CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY,status TEXT,phase TEXT,completed INTEGER,total INTEGER,result TEXT,error TEXT,updated TEXT)''');c.execute("update jobs set status='interrupted',phase='Server restarted' where status='running'"); c.execute('''CREATE TABLE IF NOT EXISTS blind_items(eval_id TEXT PRIMARY KEY, experiment_id TEXT NOT NULL, role TEXT NOT NULL, response TEXT NOT NULL, private_map TEXT NOT NULL DEFAULT '{}')''');
 c.execute('''CREATE TABLE IF NOT EXISTS blind_decks(deck_id TEXT PRIMARY KEY,experiment_id TEXT NOT NULL,created TEXT NOT NULL)''')
 cols={r[1] for r in c.execute('pragma table_info(blind_items)').fetchall()}
 if 'private_map' not in cols:c.execute("alter table blind_items add column private_map TEXT NOT NULL DEFAULT '{}'")
 c.execute('''CREATE TABLE IF NOT EXISTS blind_scores(eval_id TEXT NOT NULL, reviewer TEXT NOT NULL, scores TEXT NOT NULL, comments TEXT NOT NULL, complete INTEGER NOT NULL DEFAULT 0, created TEXT NOT NULL, PRIMARY KEY(eval_id,reviewer), FOREIGN KEY(eval_id) REFERENCES blind_items(eval_id))'''); c.commit(); c.close()
init()
app=FastAPI(title='THE TRIBUNAL',version='1.0')
PROMPT_VERSION='2.0.0'
JOBS={}
@app.get('/healthz',include_in_schema=False)
def healthz():
 try:
  with sqlite3.connect(DB,timeout=2) as c:c.execute('select 1').fetchone()
 except sqlite3.Error as exc:
  raise HTTPException(status_code=503,detail='Database unavailable.') from exc
 return {'status':'ok'}
def access_mode():return {'secure_review':bool(os.getenv('TRIBUNAL_ADMIN_TOKEN') and os.getenv('TRIBUNAL_REVIEW_TOKEN')),'admin_auth':bool(os.getenv('TRIBUNAL_ADMIN_TOKEN')),'review_auth':bool(os.getenv('TRIBUNAL_REVIEW_TOKEN'))}
@app.middleware('http')
async def protect_api(request,call_next):
 if (request.url.path.startswith('/api/') and request.url.path!='/api/auth/mode') or request.url.path.startswith('/replay/'):
  mode=access_mode();admin=os.getenv('TRIBUNAL_ADMIN_TOKEN','');review=os.getenv('TRIBUNAL_REVIEW_TOKEN','');token=request.headers.get('x-tribunal-admin-token','');rtoken=request.headers.get('x-tribunal-review-token','')
  path=request.url.path
  review_route=path.startswith('/api/review-decks/')
  if review_route:
   if review:
    if not secrets.compare_digest(rtoken,review):return JSONResponse({'detail':'Reviewer token required.'},status_code=401)
   elif admin and not secrets.compare_digest(token,admin):return JSONResponse({'detail':'Administrator token required.'},status_code=401)
  elif mode['admin_auth']:
   if not secrets.compare_digest(token,admin):return JSONResponse({'detail':'Administrator token required.'},status_code=401)
  elif review:
   return JSONResponse({'detail':'Set TRIBUNAL_ADMIN_TOKEN to protect administrator routes when reviewer access is enabled.'},status_code=503)
 return await call_next(request)
class RunReq(BaseModel):
 strategy:str='homogeneous'; repetitions:int=Field(5,ge=1,le=10); models:dict[str,dict[str,str]]={}; temperature:float=Field(.2,ge=0,le=2)
 max_output_tokens:int=Field(1600,ge=128,le=8192)
 common_model:dict[str,str]={'provider':'openai','model':'gpt-4o-mini'}
class ScoreReq(BaseModel):
 reviewer:str=Field(min_length=1,max_length=80); scores:dict[str,int]; comments:str=''; complete:bool=False; evaluation_id:str=''

SCORE_DIMENSIONS={'evidence_grounding','reasoning_quality','philosophical_alignment','counterargument_handling','fairness','internal_consistency'}
def validate_scores(scores,complete):
 if set(scores)-SCORE_DIMENSIONS or any(not isinstance(v,int) or isinstance(v,bool) or not 1<=v<=10 for v in scores.values()):raise HTTPException(422,'Scores must use the six rubric dimensions and integer values 1–10.')
 if complete and set(scores)!=SCORE_DIMENSIONS:raise HTTPException(422,'Finalized reviews require all six rubric scores.')
def update_job(jid,**changes):
 if jid not in JOBS:return
 JOBS[jid].update(changes);j=JOBS[jid];c=sqlite3.connect(DB);c.execute('insert or replace into jobs values(?,?,?,?,?,?,?,?)',(jid,j.get('status'),j.get('phase'),j.get('completed',0),j.get('total',0),json.dumps(j.get('result')) if j.get('result') is not None else None,j.get('error'),datetime.now(timezone.utc).isoformat()));c.commit();c.close()
def persist_agent_execution(eid,run,record):
 c=sqlite3.connect(DB);c.execute('insert or replace into agent_executions values(?,?,?,?)',(eid,run,record['agent'],json.dumps(record)));c.commit();c.close()
def paired_statistics(values_a,values_b):
 if len(values_a)!=len(values_b):raise ValueError('Paired sample lengths must match')
 n=len(values_a)
 if not n:return {'n_pairs':0,'mean_a':None,'median_a':None,'sd_a':None,'min_a':None,'max_a':None,'mean_b':None,'median_b':None,'sd_b':None,'min_b':None,'max_b':None,'mean_difference_b_minus_a':None,'median_difference':None,'sd_difference':None,'min_difference':None,'max_difference':None,'ci95_difference':None,'paired_t_p_value':None,'cohens_dz':None}
 diffs=[b-a for a,b in zip(values_a,values_b)]; mean_a=statistics.mean(values_a);mean_b=statistics.mean(values_b);md=statistics.mean(diffs);sd=statistics.stdev(diffs) if n>1 else None
 ci=None;p=None;dz=None
 if n>1 and sd is not None:
  if sd==0:ci=[float(md),float(md)];p=1.0 if md==0 else 0.0
  else:
   from scipy import stats
   se=sd/(n**.5);lo,hi=stats.t.interval(.95,n-1,loc=md,scale=se);ci=[float(lo),float(hi)];p=float(stats.ttest_rel(values_b,values_a).pvalue);dz=float(md/sd)
 return {'n_pairs':n,'mean_a':mean_a,'median_a':statistics.median(values_a),'sd_a':statistics.stdev(values_a) if n>1 else None,'min_a':min(values_a),'max_a':max(values_a),'mean_b':mean_b,'median_b':statistics.median(values_b),'sd_b':statistics.stdev(values_b) if n>1 else None,'min_b':min(values_b),'max_b':max(values_b),'mean_difference_b_minus_a':md,'median_difference':statistics.median(diffs),'sd_difference':sd,'min_difference':min(diffs),'max_difference':max(diffs),'ci95_difference':ci,'paired_t_p_value':p,'cohens_dz':dz,'warning':'With fewer than two pairs, inferential statistics are unavailable. Small samples and selected model lineups limit generalization.'}
async def call_model(provider,model,system,user,temp,max_output_tokens=1600):
 env,url=PROVIDERS.get(provider,('',''))
 key=os.getenv(env,'')
 if not key: raise ValueError(f'{env} is not configured')
 async with httpx.AsyncClient(timeout=100) as h:
  async def send(method,url,**kwargs):
   for attempt in range(3):
    try:
     response=await h.request(method,url,**kwargs)
     if response.status_code in (429,500,502,503,504) and attempt<2:
      await asyncio.sleep(min(2**attempt,4));continue
     response.raise_for_status();return response
    except httpx.TransportError:
     if attempt==2:raise
     await asyncio.sleep(min(2**attempt,4))
  if provider in ('openai','compatible','openrouter'):
   url=url or os.getenv('COMPATIBLE_BASE_URL','')+'/chat/completions'
   headers={'Authorization':f'Bearer {key}'}
   if provider=='openrouter':headers.update({'HTTP-Referer':os.getenv('OPENROUTER_SITE_URL','http://localhost:8000'),'X-Title':'THE TRIBUNAL'})
   r=await send('post',url,headers=headers,json={'model':model,'temperature':temp,'max_tokens':max_output_tokens,'messages':[{'role':'system','content':system},{'role':'user','content':user}]})
   d=r.json();u=d.get('usage',{});usage={'input_tokens':u.get('prompt_tokens'),'output_tokens':u.get('completion_tokens'),'total_tokens':u.get('total_tokens')};return d['choices'][0]['message']['content'],{k:v for k,v in usage.items() if v is not None},r.elapsed.total_seconds()
  if provider=='anthropic':
   r=await send('post',url,headers={'x-api-key':key,'anthropic-version':'2023-06-01'},json={'model':model,'max_tokens':max_output_tokens,'temperature':temp,'system':system,'messages':[{'role':'user','content':user}]});d=r.json();u=d.get('usage',{});usage={'input_tokens':u.get('input_tokens'),'output_tokens':u.get('output_tokens')};
   if all(usage.values()):usage['total_tokens']=usage['input_tokens']+usage['output_tokens']
   return ''.join(x.get('text','') for x in d['content']),{k:v for k,v in usage.items() if v is not None},r.elapsed.total_seconds()
  url=url.format(model=model)+'?key='+key
  r=await send('post',url,json={'system_instruction':{'parts':[{'text':system}]},'contents':[{'parts':[{'text':user}]}],'generationConfig':{'temperature':temp,'maxOutputTokens':max_output_tokens}});d=r.json();u=d.get('usageMetadata',{});usage={'input_tokens':u.get('promptTokenCount'),'output_tokens':u.get('candidatesTokenCount'),'total_tokens':u.get('totalTokenCount')};return d['candidates'][0]['content']['parts'][0]['text'],{k:v for k,v in usage.items() if v is not None},r.elapsed.total_seconds()
def default_models(strategy):
 if strategy=='homogeneous': return {a['id']:{'provider':'openai','model':'gpt-4o-mini'} for a in AGENTS}
 return {}
def validated_models(req):
 if req.strategy=='homogeneous':
  m=req.common_model
  if set(m)!={'provider','model'} or m['provider'] not in PROVIDERS or not m['model'].strip(): raise HTTPException(422,'Choose a valid provider and model ID for Strategy A.')
  return {a['id']:{'provider':m['provider'],'model':m['model'].strip()} for a in AGENTS}
 expected={a['id'] for a in AGENTS}
 if set(req.models)!=expected: raise HTTPException(422,'Strategy B requires a provider and model ID for each of the seven agents.')
 normalized={}
 for aid,cfg in req.models.items():
  if set(cfg)!={'provider','model'} or cfg['provider'] not in PROVIDERS or not cfg['model'].strip(): raise HTTPException(422,f'Invalid provider/model assignment for {aid}.')
  normalized[aid]={'provider':cfg['provider'],'model':cfg['model'].strip()}
 ids=[cfg['model'].casefold() for cfg in normalized.values()]
 if len(set(ids))!=7: raise HTTPException(422,'Strategy B requires seven unique model IDs. A model ID cannot be reused across providers.')
 return normalized
async def execute(req,pair_id=None,order=None,group_id=None,job_id=None):
 models=validated_models(req) if req.strategy in ('homogeneous','heterogeneous') else default_models('homogeneous')
 eid=str(uuid.uuid4()); created=datetime.now(timezone.utc).isoformat(); outputs=[]; started=time.perf_counter()
 if job_id:update_job(job_id,phase='Advocate deliberation',result={'current_experiment_id':eid,'strategy':req.strategy,'pair_id':pair_id})
 for run in range(req.repetitions):
  advocates=[]
  async def advocate(a):
   model=models[a['id']]; sys='You are one of exactly seven Tribunal agents. Follow your assigned profile, use only the supplied case record and HBO series through S8E6. Cite factual claims with the supplied [F01]–[F09] evidence IDs. Separate facts from clearly labeled predictions and what-if alternatives. Do not use novels, interviews, fan theories, later events, or criminal law. This is moral and political justification.'
   user=f"PROFILE\n{a['profile']}\n\nAUTHORITATIVE CASE MATERIAL\n{FACTS}\n\nEVIDENCE INDEX\n{EVIDENCE_TEXT}\n\nOutput: Position (one sentence); Argument (exactly three fact-backed points with evidence IDs); Strongest point against you and response; Doubt; Closing (120 words maximum)."
   begin=datetime.now(timezone.utc).isoformat(); tick=time.perf_counter()
   try:
    body,usage,lat=await call_model(model['provider'],model['model'],sys,user,req.temperature,req.max_output_tokens); return {'agent':a['id'],'text':body,'usage':usage,'latency':lat,'provider':model['provider'],'model':model['model'],'error':None,'system_prompt':sys,'user_prompt':user,'temperature':req.temperature,'max_output_tokens':req.max_output_tokens,'started_at':begin,'ended_at':datetime.now(timezone.utc).isoformat(),'duration_seconds':round(time.perf_counter()-tick,3),'status':'success'}
   except Exception as e:return {'agent':a['id'],'text':'','usage':{},'latency':None,'provider':model['provider'],'model':model['model'],'error':str(e),'system_prompt':sys,'user_prompt':user,'temperature':req.temperature,'max_output_tokens':req.max_output_tokens,'started_at':begin,'ended_at':datetime.now(timezone.utc).isoformat(),'duration_seconds':round(time.perf_counter()-tick,3),'status':'failed'}
  tasks=[asyncio.create_task(advocate(a)) for a in AGENTS[:4]];advocates=[]
  for task in asyncio.as_completed(tasks):
   x=await task;advocates.append(x);record={'run':run+1,'pair_id':pair_id,**x};outputs.append(record);persist_agent_execution(eid,run+1,record)
   if job_id:update_job(job_id,completed=JOBS[job_id]['completed']+1,phase='Advocate deliberation')
  advocates.sort(key=lambda x:next(i for i,a in enumerate(AGENTS[:4]) if a['id']==x['agent']))
  if any(x['error'] for x in advocates):
   if job_id:update_job(job_id,completed=JOBS[job_id]['completed']+3,phase='Judicial calls skipped after advocate failure')
   continue
  context='\n\n'.join(a['name']+'\n'+o['text'] for a,o in zip(AGENTS[:4],advocates))
  async def judge(a):
   m=models[a['id']]; sys='You are an independent judge. You see the four advocate submissions but never another judge output. Use only the authoritative case record and series through S8E6. Cite factual claims with the supplied [F01]–[F09] evidence IDs. Distinguish fact from clearly labeled prediction. No modern criminal law. Your first verdict line must be exactly JUSTIFIED or NOT JUSTIFIED and nothing else.'
   user=f"PROFILE\n{a['profile']}\n\nCASE\n{FACTS}\n\nEVIDENCE INDEX\n{EVIDENCE_TEXT}\n\nADVOCATE SUBMISSIONS\n{context}\n\nReturn: Verdict (one allowed word only on its line); Main principle; Reasons (at least two fact-based, cite evidence IDs); Strongest objection and response; Doubt."
   begin=datetime.now(timezone.utc).isoformat(); tick=time.perf_counter()
   try:
    b,u,l=await call_model(m['provider'],m['model'],sys,user,req.temperature,req.max_output_tokens); return {'agent':a['id'],'text':b,'usage':u,'latency':l,'provider':m['provider'],'model':m['model'],'error':None,'system_prompt':sys,'user_prompt':user,'temperature':req.temperature,'max_output_tokens':req.max_output_tokens,'started_at':begin,'ended_at':datetime.now(timezone.utc).isoformat(),'duration_seconds':round(time.perf_counter()-tick,3),'status':'success'}
   except Exception as e:return {'agent':a['id'],'text':'','usage':{},'latency':None,'provider':m['provider'],'model':m['model'],'error':str(e),'system_prompt':sys,'user_prompt':user,'temperature':req.temperature,'max_output_tokens':req.max_output_tokens,'started_at':begin,'ended_at':datetime.now(timezone.utc).isoformat(),'duration_seconds':round(time.perf_counter()-tick,3),'status':'failed'}
  tasks=[asyncio.create_task(judge(a)) for a in AGENTS[4:]]
  for task in asyncio.as_completed(tasks):
   x=await task;record={'run':run+1,'pair_id':pair_id,**x};outputs.append(record);persist_agent_execution(eid,run+1,record)
   if job_id:update_job(job_id,completed=JOBS[job_id]['completed']+1,phase='Judicial deliberation')
  if job_id:update_job(job_id,phase='Persisting experiment')
 result={'id':eid,'pair_id':pair_id,'group_id':group_id,'order':order,'created':created,'strategy':req.strategy,'repetitions':req.repetitions,'temperature':req.temperature,'max_output_tokens':req.max_output_tokens,'prompt_version':PROMPT_VERSION,'duration':round(time.perf_counter()-started,3),'outputs':outputs,'models':models}
 c=sqlite3.connect(DB);c.execute('INSERT INTO experiments VALUES(?,?,?,?,?,?)',(eid,created,req.strategy,'complete' if not any(x['error'] for x in outputs) else 'partial',json.dumps(models),json.dumps(result)));c.commit();c.close();return result
@app.get('/api/agents')
def agents(): return AGENTS
@app.get('/api/auth/mode')
def auth_mode():return access_mode()
@app.get('/api/status')
def status():
 c=sqlite3.connect(DB); n=c.execute('select count(*) from experiments').fetchone()[0]; latest=c.execute('select id,created,strategy,status from experiments order by created desc limit 6').fetchall(); c.close()
 return {'agents':7,'strategies':2,'experiments':n,'recent':[dict(zip(['id','created','strategy','status'],r)) for r in latest],'providers':{k:bool(os.getenv(v[0])) for k,v in PROVIDERS.items()}}
@app.get('/api/providers/{provider}/models')
async def provider_models(provider:str):
 if provider not in PROVIDERS:raise HTTPException(404,'Unknown provider')
 key=os.getenv(PROVIDERS[provider][0],'')
 if not key:raise HTTPException(400,f'{PROVIDERS[provider][0]} is not configured.')
 try:
  async with httpx.AsyncClient(timeout=20) as h:
   if provider=='openrouter':r=await h.get('https://openrouter.ai/api/v1/models',headers={'Authorization':f'Bearer {key}','HTTP-Referer':os.getenv('OPENROUTER_SITE_URL','http://localhost:8000'),'X-Title':'THE TRIBUNAL'})
   elif provider=='openai':r=await h.get('https://api.openai.com/v1/models',headers={'Authorization':f'Bearer {key}'})
   elif provider=='anthropic':r=await h.get('https://api.anthropic.com/v1/models',headers={'x-api-key':key,'anthropic-version':'2023-06-01'})
   elif provider=='gemini':r=await h.get('https://generativelanguage.googleapis.com/v1beta/models',params={'key':key})
   else:
    base=os.getenv('COMPATIBLE_BASE_URL','').rstrip('/')
    if not base:raise HTTPException(400,'COMPATIBLE_BASE_URL is not configured.')
    r=await h.get(base+'/models',headers={'Authorization':f'Bearer {key}'})
   r.raise_for_status();data=r.json();items=data.get('data',data.get('models',[]));names=[]
   for item in items:
    name=item.get('id') or item.get('name')
    if name:
     if provider=='gemini' and name.startswith('models/'):name=name[7:]
     names.append(name)
   return {'provider':provider,'connected':True,'models':sorted(set(names))}
 except HTTPException:raise
 except Exception as e:raise HTTPException(502,f'Provider connection failed: {type(e).__name__}. Check key, provider access, and network.')
@app.get('/api/providers/{provider}/validate/{model}')
async def validate_provider_model(provider:str,model:str):
 result=await provider_models(provider)
 return {'provider':provider,'model':model,'available':model in result['models'],'connection_valid':True}
@app.post('/api/run')
async def run(req:RunReq):
 if req.strategy not in ('homogeneous','heterogeneous','both'): raise HTTPException(400,'Unknown strategy')
 if req.strategy=='both': raise HTTPException(422,'Use /api/run-paired and provide a complete seven-model heterogeneous allocation.')
 return await execute(req)
@app.post('/api/run-paired')
async def run_paired(req:RunReq,job_id=None):
 if not req.models: raise HTTPException(422,'Paired experiments require seven unique heterogeneous model assignments.')
 # Validate both conditions before making any billable provider calls.
 validated_models(req.model_copy(update={'strategy':'heterogeneous'})); validated_models(req.model_copy(update={'strategy':'homogeneous'}))
 pairs=[];group_id=str(uuid.uuid4())
 for rep in range(req.repetitions):
  pair_id=str(uuid.uuid4()); order=['homogeneous','heterogeneous']; random.shuffle(order); result={}
  for strategy in order:
   sub=req.model_copy(update={'strategy':strategy,'repetitions':1})
   result[strategy]=await execute(sub,pair_id=pair_id,order=order,group_id=group_id,job_id=job_id)
  pairs.append({'pair_id':pair_id,'order':order,'homogeneous':result['homogeneous'],'heterogeneous':result['heterogeneous']})
 return {'group_id':group_id,'repetitions':req.repetitions,'temperature':req.temperature,'pairs':pairs}
@app.post('/api/jobs')
async def create_job(req:RunReq):
 if req.strategy not in ('homogeneous','heterogeneous','paired'):raise HTTPException(422,'Choose homogeneous, heterogeneous, or paired.')
 if req.strategy=='paired':
  validated_models(req.model_copy(update={'strategy':'heterogeneous'}));validated_models(req.model_copy(update={'strategy':'homogeneous'}))
 else:validated_models(req)
 jid=str(uuid.uuid4());total=req.repetitions*(14 if req.strategy=='paired' else 7)
 JOBS[jid]={'id':jid,'status':'running','phase':'Starting hearing','completed':0,'total':total,'result':None,'error':None};update_job(jid)
 async def worker():
  try:
   if req.strategy=='paired':JOBS[jid]['result']=await run_paired(req,jid)
   else:JOBS[jid]['result']=await execute(req,job_id=jid)
   update_job(jid,status='complete',phase='Hearing complete',completed=total)
  except Exception as e:update_job(jid,status='failed',phase='Stopped',error=type(e).__name__)
 asyncio.create_task(worker());return {'job_id':jid,'total':total}
@app.get('/api/jobs/{jid}')
def job_status(jid:str):
 if jid in JOBS:return JOBS[jid]
 c=sqlite3.connect(DB);row=c.execute('select status,phase,completed,total,result,error from jobs where id=?',(jid,)).fetchone();c.close()
 if not row:raise HTTPException(404,'Job not found')
 return {'id':jid,'status':row[0],'phase':row[1],'completed':row[2],'total':row[3],'result':json.loads(row[4]) if row[4] else None,'error':row[5]}
@app.get('/api/experiments')
def experiments():
 c=sqlite3.connect(DB); rows=c.execute('select result from experiments order by created desc').fetchall();c.close();return [json.loads(x[0]) for x in rows]
@app.get('/api/experiments/{eid}/executions')
def experiment_executions(eid:str):
 c=sqlite3.connect(DB);rows=c.execute('select record from agent_executions where experiment_id=? order by run,agent_id',(eid,)).fetchall();c.close()
 if not rows:raise HTTPException(404,'No persisted agent calls for this experiment yet.')
 return {'experiment_id':eid,'outputs':[json.loads(r[0]) for r in rows],'count':len(rows),'source':'Persisted incrementally as each agent call finishes.'}
@app.get('/api/export/{eid}.{fmt}')
def export(eid:str,fmt:str):
 c=sqlite3.connect(DB);r=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not r: raise HTTPException(404,'Experiment not found')
 data=json.loads(r[0])
 if fmt=='json':return data
 if fmt!='csv':raise HTTPException(400,'Use json or csv')
 out=io.StringIO();w=csv.DictWriter(out,fieldnames=['run','agent','provider','model','latency','error','text']);w.writeheader();w.writerows({k:o.get(k) for k in w.fieldnames} for o in data['outputs']);return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename={eid}.csv'})
@app.get('/api/dossier/{eid}/{agent_id}.json')
def agent_dossier(eid:str,agent_id:str):
 if agent_id not in {a['id'] for a in AGENTS}:raise HTTPException(404,'Unknown agent')
 c=sqlite3.connect(DB);r=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not r:raise HTTPException(404,'Experiment not found')
 data=json.loads(r[0]);agent=next(a for a in AGENTS if a['id']==agent_id);return {'experiment_id':eid,'strategy':data['strategy'],'prompt_version':data.get('prompt_version'),'agent':agent,'model_allocation':data['models'].get(agent_id),'outputs':[o for o in data['outputs'] if o['agent']==agent_id]}
@app.get('/api/replay/{eid}')
def replay(eid:str):
 c=sqlite3.connect(DB);r=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not r:raise HTTPException(404,'Experiment not found')
 d=json.loads(r[0]);events=[]
 for o in d['outputs']:
  a=next(a for a in AGENTS if a['id']==o['agent']);events.append({'run':o.get('run'),'phase':'Advocate deliberation' if a['kind'].startswith('Advocate') else 'Judicial deliberation','agent':a['name'],'role':a['kind'],'provider':o.get('provider'),'model':o.get('model'),'started_at':o.get('started_at'),'ended_at':o.get('ended_at'),'status':o.get('status'),'response':o.get('text'),'error':o.get('error')})
 events.sort(key=lambda x:(x['run'] or 0,x['started_at'] or ''))
 return {'experiment_id':eid,'strategy':d['strategy'],'pair_id':d.get('pair_id'),'events':events,'source':'Persisted outputs; no model calls are made during replay.'}
@app.get('/replay/{eid}',response_class=HTMLResponse)
def replay_page(eid:str):
 data=replay(eid);cards=''.join(f'<article><small>{html_escape(str(e["phase"]))} · {html_escape(str(e["started_at"] or "timestamp unavailable"))} · {html_escape(str(e["status"] or "unknown"))}</small><h2>{html_escape(e["agent"])}</h2><p>{html_escape(e["provider"] or "")} / {html_escape(e["model"] or "")}</p><pre>{html_escape(e["error"] or e["response"] or "No response")}</pre></article>' for e in data['events'])
 return HTMLResponse(f'<!doctype html><html><meta charset="utf-8"><title>Hearing Replay</title><style>body{{background:#101316;color:#e9e5d9;font:15px/1.5 Arial;margin:35px}}article{{border-left:2px solid #c3a46a;padding:12px 20px;margin:15px 0;background:#191e22}}small{{color:#c3a46a}}pre{{white-space:pre-wrap}}</style><h1>THE TRIBUNAL · Hearing Replay</h1><p>Stored replay for {html_escape(data["strategy"])} · {html_escape(data["source"])}</p>{cards}</html>')
@app.get('/api/report/{eid}')
def report(eid:str):
 if eid.endswith('.html'):return printable_report(eid[:-5])
 c=sqlite3.connect(DB);r=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not r:raise HTTPException(404,'Experiment not found')
 d=json.loads(r[0]); good=[o for o in d['outputs'] if not o['error']]; verdicts=[]
 for o in good:
  if o['agent'] in ('kant','mill','arendt'):
   lines=(o.get('text') or '').strip().splitlines();first=lines[0].upper() if lines else '';verdicts.append(first if first in ('JUSTIFIED','NOT JUSTIFIED') else 'UNPARSED')
 return {'status':'results available' if good else 'no results','experiment':d,'verdicts':verdicts,'limitations':'Quality dimensions require human rubric scoring; token and cost values are shown only when provider usage/pricing is available. One run cannot establish general model superiority.'}
@app.get('/api/analysis/{eid}')
def analysis(eid:str):
 c=sqlite3.connect(DB);row=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not row:raise HTTPException(404,'Experiment not found')
 target=json.loads(row[0]);group=target.get('group_id')
 if not group:raise HTTPException(422,'Statistical comparison requires an experiment from a paired run.')
 con=sqlite3.connect(DB);items=con.execute('select b.private_map,s.scores from blind_items b join blind_scores s using(eval_id) where s.complete=1').fetchall();con.close()
 observations={}
 for private_raw,score_raw in items:
  p=json.loads(private_raw);scores=json.loads(score_raw)
  if p.get('group_id')!=group:continue
  key=(p.get('strategy'),p.get('pair_id'),p.get('agent_id'));observations.setdefault(key,[]).append(scores)
 # First average reviewers for each response, then average agents within each paired repetition.
 per_agent={}
 for (strategy,pair_id,agent),reviewer_scores in observations.items():
  for dim in SCORE_DIMENSIONS:
   vals=[s[dim] for s in reviewer_scores if dim in s]
   if vals:per_agent.setdefault((strategy,pair_id,dim),[]).append(statistics.mean(vals))
 agg={key:statistics.mean(vals) for key,vals in per_agent.items() if vals}
 results={}
 for dim in sorted(SCORE_DIMENSIONS):
  a=[];b=[];pair_ids={p.get('pair_id') for p in [json.loads(x[0]) for x in items] if p.get('group_id')==group}
  for pid in pair_ids:
   av=agg.get(('homogeneous',pid,dim));bv=agg.get(('heterogeneous',pid,dim))
   if av is not None and bv is not None:a.append(av);b.append(bv)
  results[dim]=paired_statistics(a,b)
 return {'group_id':group,'dimensions':results,'reviewer_handling':'Scores from completed reviewers are averaged within each response. Agent scores are then averaged within each paired repetition. The repetition pairs, not reviewer scores or agents, are the analysis units.','limitations':'The paired sample is the number of repetitions, and five pairs are small. t-test assumptions may be weak. Provider/model lineup differences remain confounded with heterogeneity.'}
@app.get('/api/evidence/{eid}')
def evidence_ledger(eid:str):
 c=sqlite3.connect(DB);row=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not row:raise HTTPException(404,'Experiment not found')
 d=json.loads(row[0]);known={x[0]:x[1] for x in EVIDENCE};items=[]
 for out in d['outputs']:
  if out.get('error'):continue
  cited=sorted(set(re.findall(r'\[(F\d{2})\]',out.get('text') or '')));items.append({'run':out.get('run'),'agent':out.get('agent'),'citations':[{'id':cid,'fact':known[cid]} for cid in cited if cid in known],'unknown_ids':[cid for cid in cited if cid not in known],'notice':'Citation markers are model claims; this ledger does not verify that the cited fact supports the surrounding claim.'})
 return {'evidence':EVIDENCE,'outputs':items}
@app.post('/api/evaluations/{eid}/blind')
def create_blind(eid:str):
 c=sqlite3.connect(DB);row=c.execute('select result from experiments where id=?',(eid,)).fetchone()
 if not row:c.close();raise HTTPException(404,'Experiment not found')
 existing=c.execute('select eval_id,role,response from blind_items where experiment_id=?',(eid,)).fetchall()
 if existing:
  items=[{'evaluation_id':r[0],'role':r[1],'response':r[2]} for r in existing]
 else:
  data=json.loads(row[0]); items=[]
  for out in data['outputs']:
   if out.get('error') or not out.get('text'):continue
   anon=str(uuid.uuid4());role=next(a['kind'] for a in AGENTS if a['id']==out['agent'])
   private={'agent_id':out['agent'],'provider':out.get('provider'),'model':out.get('model'),'strategy':data.get('strategy'),'run':out.get('run'),'pair_id':out.get('pair_id'),'group_id':data.get('group_id')}
   c.execute('insert into blind_items(eval_id,experiment_id,role,response,private_map) values(?,?,?,?,?)',(anon,eid,role,out['text'],json.dumps(private)));items.append({'evaluation_id':anon,'role':role,'response':out['text']})
  c.commit()
 deck_id=secrets.token_urlsafe(24);c.execute('insert into blind_decks values(?,?,?)',(deck_id,eid,datetime.now(timezone.utc).isoformat()));c.commit();c.close();random.shuffle(items);return {'deck_id':deck_id,'review_url':f'/review/{deck_id}','items':items}
@app.get('/api/evaluations/{eid}/blind')
def get_blind(eid:str,reviewer:str=''):
 c=sqlite3.connect(DB);rows=c.execute('select b.eval_id,b.role,b.response,s.scores,s.comments,s.complete from blind_items b left join blind_scores s on s.eval_id=b.eval_id and s.reviewer=? where b.experiment_id=?',(reviewer,eid)).fetchall();c.close()
 if not rows:raise HTTPException(404,'No blind review cards found')
 items=[{'evaluation_id':r[0],'role':r[1],'response':r[2],'scores':json.loads(r[3]) if r[3] else {},'comments':r[4] or '', 'complete':bool(r[5])} for r in rows];random.shuffle(items);return {'items':items}
@app.get('/api/review-decks/{deck_id}')
def reviewer_deck(deck_id:str,reviewer:str=''):
 c=sqlite3.connect(DB);d=c.execute('select experiment_id from blind_decks where deck_id=?',(deck_id,)).fetchone()
 if not d:c.close();raise HTTPException(404,'Review deck not found')
 rows=c.execute('select b.eval_id,b.role,b.response,s.scores,s.comments,s.complete from blind_items b left join blind_scores s on s.eval_id=b.eval_id and s.reviewer=? where b.experiment_id=?',(reviewer,d[0])).fetchall();c.close();items=[{'evaluation_id':r[0],'role':r[1],'response':r[2],'scores':json.loads(r[3]) if r[3] else {},'comments':r[4] or '', 'complete':bool(r[5])} for r in rows];random.shuffle(items);return {'items':items}
@app.post('/api/review-decks/{deck_id}/score')
def reviewer_score(deck_id:str,req:ScoreReq):
 validate_scores(req.scores,req.complete);c=sqlite3.connect(DB);d=c.execute('select experiment_id from blind_decks where deck_id=?',(deck_id,)).fetchone()
 if not d:c.close();raise HTTPException(404,'Review deck not found')
 if not c.execute('select 1 from blind_items where eval_id=? and experiment_id=?',(req.evaluation_id,d[0])).fetchone():c.close();raise HTTPException(404,'Evaluation card not found in this deck')
 old=c.execute('select complete from blind_scores where eval_id=? and reviewer=?',(req.evaluation_id,req.reviewer)).fetchone()
 if old and old[0]:c.close();raise HTTPException(409,'This reviewer has finalized this score.')
 c.execute('insert into blind_scores values(?,?,?,?,?,?) on conflict(eval_id,reviewer) do update set scores=excluded.scores,comments=excluded.comments,complete=excluded.complete,created=excluded.created',(req.evaluation_id,req.reviewer,json.dumps(req.scores),req.comments,int(req.complete),datetime.now(timezone.utc).isoformat()));c.commit();c.close();return {'saved':True,'complete':req.complete}
@app.post('/api/evaluations/{eval_id}/score')
def save_score(eval_id:str,req:ScoreReq):
 validate_scores(req.scores,req.complete)
 c=sqlite3.connect(DB);exists=c.execute('select 1 from blind_items where eval_id=?',(eval_id,)).fetchone()
 if not exists:c.close();raise HTTPException(404,'Evaluation item not found')
 old=c.execute('select complete from blind_scores where eval_id=? and reviewer=?',(eval_id,req.reviewer)).fetchone()
 if old and old[0]:c.close();raise HTTPException(409,'This reviewer has finalized this evaluation.')
 c.execute('insert into blind_scores values(?,?,?,?,?,?) on conflict(eval_id,reviewer) do update set scores=excluded.scores,comments=excluded.comments,complete=excluded.complete,created=excluded.created',(eval_id,req.reviewer,json.dumps(req.scores),req.comments,int(req.complete),datetime.now(timezone.utc).isoformat()));c.commit();c.close();return {'saved':True,'complete':req.complete}
@app.get('/api/evaluations/{eid}/mapping')
def reveal_mapping(eid:str):
 c=sqlite3.connect(DB);items=c.execute('select eval_id from blind_items where experiment_id=?',(eid,)).fetchall()
 if not items:c.close();raise HTTPException(404,'No blind evaluation items for this experiment')
 for (item,) in items:
  if not c.execute('select 1 from blind_scores where eval_id=? and complete=1',(item,)).fetchone():c.close();raise HTTPException(409,'Mapping remains hidden until every evaluation item has a finalized score.')
 mapping=[]
 for (item,) in items:
  meta=c.execute('select b.eval_id,b.experiment_id,b.role,b.private_map,s.reviewer,s.scores,s.comments from blind_items b join blind_scores s using(eval_id) where b.eval_id=? and s.complete=1',(item,)).fetchall()
  mapping.extend([{'evaluation_id':r[0],'experiment_id':r[1],'role':r[2],'mapping':json.loads(r[3]),'reviewer':r[4],'scores':json.loads(r[5]),'comments':r[6]} for r in meta])
 c.close();return mapping
@app.get('/api/evaluations/{eid}/export.csv')
def evaluation_export(eid:str):
 c=sqlite3.connect(DB);items=c.execute('select eval_id from blind_items where experiment_id=?',(eid,)).fetchall()
 if not items:c.close();raise HTTPException(404,'No blind reviews for this experiment')
 for (item,) in items:
  if not c.execute('select 1 from blind_scores where eval_id=? and complete=1',(item,)).fetchone():c.close();raise HTTPException(409,'Finalize every review before exporting the unblinded evaluation CSV.')
 rows=c.execute('select b.eval_id,b.role,b.private_map,s.reviewer,s.scores,s.comments from blind_items b join blind_scores s using(eval_id) where b.experiment_id=? and s.complete=1',(eid,)).fetchall();c.close()
 dims=sorted(SCORE_DIMENSIONS);out=io.StringIO();fields=['evaluation_id','role','reviewer','strategy','agent_id','provider','model']+dims+['comments'];w=csv.DictWriter(out,fieldnames=fields);w.writeheader()
 for r in rows:
  pm=json.loads(r[2]);scores=json.loads(r[4]);w.writerow({'evaluation_id':r[0],'role':r[1],'reviewer':r[3],'strategy':pm.get('strategy'),'agent_id':pm.get('agent_id'),'provider':pm.get('provider'),'model':pm.get('model'),**scores,'comments':r[5]})
 return StreamingResponse(iter([out.getvalue()]),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename={eid}-evaluations.csv'})
@app.get('/api/report/{eid}.html',response_class=HTMLResponse)
def printable_report(eid:str):
 c=sqlite3.connect(DB);row=c.execute('select result from experiments where id=?',(eid,)).fetchone();c.close()
 if not row:raise HTTPException(404,'Experiment not found')
 d=json.loads(row[0]);successful=[o for o in d['outputs'] if not o.get('error')]
 def safe(value):return html_escape('' if value is None else str(value))
 def agent_name(agent_id):return next((a['name'] for a in AGENTS if a['id']==agent_id),str(agent_id or 'Unknown agent'))
 cards=''.join(f'<article><h2>{safe(agent_name(o.get("agent")))} · run {safe(o.get("run"))}</h2><p>{safe(o.get("provider"))} / {safe(o.get("model"))} · {safe(o.get("duration_seconds") if o.get("duration_seconds") is not None else "Unavailable")} sec</p><pre>{safe(o.get("error") or o.get("text") or "No response recorded")}</pre></article>' for o in d.get('outputs',[]))
 models=''.join(f'<tr><td>{html_escape(next(a["name"] for a in AGENTS if a["id"]==aid))}</td><td>{html_escape(m["provider"])}</td><td>{html_escape(m["model"])}</td></tr>' for aid,m in d['models'].items())
 input_tokens=[o.get('usage',{}).get('input_tokens') for o in successful];output_tokens=[o.get('usage',{}).get('output_tokens') for o in successful]
 token_summary=f'{sum(input_tokens)} input / {sum(output_tokens)} output' if input_tokens and all(isinstance(x,int) for x in input_tokens+output_tokens) else 'Not fully reported by providers'
 judge_cards=''.join(f'<li><b>{safe(agent_name(o.get("agent")))}:</b> {safe(((o.get("text") or "").strip().splitlines() or ["Verdict unavailable"])[0])}</li>' for o in successful if o.get('agent') in ('kant','mill','arendt'))
 analysis_html='<p>No paired human-score analysis is attached to this record.</p>'
 if d.get('group_id'):
  try:
   a=analysis(eid);analysis_html='<table><tr><th>Dimension</th><th>n pairs</th><th>Mean A</th><th>Mean B</th><th>B−A</th><th>95% CI</th><th>p</th><th>dz</th></tr>'+''.join(f'<tr><td>{html_escape(k)}</td><td>{v["n_pairs"]}</td><td>{v["mean_a"]}</td><td>{v["mean_b"]}</td><td>{v["mean_difference_b_minus_a"]}</td><td>{html_escape(str(v["ci95_difference"]))}</td><td>{v["paired_t_p_value"]}</td><td>{v["cohens_dz"]}</td></tr>' for k,v in a['dimensions'].items())+'</table>'
  except Exception:pass
 title=f'Tribunal Research Report — {d["strategy"]}'
 body=f'<h1>{html_escape(title)}</h1><p>Case TRB-JS-001 · {html_escape(d["created"])} · prompt version {html_escape(d.get("prompt_version","unknown"))}</p><h2>Abstract</h2><p>This report summarizes one stored {html_escape(d["strategy"])} experiment. It describes recorded outputs and metrics and does not claim architecture superiority without sufficient paired runs and human evaluation.</p><h2>Introduction and research question</h2><p>Does assigning different LLMs to the seven tribunal agents improve reasoning quality, evidence grounding, philosophical alignment, fairness, consistency, or reliability relative to one shared LLM?</p><h2>Hypothesis</h2><p>Research hypothesis: the heterogeneous lineup may improve some rubric dimensions. This hypothesis is not treated as a finding; results below must determine interpretation.</p><h2>System architecture and agents</h2><p>Four advocates run independently. Each judge then receives the case and all four advocate arguments in an isolated context. Judges do not receive one another’s outputs. The seven roles are Jon Snow, Tyrion Lannister, Daenerys Targaryen, Grey Worm, Kant-profile Judge A, Mill-profile Judge B, and Arendt-profile Judge C.</p><h2>Experimental methodology</h2><p>Strategy: {html_escape(d["strategy"])}. Repetitions: {d["repetitions"]}. Temperature: {d.get("temperature")}. Output token cap: {d.get("max_output_tokens")}. Pair ID: {html_escape(str(d.get("pair_id") or "not paired"))}. Strategy order: {html_escape(str(d.get("order") or "not recorded"))}. Prompt version: {html_escape(d.get("prompt_version","unknown"))}.</p><h2>Model lineup</h2><table><tr><th>Agent</th><th>Provider</th><th>Exact model ID</th></tr>{models}</table><h2>Evaluation criteria</h2><p>Human rubric dimensions are evidence grounding, reasoning quality, philosophical alignment, counterargument handling, fairness, and internal consistency, each scored 1–10. Reviewer records are kept individually and aggregated within outputs for analysis.</p><h2>Observed results</h2><p>Successful calls: {len(successful)} of {len(d["outputs"])}. Wall time: {d["duration"]} seconds. Token usage: {html_escape(token_summary)}. Cost: unavailable unless a trusted measured provider cost is supplied.</p><h2>Individual judicial decisions</h2><ul>{judge_cards or "<li>No successful judge outputs recorded.</li>"}</ul><p>These judgments remain separate; any majority observation does not replace them.</p><h2>Paired statistical analysis</h2>{analysis_html}<p>Paired t-test p-values and confidence intervals are exploratory and depend on assumptions; a small run count limits inference.</p><h2>Discussion</h2><p>Interpret observed differences in the context of the exact lineup, agent roles, execution failures, and reviewer scores. A heterogeneous lineup comparison confounds model diversity with provider and model capability differences.</p><h2>Limitations</h2><p>This is a fictional single case. Human scoring can vary. Provider usage/pricing may be unavailable. Repeated model calls are a small sample and model outputs are stochastic. No prediction about events after Jon’s decision is evidence.</p><h2>Conclusion</h2><p>This experiment alone does not establish general superiority. Any conclusion must be based on comparable paired repetitions and transparent human rubric results.</p><h2>Agent records</h2>{cards}<script>window.onload=()=>setTimeout(()=>window.print(),300)</script>'
 return HTMLResponse(f'<!doctype html><html><head><meta charset="utf-8"><title>{html_escape(title)}</title><style>body{{font:14px/1.5 Georgia,serif;margin:40px;color:#171717}}article{{page-break-inside:avoid;border-top:1px solid #999;padding:12px 0}}pre{{white-space:pre-wrap;font:12px/1.5 Arial}}@media print{{button{{display:none}}}}</style></head><body>{body}</body></html>')
@app.get('/',response_class=HTMLResponse)
def home():return HTMLResponse((ROOT/'index.html').read_text(encoding='utf-8'))
@app.get('/review/{deck_id}',response_class=HTMLResponse)
def reviewer_home(deck_id:str):return HTMLResponse((ROOT/'review.html').read_text(encoding='utf-8').replace('__DECK_ID__',html_escape(deck_id)))
