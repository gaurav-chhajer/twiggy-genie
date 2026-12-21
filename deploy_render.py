"""Create the free Render web service using private local credentials."""
import os
import time
import httpx
from dotenv import dotenv_values

config=dotenv_values(".env",encoding="utf-8-sig")
key=config.get("RENDER_API_KEY") or os.getenv("RENDER_API_KEY")
database=config.get("DATABASE_URL") or os.getenv("DATABASE_URL")
groq=config.get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY")
if not key or not database:
    raise SystemExit("Set RENDER_API_KEY and DATABASE_URL in .env first.")
if not database.startswith(("postgresql://","postgres://","postgresql+psycopg://")):
    raise SystemExit("Use a persistent PostgreSQL database URL.")
repo="https://github.com/gaurav-chhajer/twiggy-genie"
variables={"DATABASE_URL":database,"GROQ_MODEL":"openai/gpt-oss-20b","INTERNAL_URL":"http://127.0.0.1:10000","PYTHON_VERSION":"3.12.8"}
if groq: variables["GROQ_API_KEY"]=groq
with httpx.Client(base_url="https://api.render.com/v1",headers={"Authorization":"Bearer "+key},timeout=45) as client:
    response=client.get("/owners")
    response.raise_for_status()
    owners=response.json()
    owner_id=config.get("RENDER_OWNER_ID")
    if not owner_id:
        if len(owners)!=1: raise SystemExit("Set RENDER_OWNER_ID to the intended workspace ID.")
        owner_id=owners[0]["owner"]["id"]
    response=client.get("/services",params={"ownerId":owner_id,"name":"twiggy-genie"})
    response.raise_for_status()
    existing=[x["service"] for x in response.json() if x["service"]["name"]=="twiggy-genie"]
    if existing:
        service=existing[0]
        if service.get("serviceDetails",{}).get("plan")!="free": raise SystemExit("Existing service is not on the free plan.")
        response=client.put(f"/services/{service['id']}/env-vars",json=[{"key":k,"value":v} for k,v in variables.items()])
        response.raise_for_status()
    else:
        payload={"type":"web_service","name":"twiggy-genie","ownerId":owner_id,"repo":repo,"branch":"main","autoDeployTrigger":"commit","envVars":[{"key":k,"value":v} for k,v in variables.items()],"serviceDetails":{"runtime":"python","plan":"free","region":"singapore","healthCheckPath":"/","envSpecificDetails":{"buildCommand":"pip install -r requirements.txt","startCommand":"uvicorn app:app --host 0.0.0.0 --port $PORT"}}}
        response=client.post("/services",json=payload)
        if response.status_code!=201:
            print("Render creation failed with status",response.status_code)
            raise SystemExit(1)
        service=response.json()["service"]
    url=service["serviceDetails"]["url"]
    print("Render URL:",url,flush=True)
    for turn in range(60):
        try:
            health=httpx.get(url,timeout=20)
            if health.status_code==200 and "twiggy" in health.text.lower():
                print("Deployment responds successfully.",flush=True)
                break
        except httpx.HTTPError: pass
        time.sleep(10)
    else: raise SystemExit("Deployment is still unavailable; inspect Render deploy logs.")

