import os, json, secrets, hashlib, hmac, math, time
from pathlib import Path
from sqlalchemy import create_engine, text

ROOT = Path(__file__).parent
DATA = ROOT / "data"
URL = os.getenv("DATABASE_URL", "sqlite:///" + str(ROOT / "twiggy.db"))
URL = URL.replace("postgres://", "postgresql+psycopg://").replace("postgresql://", "postgresql+psycopg://")
db = create_engine(URL, pool_pre_ping=True)
restaurants = {r["id"]: r for r in json.loads((DATA / "restaurants.json").read_text(encoding="utf-8"))}
dishes = {d["id"]: d for d in json.loads((DATA / "dishes.json").read_text(encoding="utf-8"))}
CITIES = {"Bengaluru": (12.9716,77.5946), "Mumbai": (19.076,72.8777), "Delhi": (28.6139,77.209), "Hyderabad": (17.385,78.4867), "Chennai": (13.0827,80.2707), "Pune": (18.5204,73.8567)}
ALLERGENS = {"peanut","soy","shellfish","gluten","dairy","egg","tree_nut"}
class Rejected(ValueError): pass

with db.begin() as c:
    c.execute(text("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, email TEXT UNIQUE, password TEXT, token TEXT UNIQUE, profile TEXT NOT NULL, state TEXT NOT NULL)"))
    c.execute(text("CREATE TABLE IF NOT EXISTS group_invites (code_hash TEXT PRIMARY KEY, owner_id TEXT NOT NULL, expires_at DOUBLE PRECISION NOT NULL)"))

def hash_password(password, salt=None):
    salt = salt or secrets.token_hex(16)
    return salt + ":" + hashlib.scrypt(password.encode(), salt=salt.encode(), n=16384,r=8,p=1).hex()

def profile(data):
    if not isinstance(data,dict): raise Rejected("Profile must be a JSON object")
    diet = data.get("diet","veg")
    city = data.get("city","Bengaluru")
    allergens = data.get("allergens",[])
    budget = data.get("budget",500)
    if diet not in ("veg","jain","eggetarian","nonveg") or city not in CITIES or not isinstance(allergens,list) or any(not isinstance(a,str) or a not in ALLERGENS for a in allergens) or type(budget) not in (int,float) or not 0 < budget <= 100000:
        raise Rejected("Invalid profile")
    lat,lng = CITIES[city]
    try: lat,lng=float(data.get("lat",lat)),float(data.get("lng",lng))
    except (ValueError,TypeError): raise Rejected("Invalid location coordinates")
    if not (-90<=lat<=90 and -180<=lng<=180): raise Rejected("Invalid location coordinates")
    return dict(diet=diet,city=city,allergens=allergens,budget=budget,address=str(data.get("address","City centre"))[:500],lat=lat,lng=lng)

def create_user(data, email=None, password=None):
    p = profile(data)
    token = secrets.token_urlsafe(32)
    with db.begin() as c:
        c.execute(text("INSERT INTO users VALUES (:id,:email,:password,:token,:profile,:state)"),dict(id=secrets.token_hex(16),email=email,password=hash_password(password) if password else None,token=hashlib.sha256(token.encode()).hexdigest(),profile=json.dumps(p),state=json.dumps(dict(cart={},version=0,preview=None,orders={},chat=[]))))
    return token

def login(email,password):
    with db.begin() as c:
        row=c.execute(text("SELECT * FROM users WHERE email=:email"),{"email":email}).mappings().first()
        if not row or not row["password"] or not hmac.compare_digest(row["password"],hash_password(password,row["password"].split(":")[0])):
            raise Rejected("Invalid credentials")
        token=secrets.token_urlsafe(32)
        c.execute(text("UPDATE users SET token=:token WHERE id=:id"),dict(token=hashlib.sha256(token.encode()).hexdigest(),id=row["id"]))
        return token

def logout(token):
    with db.begin() as c:
        result=c.execute(text("UPDATE users SET token=:replacement WHERE token=:token"),
            {"replacement":hashlib.sha256(secrets.token_bytes(32)).hexdigest(),"token":hashlib.sha256(token.encode()).hexdigest()})
        if not result.rowcount: raise Rejected("Invalid bearer token")
    return {"ok":True}

def access(token, action, args=None):
    with db.begin() as c:
        if URL.startswith("sqlite"):
            c.exec_driver_sql("BEGIN IMMEDIATE")
        suffix = "" if URL.startswith("sqlite") else " FOR UPDATE"
        row=c.execute(text("SELECT * FROM users WHERE token=:token"+suffix),dict(token=hashlib.sha256(token.encode()).hexdigest())).mappings().first()
        if not row: raise Rejected("Invalid bearer token")
        p,s=json.loads(row["profile"]),json.loads(row["state"])
        original_profile,original_state=json.dumps(p),json.dumps(s)
        result=action(p,s,**(args or {}))
        if json.dumps(p)==original_profile and json.dumps(s)==original_state: return result
        c.execute(text("UPDATE users SET profile=:p,state=:s WHERE id=:id"),dict(p=json.dumps(p),s=json.dumps(s),id=row["id"]))
        return result

def eta(d,p):
    r=restaurants[d["restaurant_id"]]
    a,b=map(math.radians,[p["lat"],r["lat"]])
    x=math.sin((b-a)/2)**2+math.cos(a)*math.cos(b)*math.sin(math.radians(r["lng"]-p["lng"])/2)**2
    return d["prep_minutes"]+math.ceil(6371*2*math.asin(min(1,math.sqrt(x)))*3)

def safe(d,p,allergens=(),diet=None):
    def permitted(kind):
        return kind=="nonveg" or (kind=="eggetarian" and d["veg_type"] in ("veg","egg")) or (kind=="veg" and d["veg_type"]=="veg") or (kind=="jain" and d["veg_type"]=="veg" and d["jain_friendly"])
    return permitted(p["diet"]) and permitted(diet or p["diet"]) and not set(d["allergens"]).intersection(set(p["allergens"])|set(allergens))

def dish_view(d,p):
    return {**d,"eta_minutes":eta(d,p),"restaurant_name":restaurants[d["restaurant_id"]]["name"]}

def matches_query(query,d,r):
    q=query.lower().strip()
    title=(d["name"]+" "+r["name"]).lower()
    if q=="dessert":
        return any(word in title for word in ("gulab jamun","rasmalai","custard","halwa","kheer","ice cream","sweet","cake","dessert"))
    return q in title

def search_restaurants(p,s,cuisine=None,query=None,city=None,diet=None,allergens=None,max_price=None,min_rating=None,max_eta=None,min_spice=None,max_spice=None,limit=20):
    constraints=s.get("constraints",{})
    allergens=list(set(allergens or [])|set(constraints.get("allergens",[])))
    if constraints.get("max_total") is not None: max_price=min(max_price if max_price is not None else math.inf,constraints["max_total"])
    if constraints.get("max_eta") is not None: max_eta=min(max_eta if max_eta is not None else math.inf,constraints["max_eta"])
    if constraints.get("min_spice") is not None: min_spice=max(min_spice if min_spice is not None else 0,constraints["min_spice"])
    if constraints.get("max_spice") is not None: max_spice=min(max_spice if max_spice is not None else 5,constraints["max_spice"])
    found=[]
    for d in dishes.values():
        r=restaurants[d["restaurant_id"]]
        if (r["city"]!=(city or p["city"]) or not r["is_open"] or not safe(d,p,allergens or [],diet) or not safe(d,p,allergens,constraints.get("diet")) or (cuisine and cuisine.lower() not in str(r["cuisine"]).lower()) or (query and not matches_query(query,d,r)) or (max_price is not None and d["price"]>max_price) or (min_rating is not None and r["rating"]<min_rating) or (max_eta is not None and eta(d,p)>max_eta) or (min_spice is not None and d["spice_level"]<min_spice) or (max_spice is not None and d["spice_level"]>max_spice)): continue
        found.append(dish_view(d,p))
    found.sort(key=lambda d:(-d["rating"],d["eta_minutes"],d["price"]))
    selected=found[:max(1,min(limit,100))]
    return {"restaurants":[{k:v for k,v in restaurants[rid].items() if k!="description"} for rid in dict.fromkeys(d["restaurant_id"] for d in selected)],"dishes":selected,"count":len(found)}

def get_menu(p,s,restaurant_id):
    r=restaurants.get(restaurant_id)
    if not r: raise Rejected("Unknown restaurant")
    return {"restaurant":{k:v for k,v in r.items() if k!="description"},"dishes":[dish_view(d,p) for d in dishes.values() if d["restaurant_id"]==restaurant_id and safe(d,p,s.get("constraints",{}).get("allergens",[]),s.get("constraints",{}).get("diet"))]}

def view_cart(p,s):
    items=[{**dish_view(dishes[id],p),"quantity":q,"line_total":dishes[id]["price"]*q} for id,q in s["cart"].items()]
    return {"items":items,"total":sum(i["line_total"] for i in items),"eta_minutes":max([i["eta_minutes"] for i in items],default=0),"budget":p["budget"],"version":s["version"]}

def invalidate(s):
    s["version"]+=1
    s["preview"]=None

def validate_cart(p,s):
    for id,q in s["cart"].items():
        d=dishes[id]
        r=restaurants[d["restaurant_id"]]
        if not safe(d,p,s.get("constraints",{}).get("allergens",[]),s.get("constraints",{}).get("diet")) or not r["is_open"] or r["city"]!=p["city"]: raise Rejected("Dish violates profile, location or availability")
        c=s.get("constraints",{})
        if d["spice_level"]<c.get("min_spice",0) or d["spice_level"]>c.get("max_spice",5): raise Rejected("Dish violates requested spice preference")
    cart=view_cart(p,s)
    max_eta=s.get("constraints",{}).get("max_eta")
    if max_eta is not None and cart["eta_minutes"]>max_eta: raise Rejected("Explicit delivery time exceeded")
    ceiling=s.get("constraints",{}).get("max_total")
    if ceiling is not None and cart["total"]>ceiling: raise Rejected("Explicit request budget exceeded")
    return cart

def update_cart_item(p,s,dish_id,quantity):
    if not isinstance(dish_id,str) or dish_id not in dishes or type(quantity)!=int or not 0<=quantity<=100: raise Rejected("Invalid dish or quantity")
    previous=s["cart"].copy()
    if quantity: s["cart"][dish_id]=quantity
    else: s["cart"].pop(dish_id,None)
    try: validate_cart(p,s)
    except Rejected:
        s["cart"]=previous
        raise
    invalidate(s)
    return view_cart(p,s)

def add_to_cart(p,s,dish_id,quantity=1):
    if not isinstance(dish_id,str) or type(quantity)!=int or quantity<1: raise Rejected("Quantity must be positive")
    return update_cart_item(p,s,dish_id,s["cart"].get(dish_id,0)+quantity)

def replace_cart(p,s,items:dict[str,int]):
    """Atomically replace the cart, validating every item and aggregate constraint."""
    if not isinstance(items,dict) or any(id not in dishes or type(q)!=int or not 1<=q<=100 for id,q in items.items()):
        raise Rejected("Invalid cart items")
    previous=s["cart"]
    s["cart"]=items.copy()
    try: validate_cart(p,s)
    except Rejected:
        s["cart"]=previous
        raise
    invalidate(s)
    return view_cart(p,s)

def clear_cart(p,s):
    s["cart"]={}
    invalidate(s)
    return view_cart(p,s)

def preview_order(p,s):
    cart=validate_cart(p,s)
    if not cart["items"]: raise Rejected("Cart is empty")
    s["preview"]={"confirmation_id":secrets.token_urlsafe(24),"version":s["version"],"expires_at":time.time()+300,"total":cart["total"]}
    return {**cart,**s["preview"],"requires_budget_override":cart["total"]>p["budget"],"requires_extra_confirmation":cart["total"]>2000}

def place_order(p,s,confirmation_id,budget_override=False,high_value_confirmed=False):
    preview=s["preview"]
    if not preview or preview["confirmation_id"]!=confirmation_id or preview["expires_at"]<time.time() or preview["version"]!=s["version"]: raise Rejected("Valid unexpired confirmation required")
    cart=validate_cart(p,s)
    if cart["total"]!=preview["total"]: raise Rejected("Cart changed")
    if cart["total"]>p["budget"] and not budget_override: raise Rejected("Budget override required")
    if cart["total"]>2000 and not high_value_confirmed: raise Rejected("Additional high value confirmation required")
    oid=secrets.token_hex(12)
    order={"order_id":oid,"status":"PLACED","created_at":time.time(),**cart}
    s["orders"][oid]=order
    clear_cart(p,s)
    s.pop("constraints",None)
    return order

def track_order(p,s,order_id):
    if not isinstance(order_id,str) or order_id not in s["orders"]: raise Rejected("Unknown order")
    o=s["orders"][order_id]
    if o["status"]!="CANCELLED": o["status"]=["PLACED","ACCEPTED","PREPARING","OUT_FOR_DELIVERY","DELIVERED"][min(4,int((time.time()-o["created_at"])/25))]
    return o

def cancel_order(p,s,order_id):
    o=track_order(p,s,order_id)
    if o["status"] not in ("PLACED","ACCEPTED"): raise Rejected("Order can no longer be cancelled")
    o["status"]="CANCELLED"
    return o

TOOLS={f.__name__:f for f in (search_restaurants,get_menu,add_to_cart,view_cart,preview_order,place_order,track_order,cancel_order,update_cart_item,clear_cart,replace_cart)}

