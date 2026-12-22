"""End-to-end weather recommendation and explicit ordering against a running service."""
import os
import httpx
BASE=os.getenv("TEST_URL","http://127.0.0.1:8788")
with httpx.Client(base_url=BASE,timeout=100) as client:
    response=client.post("/api/eval/token",json={"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":300})
    response.raise_for_status()
    headers={"Authorization":"Bearer "+response.json()["token"]}
    def chat(message):
        r=client.post("/api/chat",headers=headers,json={"message":message})
        r.raise_for_status()
        return r.json()
    result=chat("Recommend food for today's weather under 300, no peanuts")
    actual_weather=("Open-Meteo" in result["reply"] or "MET Norway" in result["reply"])
    assert actual_weather or "temporarily unavailable" in result["reply"]
    assert not result["cart"]["items"]
    assert all(t["name"]=="search_restaurants" for t in result["tool_calls"])
    print("Current weather source used:",actual_weather,flush=True)
    result=chat("Order weather appropriate food under 300")
    cart=result["cart"]
    assert cart["items"] and cart["total"]<=300 and cart["pending_confirmation"]
    assert all(d["veg_type"]=="veg" and "peanut" not in d["allergens"] for d in cart["items"])
    assert not client.get("/api/orders",headers=headers).json()
    result=chat("yes")
    assert "Order placed" in result["reply"]
    print("Weather recommendations, safe preview and explicit confirmation passed.")
