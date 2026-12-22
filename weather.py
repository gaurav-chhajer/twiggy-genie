"""Weather-aware recommendations for the non-commercial Twiggy demo.

Open-Meteo provides model-based current conditions. Only city-centre coordinates
are sent, and the six supported cities share a short in-process cache.
"""
import math
import logging
from email.utils import parsedate_to_datetime
import re
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import httpx
from commerce import CITIES
from fallback import describe, QUANTITIES, quantity_of
from constraints import normalize

SOURCE="https://open-meteo.com/"
ENDPOINT="https://api.open-meteo.com/v1/forecast"
_cache={}
_met_cache={}
_met_retry={}
TTL=600
MET_ENDPOINT="https://api.met.no/weatherapi/locationforecast/2.0/compact"
LOG=logging.getLogger(__name__)

@dataclass(frozen=True)
class Weather:
    city: str
    temperature: float
    code: int
    precipitation: float
    observed_at: str
    source: str = "Open-Meteo"

    @property
    def category(self):
        if self.precipitation>0 or self.code in {51,53,55,56,57,61,63,65,66,67,71,73,75,77,80,81,82,85,86,95,96,99}:
            return "rainy"
        if self.temperature>=30:return "hot"
        if self.temperature<=18:return "cool"
        return "mild"

def weather_intent(message):
    return bool(re.search(r"\b(weather|mausam|baarish|barish|rainy|raining|hot day|cold day|chilly|heatwave)\b",normalize(message)))

async def get_met_weather(city,client=None):
    """Use MET Norway's global forecast when current-weather access fails.

    Cache the forecast series for at least three hours, respecting Expires.
    Select the point nearest the current time when using that cached series.
    """
    now=time.monotonic()
    if _met_retry.get(city,0)>now:return None
    entry=_met_cache.get(city)
    if not entry or entry[0]<=now:
        lat,lng=CITIES[city]
        params={"lat":round(lat,4),"lon":round(lng,4)}
        headers={"User-Agent":"TwiggyGenie/1.0 (https://github.com/gaurav-chhajer/twiggy-genie)"}
        try:
            if client is None:
                async with httpx.AsyncClient(timeout=6) as session:
                    response=await session.get(MET_ENDPOINT,params=params,headers=headers)
            else:response=await client.get(MET_ENDPOINT,params=params,headers=headers)
            response.raise_for_status()
            series=response.json()["properties"]["timeseries"]
            ttl=10800
            if response.headers.get("Expires"):
                expires=parsedate_to_datetime(response.headers["Expires"])
                ttl=max(ttl,(expires-datetime.now(timezone.utc)).total_seconds())
            entry=(now+ttl,series)
            _met_cache[city]=entry
        except (httpx.HTTPError,KeyError,ValueError,TypeError) as exc:
            LOG.warning("MET Norway weather unavailable: %s",type(exc).__name__)
            _met_retry[city]=now+300
            return None
    try:
        utc=datetime.now(timezone.utc)
        def timestamp(point):return datetime.fromisoformat(point["time"].replace("Z","+00:00"))
        point=min(entry[1],key=lambda item:abs((timestamp(item)-utc).total_seconds()))
        if abs((timestamp(point)-utc).total_seconds())>7200:return None
        data=point["data"]
        temp=float(data["instant"]["details"]["air_temperature"])
        upcoming=data.get("next_1_hours",{})
        symbol=upcoming.get("summary",{}).get("symbol_code","").lower()
        precip=float(upcoming.get("details",{}).get("precipitation_amount",0))
        if not math.isfinite(temp) or not -40<=temp<=60 or not math.isfinite(precip) or precip<0:return None
        wet=any(word in symbol for word in ("rain","sleet","snow","thunder"))
        local=timestamp(point).astimezone(ZoneInfo("Asia/Kolkata")).isoformat(timespec="minutes").split("+")[0]
        return Weather(city,temp,63 if wet else 0,precip,local,"MET Norway forecast")
    except (KeyError,ValueError,TypeError):
        return None

async def get_weather(city,client=None):
    if city not in CITIES:return None
    entry=_cache.get(city)
    if entry and entry[0]>time.monotonic():return entry[1]
    lat,lng=CITIES[city]
    params={"latitude":lat,"longitude":lng,"current":"temperature_2m,weather_code,precipitation","timezone":"Asia/Kolkata"}
    try:
        if client is None:
            async with httpx.AsyncClient(timeout=5) as session:
                response=await session.get(ENDPOINT,params=params)
        else:response=await client.get(ENDPOINT,params=params)
        response.raise_for_status()
        current=response.json()["current"]
        t=float(current["temperature_2m"])
        rainfall=float(current["precipitation"])
        code=int(current["weather_code"])
        timestamp=str(current["time"])
        if not math.isfinite(t) or not math.isfinite(rainfall) or not -40<=t<=60 or rainfall<0:
            raise ValueError("Invalid observation")
        observed=datetime.fromisoformat(timestamp)
        if observed.tzinfo is None:observed=observed.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
        age=(datetime.now(ZoneInfo("Asia/Kolkata"))-observed).total_seconds()
        if age>7200 or age < -1800:raise ValueError("Observation is not current")
        result=Weather(city,t,code,rainfall,timestamp)
    except (httpx.HTTPError,KeyError,ValueError,TypeError) as exc:
        LOG.warning("Open-Meteo weather unavailable: %s",type(exc).__name__)
        fallback_weather=await get_met_weather(city,client)
        _cache[city]=(time.monotonic()+(TTL if fallback_weather else 60),fallback_weather)
        return fallback_weather
    _cache[city]=(time.monotonic()+TTL,result)
    return result

PREFERENCES={
    "rainy":("warm comfort food",("idli sambar","pav bhaji","dal makhani","khichdi","dosa")),
    "cool":("warming meals",("millet khichdi","dal makhani","biryani","paneer","idli sambar")),
    "hot":("lighter meals",("salad","lemon rice","sprouts chaat","fruit custard","idli sambar")),
    "mild":("a balanced meal",("veg thali","rice","dosa","khichdi","salad")),
}

async def weather_reply(message,profile,constraints,cart,invoke,fetcher=get_weather):
    """Recommend safe catalogue dishes from current weather and explicit limits."""
    weather=await fetcher(profile["city"])
    if weather:
        category=weather.category
        reason,terms=PREFERENCES[category]
        intro=f"{weather.city} is currently about {weather.temperature:g} C with {category} conditions ({weather.source}, {weather.observed_at.replace('T',' ')} IST). I'd suggest {reason}."
    else:
        hour=datetime.now(ZoneInfo("Asia/Kolkata")).hour
        meal="breakfast" if hour<11 else "lunch" if hour<16 else "snack" if hour<19 else "dinner"
        terms={"breakfast":("dosa","idli","upma"),"lunch":("rice","thali","khichdi"),"snack":("chaat","vada pav","dosa"),"dinner":("biryani","dal","rice")}[meal]
        intro=f"Live weather for {profile['city']} is temporarily unavailable. Here are suitable {meal} options based on local time."
    normalized=normalize(message)
    ordering=bool(re.search(r"^(?:please )?(?:order|add|get me)\b|\b(?:i want to order|please order)\b",normalized))
    qmatch=re.search(r"\b(?:order|add|get me)\s+(\d+|"+"|".join(QUANTITIES)+r")\b",normalized) if ordering else None
    q=quantity_of(qmatch[1]) if qmatch else 1
    if not 1<=q<=100:return intro+" Please choose a quantity from 1 to 100."
    budget=constraints.get("max_total",profile["budget"])
    args={"diet":constraints.get("diet",profile["diet"]),"allergens":list(set(profile["allergens"])|set(constraints.get("allergens",[]))),"max_price":budget/q,"limit":10}
    for key in ("max_eta","min_spice","max_spice"):
        if key in constraints:args[key]=constraints[key]
    candidates=[]
    seen=set()
    for term in terms:
        result=await invoke("search_restaurants",{**args,"query":term})
        for dish in result.get("dishes",[]):
            if dish["id"] not in seen:
                candidates.append(dish)
                seen.add(dish["id"])
                break
        if len(candidates)>=3:break
    if not candidates:
        # Weather preferences are optional; user constraints remain hard limits.
        result=await invoke("search_restaurants",args)
        candidates=result.get("dishes",[])[:3]
        intro+=" No preferred weather-specific dishes match your constraints, so these are other safe options."
    if not candidates:
        return intro+" No dishes match your budget and dietary requirements. Would you like to adjust your budget?"
    if ordering:
        chosen=candidates[0]
        existing={i["id"]:i["quantity"] for i in cart["items"]} if "add" in normalize(message).split() else {}
        existing[chosen["id"]]=existing.get(chosen["id"],0)+q
        updated=await invoke("replace_cart",{"items":existing})
        if updated.get("error"):return intro+" "+updated["error"]+". Your cart is unchanged."
        return intro+" "+describe(await invoke("preview_order",{}))
    lines="\n".join(f"- {item['name']} from {item['restaurant_name']}: Rs. {item['price']}, {item['eta_minutes']} min" for item in candidates)
    return intro+"\n"+lines+"\nWhich one would you like to add?"
