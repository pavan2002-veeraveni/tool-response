import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
import pytest
from app.core import envelope, ToolError, shape, canonical_call, redact
from app.main import app
from app.service import Runner, GOALS, database_path, store, run_ablation

client=TestClient(app)

def test_envelope_success_and_failure():
 assert set(envelope({"x":1}))=={"ok","data","error","meta"}
 err=envelope(error=ToolError("X","transient","retry",True)); assert not err["ok"] and err["error"]["retryable"]
 secured=envelope({"api_key":"private","safe":"visible"},error=ToolError("X","user_fixable","invalid",details={"password":"private"}),access_token="private",token_count=12)
 assert secured["data"]=={"api_key":"[REDACTED]","safe":"visible"}
 assert secured["error"]["details"]=={"password":"[REDACTED]"}
 assert secured["meta"]=={"access_token":"[REDACTED]","token_count":12}

def test_budget_is_enforced_and_marked():
 x=shape({"data":"long "*100},12);assert x["token_count"]<=12 and x["truncated"]
 assert x["token_count"]==shape({"data":"long "*100},12)["token_count"]
 for invalid_budget in (0,-1,True):
  with pytest.raises(ValueError): shape({"data":"x"},invalid_budget)

def test_shape_summarizes_scalar_fields_before_text_truncation():
 result=shape({"history":["created","triaged"],"owner":"Mina Chen","ticket_id":"T-104","status":"open"},20)
 assert result["summarized"] and result["truncated"]
 assert result["content"]=={"owner":"Mina Chen","ticket_id":"T-104","status":"open"}
 assert result["token_count"]<=20

def test_sensitive_fields_are_redacted():
 assert redact({"api_key":"private","token":"private","token_count":42,"tokenizer":"utf8-bytes-div-4-v1","safe":"visible"})=={"api_key":"[REDACTED]","token":"[REDACTED]","token_count":42,"tokenizer":"utf8-bytes-div-4-v1","safe":"visible"}

def test_vercel_database_uses_writable_ephemeral_path_by_default(monkeypatch):
 monkeypatch.delenv("DATABASE_PATH",raising=False)
 monkeypatch.setenv("VERCEL","1")
 assert database_path().as_posix()=="/tmp/tool_response.db"
 monkeypatch.setenv("DATABASE_PATH","/mnt/data/tool_response.db")
 assert database_path().as_posix()=="/mnt/data/tool_response.db"

def test_run_cache_key_is_stable_and_scoped():
 assert canonical_call("a",{"x":1},"r")[1]==canonical_call("a",{"x":1},"r")[1]
 assert canonical_call("a",{"x":1},"r")[1]!=canonical_call("a",{"x":2},"r")[1]
 assert canonical_call("a",{"x":1},"r")[1]!=canonical_call("a",{"x":1},"r2")[1]

def test_cache_hit_and_miss_are_traced():
 r=Runner(f"test-cache-{uuid.uuid4()}"); first,hit1=r.call("lookup_ticket",{"ticket_id":"T-104"});second,hit2=r.call("lookup_ticket",{"ticket_id":"T-104"})
 assert first==second and not hit1 and hit2
 from app.service import store
 events=[t["event"] for t in store.traces(r.rid)]
 assert "cache.miss" in events and "cache.hit" in events

def test_guardrails_quarantine_retry_timeout_and_step_cap():
 rid=f"test-guardrails-{uuid.uuid4()}";result=Runner(rid,budget=40,max_steps=4).execute("guardrails")
 events=[t["event"] for t in result["traces"]]
 assert "model.quarantine" in events and "tool.retry" in events and "agent.step_cap" in events
 assert result["summary"]["steps"]==4
 assert len(result["calls"])==4
 calls={call["tool"]:call for call in result["calls"]}
 assert "[quarantined]" in calls
 assert calls["[quarantined]"]["response"]["error"]["code"]=="INVALID_MODEL_OUTPUT"
 assert calls["[quarantined]"]["response"]["error"]["category"]=="user_fixable"
 assert "simulate_invalid" not in calls
 assert calls["simulate_transient"]["attempts"]==2
 assert calls["simulate_fatal"]["response"]["error"]["category"]=="fatal"
 assert calls["simulate_fatal"]["attempts"]==0
 assert any(t["event"]=="tool.timeout" for t in result["traces"])
 assert any(t["event"]=="tool.attempt" and json.loads(t["payload"])["response"]["error"]["category"]=="transient" for t in result["traces"])
 retry_delays=[json.loads(t["payload"])["delay_ms"] for t in result["traces"] if t["event"]=="tool.retry"]
 assert retry_delays==[100,200]
 assert any(c["response"].get("error") and c["response"]["error"]["code"]=="TOOL_TIMEOUT" for c in result["calls"])
 assert any(t["event"]=="budget.truncated" for t in result["traces"])
 timeout=next(c["response"] for c in result["calls"] if c["response"].get("error") and c["response"]["error"]["code"]=="TOOL_TIMEOUT")
 assert 250<=timeout["meta"]["duration_ms"]<1250 and timeout["meta"]["timeout_ms"]==250
 assert not timeout["error"]["retryable"]
 natural=Runner(f"guardrails-natural-end-{uuid.uuid4()}",max_steps=6).execute("guardrails")
 assert natural["summary"]["steps"]==5
 assert "agent.step_cap" not in [t["event"] for t in natural["traces"]]

def test_fixture_success_and_invalid_argument():
 a=Runner("test-run").execute("standard",GOALS[0]["goal"]);assert a["summary"]["success"]
 b=Runner("bad-arg").call("lookup_ticket",{"ticket_id":"none"})[0];assert b["error"]["category"]=="user_fixable"
 invalid=Runner("invalid-arguments").call("lookup_ticket",{"ticket":"T-104"})[0]
 assert invalid["error"]["code"]=="INVALID_ARGUMENT"
 with pytest.raises(ValueError): Runner("bad-limit",max_steps=0)
 with pytest.raises(ValueError): Runner("bad-budget",budget=0)
 with pytest.raises(ValueError): Runner("bad-mode",mode="unknown")

def test_store_serializes_concurrent_trace_writes():
 rid=f"concurrent-trace-{uuid.uuid4()}"
 with ThreadPoolExecutor(max_workers=8) as pool:
  list(pool.map(lambda index: store.trace(rid,"parallel.write",{"index":index}),range(40)))
 assert len(store.traces(rid))==40

def test_invalid_planned_arguments_are_quarantined_before_dispatch():
 runner=Runner(f"invalid-plan-{uuid.uuid4()}")
 request=runner._validate_model_output({"tool":"lookup_ticket","arguments":{"ticket":"T-104"}})
 assert request is None and not runner.calls
 assert "model.quarantine" in [trace["event"] for trace in store.traces(runner.rid)]

def test_every_fixture_returns_a_typed_envelope():
 for index,goal in enumerate(GOALS):
  response,_=Runner(f"envelope-{index}").call(goal["tool"],goal["args"])
  assert set(response)=={"ok","data","error","meta"}
  assert response["ok"] and response["error"] is None

def test_ablation_is_generated_for_ten_goals():
 r=run_ablation();assert len(r["goals"])==10 and r["raw"]["goals"]==10 and r["shaped"]["goals"]==10
 assert r["observation_budget"]==20
 assert r["raw"]["successes"]==10
 assert r["shaped"]["successes"]==r["raw"]["successes"]==10
 expected_by_goal={g["id"]:g["expected"] for g in GOALS}
 assert all(set(x["modes"])=={"raw","shaped"} for x in r["goals"])
 for row in r["goals"]:
  for mode in ("raw","shaped"):
   result=row["modes"][mode]
   assert result["success"]==(expected_by_goal[row["goal_id"]].lower() in json.dumps(result["observation"]).lower())
   assert result["tokens"]<=r["observation_budget"] if mode=="shaped" else result["tokens"]>0
   saved=store.run(result["run_id"])
   assert saved["status"]==("completed" if result["success"] else "partial")
   assert json.loads(saved["summary"])["success"]==result["success"]
   events=[trace["event"] for trace in store.traces(result["run_id"])]
   assert ("observation.raw" if mode=="raw" else "observation.shaped") in events
 assert any(row["modes"]["shaped"]["truncated"] for row in r["goals"])
 assert any(row["modes"]["shaped"]["summarized"] for row in r["goals"])

def test_unknown_goal_is_rejected_by_api():
 response=client.post("/api/runs",json={"goal":"run a different tool"})
 assert response.status_code==422

def test_invalid_run_limits_are_rejected_by_api():
 response=client.post("/api/runs",json={"budget":3})
 assert response.status_code==422
 response=client.post("/api/runs",json={"max_steps":0})
 assert response.status_code==422
 response=client.post("/api/runs",json={"scenario":"unsupported"})
 assert response.status_code==422
 response=client.post("/api/runs",json={"budget":80,"extra":True})
 assert response.status_code==422

def test_api_run_is_persisted_with_correlated_traces():
 health=client.get("/api/health")
 assert health.status_code==200 and health.json()["status"]=="ready"
 created=client.post("/api/runs",json={"goal":GOALS[0]["goal"]})
 assert created.status_code==200
 run_id=created.json()["run_id"]
 details=client.get(f"/api/runs/{run_id}")
 assert details.status_code==200 and details.json()["summary"]["success"]
 events=[trace["event"] for trace in details.json()["traces"]]
 assert {"model.output","tool.result","observation.shaped","run.completed"}.issubset(events)
