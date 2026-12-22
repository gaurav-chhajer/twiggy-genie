"""Exercise the real HTTP service, including group isolation and multistep agent ordering."""
import os
import httpx
BASE=os.getenv("TEST_URL","http://127.0.0.1:8780")
with httpx.Client(base_url=BASE,timeout=100) as c:
    def token(**p):
        r=c.post("/api/eval/token",json={"diet":"veg","city":"Bengaluru","budget":500,**p});r.raise_for_status()
        return {"Authorization":"Bearer "+r.json()["token"]}
    host=token(allergens=["peanut"])
    guest=token(diet="jain",allergens=["dairy"])
    def chat(h,msg):
        r=c.post("/api/chat",headers=h,json={"message":msg});r.raise_for_status();return r.json()
    assert not chat(host,"hello")["cart"]["items"]
    assert not chat(host,"track my order")["cart"]["items"]
    reply=chat(host,"kuch teekha veg mangwa do 300 ke andar, peanuts nahi")
    assert reply["cart"]["items"] and reply["cart"]["total"]<=300
    assert all("peanut" not in x["allergens"] for x in reply["cart"]["items"])
    first=reply["cart"]["items"][0]
    reply=chat(host,"make it two")
    if reply["cart"]["total"]<=300 and first["price"]*2<=300:
        assert reply["cart"]["items"][0]["quantity"]==2
    chat(host,"no")
    chat(host,"yes")
    assert c.get("/api/orders",headers=host).json()==[]
    chat(host,"review my cart")
    chat(host,"haan")
    assert len(c.get("/api/orders",headers=host).json())==1
    status=chat(host,"track my order")
    assert "Order " in status["reply"] and not status["cart"]["items"]
    inv=c.post("/api/group",headers=host).json()["code"]
    url="/api/group/"+inv
    result=c.get(url+"/search",headers=guest);result.raise_for_status()
    selected=result.json()["dishes"][0]
    assert selected["jain_friendly"] and "dairy" not in selected["allergens"]
    r=c.post(url+"/items",headers=guest,json={"dish_id":selected["id"],"quantity":1});r.raise_for_status()
    assert c.get("/api/cart",headers=host).json()["items"][0]["id"]==selected["id"]
    assert c.get("/api/cart",headers=guest).json()["items"]==[]
    assert c.delete(url,headers=guest).status_code==400
    assert c.delete(url,headers=host).status_code==200
    assert c.get(url,headers=guest).status_code==400
    print("Hinglish, multi-turn quantity, declined preview, confirm, shared cart and revocation passed")
    high=token(city="Pune",budget=400)
    preview=chat(high,"order 10 paneer biryanis for the office")
    assert preview["cart"]["total"]>2000 and preview["cart"]["pending_confirmation"]
    first=chat(high,"yes")
    assert first["cart"]["pending_confirmation"]["acknowledged"]
    assert not c.get("/api/orders",headers=high).json()
    second=chat(high,"yes")
    assert len(c.get("/api/orders",headers=high).json())==1 and not second["cart"]["items"]
    assert second["cart"]["pending_confirmation"] is None
    print("High-value checkout required two separate approvals.")

