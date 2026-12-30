from __future__ import annotations
import json, os, sqlite3, time, uuid, threading
from pathlib import Path
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from .core import ToolError, envelope, shape, canonical_call, redact, token_count

def database_path() -> Path:
 configured=os.environ.get("DATABASE_PATH")
 if configured: return Path(configured)
 if os.environ.get("VERCEL")=="1": return Path("/tmp/tool_response.db")
 return Path("./data/tool_response.db")

DB_PATH=database_path()
ToolName=Literal["lookup_ticket","service_status","lookup_build","on_call","release_info","incident","latency","deployment","simulate_transient","simulate_timeout","simulate_fatal"]

class PlannedToolCall(BaseModel):
 model_config=ConfigDict(extra="forbid")
 tool: ToolName
 arguments: dict[str,Any]

class StrictArguments(BaseModel):
 model_config=ConfigDict(extra="forbid")

class TicketArguments(StrictArguments):
 ticket_id: str=Field(min_length=1,max_length=32)

class ServiceArguments(StrictArguments):
 service: str=Field(min_length=1,max_length=64)

class BuildArguments(StrictArguments):
 build_id: str=Field(min_length=1,max_length=32)

class TeamArguments(StrictArguments):
 team: str=Field(min_length=1,max_length=64)

class IncidentArguments(StrictArguments):
 incident_id: str=Field(min_length=1,max_length=32)

class RegionArguments(StrictArguments):
 region: str=Field(min_length=1,max_length=64)

class DeploymentArguments(StrictArguments):
 deployment_id: str=Field(min_length=1,max_length=32)

class EmptyArguments(StrictArguments):
 pass

ARGUMENT_SCHEMAS: dict[ToolName,type[StrictArguments]]={
 "lookup_ticket":TicketArguments,
 "service_status":ServiceArguments,
 "lookup_build":BuildArguments,
 "on_call":TeamArguments,
 "release_info":ServiceArguments,
 "incident":IncidentArguments,
 "latency":RegionArguments,
 "deployment":DeploymentArguments,
 "simulate_transient":EmptyArguments,
 "simulate_timeout":EmptyArguments,
 "simulate_fatal":EmptyArguments,
}

GOALS=[
 {"id":"G01","goal":"Find the owner of ticket T-104","tool":"lookup_ticket","args":{"ticket_id":"T-104"},"expected":"Mina Chen"},
 {"id":"G02","goal":"Find priority of ticket T-207","tool":"lookup_ticket","args":{"ticket_id":"T-207"},"expected":"high"},
 {"id":"G03","goal":"Look up ticket T-311","tool":"lookup_ticket","args":{"ticket_id":"T-311"},"expected":"resolved"},
 {"id":"G04","goal":"Find service status","tool":"service_status","args":{"service":"payments"},"expected":"operational"},
 {"id":"G05","goal":"Find build 8421 result","tool":"lookup_build","args":{"build_id":"8421"},"expected":"passed"},
 {"id":"G06","goal":"Get on-call contact","tool":"on_call","args":{"team":"platform"},"expected":"Jules Park"},
 {"id":"G07","goal":"Get current release","tool":"release_info","args":{"service":"web"},"expected":"v2.8.1"},
 {"id":"G08","goal":"Find incident INC-9 status","tool":"incident","args":{"incident_id":"INC-9"},"expected":"monitoring"},
 {"id":"G09","goal":"Get region latency","tool":"latency","args":{"region":"us-east"},"expected":"42 ms"},
 {"id":"G10","goal":"Find deployment owner","tool":"deployment","args":{"deployment_id":"D-18"},"expected":"Ari Patel"},
]
FIXTURES={
 "lookup_ticket":{"T-104":{"ticket_id":"T-104","owner":"Mina Chen","status":"open","priority":"normal","history":["created","triaged"]},"T-207":{"ticket_id":"T-207","owner":"Owen Lee","status":"open","priority":"high"},"T-311":{"ticket_id":"T-311","owner":"Sam Rivera","status":"resolved","priority":"low"}},
 "service_status":{"payments":{"service":"payments","status":"operational","region":"global","checks":["api","queue","database"]}},
 "lookup_build":{"8421":{"build_id":"8421","result":"passed","duration_seconds":183}},
 "on_call":{"platform":{"team":"platform","contact":"Jules Park","rotation":"primary"}},
 "release_info":{"web":{"service":"web","version":"v2.8.1","channel":"stable"}},
 "incident":{"INC-9":{"incident_id":"INC-9","status":"monitoring","severity":"SEV-3"}},
 "latency":{"us-east":{"region":"us-east","latency":"42 ms","sample_window":"5m"}},
 "deployment":{"D-18":{"deployment_id":"D-18","owner":"Ari Patel","status":"complete"}},
}

class Store:
 def __init__(self) -> None:
  DB_PATH.parent.mkdir(parents=True,exist_ok=True)
  self.db=sqlite3.connect(DB_PATH,check_same_thread=False); self.db.row_factory=sqlite3.Row
  self.lock=threading.RLock()
  self.db.executescript('''CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY,scenario TEXT,status TEXT,summary TEXT,created REAL);
  CREATE TABLE IF NOT EXISTS traces(id INTEGER PRIMARY KEY,run_id TEXT,ts REAL,event TEXT,payload TEXT);
  CREATE TABLE IF NOT EXISTS ablations(id TEXT PRIMARY KEY,created REAL,report TEXT);'''); self.db.commit()
 def trace(self,rid: str,event: str,payload: Any) -> None:
  serialized=json.dumps(redact(payload))
  with self.lock:
   self.db.execute("INSERT INTO traces(run_id,ts,event,payload) VALUES(?,?,?,?)",(rid,time.time(),event,serialized)); self.db.commit()
 def new_run(self,scenario: str) -> str:
  rid=str(uuid.uuid4())
  with self.lock:
   self.db.execute("INSERT INTO runs VALUES(?,?,?,?,?)",(rid,scenario,"running","{}",time.time()));self.db.commit()
  return rid
 def finish(self,rid: str,status: str,summary: dict[str,Any]) -> None:
  with self.lock:
   self.db.execute("UPDATE runs SET status=?,summary=? WHERE id=?",(status,json.dumps(summary),rid));self.db.commit()
 def run(self,rid: str) -> dict[str,Any] | None:
  with self.lock: r=self.db.execute("SELECT * FROM runs WHERE id=?",(rid,)).fetchone()
  return dict(r) if r else None
 def runs(self,limit: int=30) -> list[dict[str,Any]]:
  with self.lock: return [dict(r) for r in self.db.execute("SELECT * FROM runs ORDER BY created DESC LIMIT ?",(limit,))]
 def traces(self,rid: str) -> list[dict[str,Any]]:
  with self.lock: return [dict(r) for r in self.db.execute("SELECT * FROM traces WHERE run_id=? ORDER BY id",(rid,))]
 def save_ablation(self,report: dict[str,Any]) -> str:
  aid=str(uuid.uuid4())
  with self.lock:
   self.db.execute("INSERT INTO ablations VALUES(?,?,?)",(aid,time.time(),json.dumps(report)));self.db.commit()
  return aid
 def get_ablation(self,aid: str) -> dict[str,Any] | None:
  with self.lock: r=self.db.execute("SELECT * FROM ablations WHERE id=?",(aid,)).fetchone()
  return dict(r) if r else None

store=Store()

class Runner:
 def __init__(self,rid: str,mode: str="shaped",budget: int=80,max_steps: int=6) -> None:
  if mode not in ("raw","shaped"): raise ValueError("mode must be raw or shaped")
  if not isinstance(budget,int) or isinstance(budget,bool) or not 1<=budget<=2000: raise ValueError("budget must be between 1 and 2000")
  if not isinstance(max_steps,int) or isinstance(max_steps,bool) or max_steps<1: raise ValueError("max_steps must be a positive integer")
  self.rid=rid;self.mode=mode;self.budget=budget;self.max_steps=min(max_steps,12);self.cache: dict[str,dict[str,Any]]={};self.calls: list[dict[str,Any]]=[]
 def call(self,tool: str,args: dict[str,Any]) -> tuple[dict[str,Any],bool]:
  try:
   schema=ARGUMENT_SCHEMAS[tool]
   args=schema.model_validate(args).model_dump()
  except (KeyError,ValidationError):
   result=envelope(error=ToolError("INVALID_ARGUMENT","user_fixable","Tool arguments failed schema validation",False,{"tool":tool}))
   self._trace("tool.validation_failed",{"tool":tool,"code":"INVALID_ARGUMENT"})
   self._trace("tool.result",{"tool":tool,"response":result,"attempts":0})
   self.calls.append({"tool":tool,"arguments":redact(args),"response":result,"cache_hit":False,"attempts":0})
   return result,False
  canonical,key=canonical_call(tool,args,self.rid)
  if key in self.cache:
   self._trace("cache.hit",{"tool":tool,"cache_key":key});return self.cache[key],True
  self._trace("cache.miss",{"tool":tool,"cache_key":key})
  started=time.perf_counter(); result=None; attempts=0
  # local fixtures are immediate; guards are also exercised through scenario controls.
  if tool=="simulate_transient":
   attempts=2
   for attempt,delay in ((1,100),(2,200)):
    failure=envelope(error=ToolError("TEMPORARY_UNAVAILABLE","transient","Temporary fixture failure",True))
    self._trace("tool.attempt",{"tool":tool,"attempt":attempt,"response":failure})
    self._trace("tool.retry",{"attempt":attempt,"delay_ms":delay,"max_attempts":3});time.sleep(delay/1000)
   result=envelope({"status":"recovered"},duration_ms=round((time.perf_counter()-started)*1000,3),attempts=attempts)
  elif tool=="simulate_timeout":
   finished=threading.Event()
   def slow_fixture(): time.sleep(.5); finished.set()
   threading.Thread(target=slow_fixture,daemon=True).start()
   completed=finished.wait(timeout=.25);duration=round((time.perf_counter()-started)*1000,3)
   if completed: result=envelope({"status":"completed"},duration_ms=duration,timeout_ms=250)
   else:
    self._trace("tool.timeout",{"timeout_ms":250,"duration_ms":duration})
    result=envelope(error=ToolError("TOOL_TIMEOUT","transient","Timed out; automatic retry is disabled to avoid duplicate work",False),duration_ms=duration,attempts=1,timeout_ms=250)
  elif tool=="simulate_fatal": result=envelope(error=ToolError("TOOL_UNAVAILABLE","fatal","The requested fixture tool is unavailable",False))
  else:
   items=FIXTURES.get(tool,{})
   ident=next(iter(args.values()),""); data=items.get(str(ident))
   if data is None: result=envelope(error=ToolError("INVALID_ARGUMENT","user_fixable","No fixture matches the supplied identifier",False,{"tool":tool}))
   else: result=envelope(data, duration_ms=round((time.perf_counter()-started)*1000,3), source="deterministic-local-fixture")
  self._trace("tool.result",{"tool":tool,"response":result,"attempts":attempts})
  if result["ok"]: self.cache[key]=result
  self.calls.append({"tool":tool,"arguments":redact(args),"response":result,"cache_hit":False,"attempts":attempts})
  return result,False
 def execute(self, scenario: str="standard",goal: str | None=None) -> dict[str,Any]:
  steps=0; complete=False
  goal="Find the owner of ticket T-104" if goal is None else goal
  if scenario not in ("standard","guardrails"): raise ValueError("scenario must be standard or guardrails")
  chosen=next((g for g in GOALS if g["goal"]==goal),None)
  if scenario=="standard" and chosen is None: raise ValueError("goal is not supported")
  if chosen is None: chosen=GOALS[0]
  if scenario=="guardrails":
   plan=[("simulate_invalid",{}),("simulate_transient",{}),("simulate_timeout",{}),("simulate_fatal",{}),("lookup_ticket",{"ticket_id":"T-104"})]
   for tool,args in plan:
    if steps>=self.max_steps:
     self._trace("agent.step_cap",{"step_cap":self.max_steps,"stopped":True});break
    steps+=1
    output={"tool":tool,"arguments":args}
    request=self._validate_model_output(output)
    if request is None:
     resp=envelope(error=ToolError("INVALID_MODEL_OUTPUT","user_fixable","Tool request failed schema validation",False))
     self.calls.append({"tool":"[quarantined]","arguments":{},"response":resp,"cache_hit":False,"attempts":0})
    else:
     resp,_=self.call(request.tool,request.arguments)
    shaped=shape(resp.get("data") if resp["ok"] else {"error":resp["error"]},self.budget);self.calls[-1]["observation"]=shaped
    self._trace("observation.shaped",{"tool":tool,"observation":shaped})
    if shaped["truncated"]: self._trace("budget.truncated",{"tool":tool,"budget":self.budget,"token_count":shaped["token_count"]})
  else:
   steps=1
   request=self._validate_model_output({"tool":chosen["tool"],"arguments":chosen["args"]})
   if request is None:
    resp=envelope(error=ToolError("INVALID_MODEL_OUTPUT","user_fixable","Tool request failed schema validation",False))
    self.calls.append({"tool":"[quarantined]","arguments":{},"response":resp,"cache_hit":False,"attempts":0})
    hit=False
   else:
    resp,hit=self.call(request.tool,request.arguments)
   raw_content=resp["data"] if resp["ok"] else {"error":resp["error"]}
   if self.mode=="raw":
    observation={"content":raw_content,"token_count":token_count(raw_content),"budget":None,"truncated":False,"summarized":False,"tokenizer":"utf8-bytes-div-4-v1","validation":"valid"}
   else:
    observation=shape(raw_content,self.budget)
   self.calls[-1]["cache_hit"]=hit;self.calls[-1]["observation"]=observation
   observed=observation["content"]
   complete=resp["ok"] and chosen["expected"].lower() in json.dumps(observed).lower()
   self._trace("observation.raw" if self.mode=="raw" else "observation.shaped",{"tool":chosen["tool"],"observation":observation})
   if self.mode!="raw" and observation["truncated"]: self._trace("budget.truncated",{"tool":chosen["tool"],"budget":self.budget,"token_count":observation["token_count"]})
   self._trace("run.completed",{"success":complete,"steps":steps})
  summary={"success":complete,"steps":steps,"step_cap":self.max_steps,"tool_calls":len(self.calls),"cache_hits":sum(c["cache_hit"] for c in self.calls),"tokens":sum(c.get("observation",{}).get("token_count",0) for c in self.calls),"mode":self.mode,"fixture":"deterministic local fixture"}
  return {"run_id":self.rid,"status":"completed" if complete or scenario=="guardrails" else "partial","scenario":scenario,"goal":goal,"summary":summary,"calls":self.calls,"traces":store.traces(self.rid)}
 def _validate_model_output(self,output: Any) -> PlannedToolCall | None:
  try:
   request=PlannedToolCall.model_validate(output)
   argument_schema=ARGUMENT_SCHEMAS[request.tool]
   validated_arguments=argument_schema.model_validate(request.arguments)
   request=request.model_copy(update={"arguments":validated_arguments.model_dump()})
  except (KeyError,ValidationError):
   self._trace("model.output",{"valid":False,"fixture":"local-planner"})
   self._trace("model.quarantine",{"reason":"tool request failed schema validation","reinject":False})
   return None
  self._trace("model.output",{"valid":True,"fixture":"local-planner","tool":request.tool,"arguments":request.arguments})
  return request
 def _trace(self,event: str,payload: Any) -> None: store.trace(self.rid,event,payload)

def run_ablation() -> dict[str,Any]:
 observation_budget=20
 results=[]
 for goal in GOALS:
  row={"goal_id":goal["id"],"goal":goal["goal"],"modes":{}}
  for mode in ("raw","shaped"):
   rid=store.new_run(f"ablation-{mode}");r=Runner(rid,mode,budget=observation_budget);run=r.execute("standard",goal["goal"]);store.finish(rid,run["status"],run["summary"]);call=run["calls"][0]
   observed=call["observation"]["content"]
   success=run["summary"]["success"]
   row["modes"][mode]={"run_id":rid,"success":success,"observation":observed,"tokens":token_count(observed),"truncated":False if mode=="raw" else call["observation"]["truncated"],"summarized":False if mode=="raw" else call["observation"]["summarized"],"tool_calls":1,"retries":call["attempts"],"duration_ms":call["response"]["meta"].get("duration_ms",0)}
  results.append(row)
 def aggregate(mode):
  vals=[x["modes"][mode] for x in results];return {"successes":sum(v["success"] for v in vals),"goals":len(vals),"success_rate":sum(v["success"] for v in vals)/len(vals),"mean_tokens":round(sum(v["tokens"] for v in vals)/len(vals),2),"mean_duration_ms":round(sum(v["duration_ms"] for v in vals)/len(vals),3),"total_tool_calls":sum(v["tool_calls"] for v in vals),"total_retries":sum(v["retries"] for v in vals)}
 report={"methodology":f"Ten fixed fixture goals; raw payloads are compared with observations shaped to a {observation_budget}-token budget. The expected-substring rubric is evaluated against each mode's actual observation. Offline token estimate is ceil(UTF-8 bytes / 4). Timings measure local lookup and are not representative of a provider.","observation_budget":observation_budget,"raw":aggregate("raw"),"shaped":aggregate("shaped"),"goals":results,"fixture":"deterministic local fixture"}
 report["id"]=store.save_ablation(report);return report
