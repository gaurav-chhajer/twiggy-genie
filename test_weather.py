import asyncio
from datetime import datetime
from zoneinfo import ZoneInfo
import httpx
import pytest
from commerce import CITIES, create_user, access, TOOLS, safe, dishes
from constraints import apply_constraints
from weather import Weather, get_weather, weather_intent, weather_reply, _cache

@pytest.mark.parametrize("temperature,code,precipitation,expected",[
    (33,0,0,"hot"),(14,1,0,"cool"),(27,63,0.5,"rainy"),
    (34,95,0,"rainy"),(25,2,0,"mild"),
])
def test_weather_categories(temperature,code,precipitation,expected):
    assert Weather("Bengaluru",temperature,code,precipitation,"now").category==expected

@pytest.mark.parametrize("message",["Recommend food for today's weather","rainy day snacks","mausam ke hisaab se kuch suggest karo"])
def test_weather_intent(message):
    assert weather_intent(message)

def test_weather_fetch_city_cache_and_outage():
    async def run():
        _cache.clear()
        seen=[]
        timestamp=datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="minutes")
        def respond(request):
            seen.append(request)
            assert float(request.url.params["latitude"])==CITIES["Bengaluru"][0]
            assert float(request.url.params["longitude"])==CITIES["Bengaluru"][1]
            return httpx.Response(200,json={"current":{"temperature_2m":32.5,"weather_code":0,"precipitation":0,"time":timestamp}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            first=await get_weather("Bengaluru",client)
            second=await get_weather("Bengaluru",client)
            assert first==second and first.category=="hot" and len(seen)==1
        _cache.clear()
        async with httpx.AsyncClient(transport=httpx.MockTransport(lambda request:httpx.Response(503))) as client:
            assert await get_weather("Mumbai",client) is None
        _cache.clear()
    asyncio.run(run())

@pytest.mark.parametrize("temp,code,category",[(33,0,"hot"),(15,1,"cool"),(25,63,"rainy")])
def test_weather_recommendations_keep_cart_and_respect_profile(temp,code,category):
    async def run():
        t=create_user({"diet":"veg","city":"Bengaluru","allergens":["peanut"],"budget":300})
        access(t,apply_constraints,{"message":"recommend weather food under 300, no peanuts"})
        p,c=access(t,lambda p,s:(p,s["constraints"]))
        found=[]
        async def invoke(name,args):
            result=access(t,TOOLS[name],args)
            found.extend(result.get("dishes",[]))
            return result
        async def fetch(city):return Weather(city,temp,code,0,"2026-12-22T10:00")
        reply=await weather_reply("Recommend food for today's weather",p,c,access(t,TOOLS["view_cart"]),invoke,fetch)
        assert category in reply and "Open-Meteo" in reply and found
        assert all(safe(d,p) and d["price"]<=300 for d in found)
        assert not access(t,TOOLS["view_cart"])["items"]
    asyncio.run(run())

def test_weather_order_requires_preview_and_outage_disclosed():
    async def run():
        t=create_user({"diet":"veg","city":"Bengaluru","allergens":["peanut"],"budget":500})
        p=access(t,lambda p,s:p)
        async def invoke(name,args):return access(t,TOOLS[name],args)
        async def fetch(city):return None
        reply=await weather_reply("order weather appropriate food",p,{},access(t,TOOLS["view_cart"]),invoke,fetch)
        assert "temporarily unavailable" in reply and "preview" in reply
        assert access(t,lambda p,s:bool(s["preview"]))
        assert not access(t,lambda p,s:s["orders"])
        assert access(t,TOOLS["view_cart"])["total"]<=500
    asyncio.run(run())

def test_secondary_provider_forecast_fallback_and_cache():
    from datetime import timezone
    from weather import MET_ENDPOINT,_met_cache,_met_retry
    async def run():
        _cache.clear();_met_cache.clear();_met_retry.clear()
        seen=[]
        timestamp=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00","Z")
        def respond(request):
            seen.append(str(request.url))
            if "open-meteo" in str(request.url):return httpx.Response(503)
            assert "TwiggyGenie" in request.headers["User-Agent"]
            return httpx.Response(200,json={"properties":{"timeseries":[{"time":timestamp,"data":{"instant":{"details":{"air_temperature":16}},"next_1_hours":{"summary":{"symbol_code":"rain"},"details":{"precipitation_amount":1}}}}]}})
        async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
            first=await get_weather("Delhi",client)
            assert first and first.source=="MET Norway forecast" and first.category=="rainy"
            second=await get_weather("Delhi",client)
            assert first==second and len(seen)==2
            _cache.clear()
            third=await get_weather("Delhi",client)
            assert third and third.source=="MET Norway forecast" and len(seen)==3
        _cache.clear();_met_cache.clear();_met_retry.clear()
    asyncio.run(run())
