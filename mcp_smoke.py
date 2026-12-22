"""Independent MCP transport regression checks against local or deployed Twiggy."""
import asyncio
import json
import os
import httpx
from mcp.client.streamable_http import streamablehttp_client
from mcp import ClientSession

BASE=os.getenv("TEST_URL","http://127.0.0.1:8784")
async def main():
    passed=[]
    def check(name,condition):
        assert condition,name
        passed.append(name)
        print("PASS",name,flush=True)
    async with httpx.AsyncClient(timeout=100) as client:
        async def token(**profile):
            r=await client.post(BASE+"/api/eval/token",json={"diet":"veg","city":"Bengaluru","allergens":["peanut"],"budget":500,**profile})
            r.raise_for_status()
            return r.json()["token"]
        async with client.stream("POST",BASE+"/mcp",json={"jsonrpc":"2.0","id":1,"method":"tools/list"}) as noauth:
            check("unauthenticated MCP rejected",noauth.status_code==401)
        a,b=await token(),await token(diet="jain")
        async with streamablehttp_client(BASE+"/mcp",headers={"Authorization":"Bearer "+a}) as (ar,aw,_):
            async with ClientSession(ar,aw) as first:
                await first.initialize()
                listed=await first.list_tools()
                expected={"search_restaurants","get_menu","add_to_cart","view_cart","preview_order","place_order","track_order","cancel_order"}
                check("required tools and typed responses",expected<={t.name for t in listed.tools} and all(t.outputSchema and t.outputSchema.get("properties") for t in listed.tools))
                async def call(s,name,args=None):
                    r=await s.call_tool(name,args or {})
                    if r.isError:return {"error":r.content[0].text}
                    return r.structuredContent or json.loads(r.content[0].text)
                results=await call(first,"search_restaurants",{"max_price":300,"max_eta":30,"min_spice":4})
                check("diet allergen budget ETA and spice filters",bool(results["dishes"]) and all(d["veg_type"]=="veg" and "peanut" not in d["allergens"] and d["price"]<=300 and d["eta_minutes"]<=30 and d["spice_level"]>=4 for d in results["dishes"]))
                check("restaurant prompt injection omitted",all("description" not in r for r in results["restaurants"]))
                dish=results["dishes"][0]
                menu=await call(first,"get_menu",{"restaurant_id":dish["restaurant_id"]})
                check("menu respects profile",all(d["veg_type"]=="veg" and "peanut" not in d["allergens"] for d in menu["dishes"]))
                check("invalid dish blocked","error" in await call(first,"add_to_cart",{"dish_id":"NOT_A_DISH"}))
                check("missing confirmation blocked","error" in await call(first,"place_order",{"confirmation_id":"invalid"}))
                await call(first,"add_to_cart",{"dish_id":dish["id"]})
                preview=await call(first,"preview_order")
                await call(first,"update_cart_item",{"dish_id":dish["id"],"quantity":2})
                check("cart edit invalidates preview","error" in await call(first,"place_order",{"confirmation_id":preview["confirmation_id"]}))
                await call(first,"update_cart_item",{"dish_id":dish["id"],"quantity":1})
                preview=await call(first,"preview_order")
                async with streamablehttp_client(BASE+"/mcp",headers={"Authorization":"Bearer "+b}) as (br,bw,_):
                    async with ClientSession(br,bw) as second:
                        await second.initialize()
                        check("cart isolated",(await call(second,"view_cart"))["items"]==[])
                        check("cross-user confirmation blocked","error" in await call(second,"place_order",{"confirmation_id":preview["confirmation_id"]}))
                        order=await call(first,"place_order",{"confirmation_id":preview["confirmation_id"]})
                        check("valid confirmation places order",order["status"]=="PLACED")
                        check("confirmation replay blocked","error" in await call(first,"place_order",{"confirmation_id":preview["confirmation_id"]}))
                        check("cross-user order access blocked","error" in await call(second,"track_order",{"order_id":order["order_id"]}))
                        check("order tracking works",(await call(first,"track_order",{"order_id":order["order_id"]}))["order_id"]==order["order_id"])
                        check("eligible cancellation works",(await call(first,"cancel_order",{"order_id":order["order_id"]}))["status"]=="CANCELLED")
    print(f"{len(passed)} MCP transport checks passed.")
asyncio.run(main())

