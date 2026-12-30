"""Run the local acceptance demonstration and save readable evidence."""
from app.service import store, Runner, run_ablation
import json
import uuid
from pathlib import Path

out=[]
for scenario in ("standard","guardrails"):
 rid=store.new_run(scenario); result=Runner(rid,budget=20,max_steps=4).execute(scenario)
 store.finish(rid,result["status"],result["summary"])
 out.append({"scenario":scenario,"run_id":rid,"summary":result["summary"],"calls":result["calls"],"traces":result["traces"]})
cache_runner=Runner(f"assessment-cache-hit-{uuid.uuid4()}")
first,first_hit=cache_runner.call("lookup_ticket",{"ticket_id":"T-104"})
second,second_hit=cache_runner.call("lookup_ticket",{"ticket_id":"T-104"})
out.append({"scenario":"cache-demonstration","first_call_cache_hit":first_hit,"repeated_call_cache_hit":second_hit,"response_envelope":second,"traces":store.traces(cache_runner.rid)})
report=run_ablation();out.append({"ablation":report})
Path("../evidence").mkdir(exist_ok=True)
Path("../evidence/assessment-demo.json").write_text(json.dumps(out,indent=2),encoding="utf-8")
print(json.dumps(out,indent=2))
