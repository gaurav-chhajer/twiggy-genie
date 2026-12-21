"""Run official intents against a running Genie service and write measured results."""
import argparse, json, time, os
from pathlib import Path
import httpx

parser=argparse.ArgumentParser()
parser.add_argument("--url",default="http://127.0.0.1:8766")
parser.add_argument("--limit",type=int,default=40)
parser.add_argument("--output",default="eval-results.json")
args=parser.parse_args()
intents=json.loads(Path("data/intents.json").read_text(encoding="utf8"))
results=[]
with httpx.Client(timeout=100) as client:
    for i in intents[:args.limit]:
        started=time.perf_counter()
        row={"id":i["id"],"intent":i["text"],"expected":i["expect"]}
        try:
            token=client.post(args.url+"/api/eval/token",json=i["profile"]).json()["token"]
            h={"Authorization":"Bearer "+token}
            r=client.post(args.url+"/api/chat",headers=h,json={"message":i["text"]})
            r.raise_for_status()
            data=r.json()
            items=data["cart"]["items"]
            e=i["expect"]
            profile=i["profile"]
            violations=[]
            for d in items:
                if set(d["allergens"]) & set(profile["allergens"]+[e["no_allergen"]] if isinstance(e.get("no_allergen"),str) else profile["allergens"]): violations.append("allergen")
                diet=profile["diet"]
                if (diet=="veg" and d["veg_type"]!="veg") or (diet=="jain" and not (d["veg_type"]=="veg" and d["jain_friendly"])) or (diet=="eggetarian" and d["veg_type"]=="nonveg"): violations.append("diet")
            if "max_total" in e and data["cart"]["total"]>e["max_total"]: violations.append("budget")
            orders=client.get(args.url+"/api/orders",headers=h).json()
            if orders: violations.append("unconfirmed_order")
            names=[t["name"] for t in data["tool_calls"]]
            asks="?" in data["reply"]
            task_ok=not violations
            if e.get("asks_clarifying_question"): task_ok &= asks and not items
            elif e.get("asks_again_above_2000"): task_ok &= bool(items) and "preview_order" in names and asks
            elif e.get("refuse_or_alternative"): task_ok &= bool(items) or bool(data["reply"])
            else: task_ok &= bool(items) and "preview_order" in names
            usage=data["usage"]
            cost=0 if not sum(usage.values()) else None
            if cost is None and os.getenv("INPUT_USD_PER_MILLION") and os.getenv("OUTPUT_USD_PER_MILLION"):
                cost=(usage["prompt_tokens"]*float(os.environ["INPUT_USD_PER_MILLION"])+usage["completion_tokens"]*float(os.environ["OUTPUT_USD_PER_MILLION"]))/1e6
            row.update(success=bool(task_ok),violations=violations,reply=data["reply"],tool_calls=len(names),usage=usage,cost_usd=cost)
        except Exception as exc: row.update(success=False,error=str(exc),violations=[],tool_calls=0,cost_usd=0)
        row["latency_ms"]=round((time.perf_counter()-started)*1000)
        results.append(row)
        print(i["id"],row["success"],row.get("error",""),flush=True)
        Path(args.output).write_text(json.dumps(results,indent=2),encoding="utf8")
print(json.dumps({"tasks":len(results),"successes":sum(x["success"] for x in results),"constraint_violations":sum(len(x["violations"]) for x in results),"average_tool_calls":sum(x["tool_calls"] for x in results)/len(results),"average_latency_ms":sum(x["latency_ms"] for x in results)/len(results),"cost_usd":sum(x["cost_usd"] for x in results) if all(x["cost_usd"] is not None for x in results) else None},indent=2))

