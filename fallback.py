"""Deterministic ordering when an intent is clear or the model is unavailable."""
import re
from datetime import datetime
from zoneinfo import ZoneInfo
from constraints import normalize, extract
from commerce import dishes

QUANTITIES={"one":1,"two":2,"three":3,"four":4,"five":5,"six":6,"seven":7,"eight":8,"nine":9,"ten":10,"ek":1,"do":2,"teen":3,"char":4}
def quantity_of(value):
    return int(value) if value.isdigit() else QUANTITIES[value]

async def fallback(message,p,cart,invoke,constraints=None):
    t=normalize(message)
    c={**(constraints or {}),**extract(message)}
    allergens=set(p["allergens"])|set(c.get("allergens",[]))
    diet=c.get("diet",p["diet"])
    budget=c.get("max_total",p["budget"])
    max_eta=c.get("max_eta")
    items=cart["items"]
    if re.match(r"^(how (do|can) i|what can you|help me understand)\b",t):
        return "Tell me your food preferences and budget. I can search dishes, prepare a cart and wait for your confirmation before ordering."
    if re.fullmatch(r"\s*(yes|confirm|haan|han|ha|yes please)[.!\s]*",t):
        return "There is no pending order preview. What would you like to order?"
    if re.search(r"\b(review|preview|checkout)\b",t):
        return describe(await invoke("preview_order",{})) if items else "Your cart is empty. What would you like to order?"
    if re.search(r"\b(make it|quantity|make that)\b",t):
        m=re.search(r"\b(\d+|"+"|".join(QUANTITIES)+r")\b",t)
        if not m or len(items)!=1: return "Which dish would you like to change?"
        q=quantity_of(m[1])
        item=items[0]
        result=await invoke("update_cart_item",{"dish_id":item["id"],"quantity":q})
        if result.get("error"): return result["error"]+". Would you like a different quantity?"
        return describe(await invoke("preview_order",{}))
    if re.search(r"\b(clear|empty)\b.*\bcart\b",t):
        await invoke("clear_cart",{})
        return "Your cart is empty."
    if re.search(r"\b(remove|delete)\b",t) and items:
        matches=[i for i in items if i["name"].lower().split(" (")[0] in t]
        if len(items)==1: matches=items
        if len(matches)!=1:return "Which item should I remove?"
        result=await invoke("update_cart_item",{"dish_id":matches[0]["id"],"quantity":0})
        if result.get("error"):return result["error"]
        return describe(await invoke("preview_order",{})) if result["items"] else "Your cart is empty."
    swapping=bool(re.search(r"\b(swap|replace|less spicy)\b",t))
    if not swapping and re.fullmatch(r"(?:something|anything)(?: nice| good| tasty)?[.!]?",t.strip()):
        return "What type of food are you craving, such as a snack, meal or dessert?"
    if ("prawn" in t or "shrimp" in t) and "shellfish" in allergens:
        return "Prawns contain shellfish, which conflicts with your allergy. Would you like a safe alternative?"
    if re.search(r"\begg\b",t) and (p["diet"] in ("veg","jain") or "egg" in allergens):
        return "Egg is incompatible with your profile. Would you like a safe vegetarian alternative?"
    qmatch=re.search(r"\b(?:order|get|want)\s+(\d+|"+"|".join(QUANTITIES)+r")\b",t)
    if qmatch and re.match(r"\s*(?:ke andar|se kam|tak|rupees?|rs\.?|rupaye)",t[qmatch.end():]): qmatch=None
    q=quantity_of(qmatch[1]) if qmatch else 2 if "for two" in t else 1
    original=None
    if swapping:
        if not items:return "Which dish would you like to replace?"
        matches=[i for i in items if i["name"].lower().split(" (")[0] in t or ("paneer" in t and "paneer" in i["name"].lower())]
        if len(items)==1:matches=items
        if len(matches)!=1:return "Which item should I replace?"
        original=matches[0]
        q=original["quantity"]
    query=None
    phrases=("paneer biryani","chicken biryani","egg fried rice","prawn curry","pizza","burger","biryani","dosa","dessert","paneer","rice","wrap","salad","soup")
    search_text=t.split(" for ",1)[-1] if swapping and " for " in t else t
    for phrase in phrases:
        if phrase in search_text: query=phrase;break
    if swapping and "less spicy" in t: query=None
    named=re.search(r"\bfrom\s+(.+?)(?:,|$)",t)
    if named:query=named[1]
    args={"diet":diet,"allergens":sorted(allergens),"limit":40}
    if "max_total" in c or q==1:args["max_price"]=budget/max(q,1)
    if max_eta is not None:args["max_eta"]=max_eta
    if "spicy" in t and "less spicy" not in t:args["min_spice"]=4
    if "less spicy" in t:args["max_spice"]=max(0,min(2,original["spice_level"]-1)) if original else 2
    if "chinese" in t:args["cuisine"]="Chinese"
    time_label=""
    if not query and re.search(r"\b(breakfast|recommend|suggest|lunch|dinner|snack)\b",t) and "light" not in t:
        hour=datetime.now(ZoneInfo("Asia/Kolkata")).hour
        time_label="breakfast" if hour<11 else "lunch" if hour<16 else "snack" if hour<19 else "dinner"
        if "breakfast" in t:time_label="breakfast"
        if "lunch" in t:time_label="lunch"
        if "dinner" in t:time_label="dinner"
        query={"breakfast":"dosa","lunch":"rice","snack":"wrap","dinner":"biryani"}[time_label]
    if not query:
        # Match catalogue dish names as complete phrases for unfamiliar dishes.
        names={d["name"].lower().split(" (")[0] for d in dishes.values()}
        query=next((name for name in sorted(names,key=lambda n:(-len(n),n)) if re.search(r"\b"+re.escape(name)+r"\b",search_text)),None)
    food_intent=bool(query or extract(message) or re.search(r"\b(food|meal|lunch|dinner|breakfast|snack|spicy|hungry|order|get me|want|recommend|suggest|jain|vegetarian|veg|chinese)\b",t))
    if not food_intent:
        return "I can search dishes, manage your cart and track orders. What would you like to eat?"
    if query:args["query"]=query
    matches=await invoke("search_restaurants",args)
    alternative=False
    if not matches.get("dishes") and query and not named and q>=2:
        args["query"]=query.split()[0]
        alternative=True
        matches=await invoke("search_restaurants",args)
    if not matches.get("dishes") and time_label:
        args.pop("query",None)
        matches=await invoke("search_restaurants",args)
    candidates=[d for d in matches.get("dishes",[]) if not original or d["id"]!=original["id"]]
    if not candidates:
        return "I couldn't find a dish meeting those restrictions. Would you like to try another cuisine or adjust the budget or delivery time?"
    if "light" in t:candidates.sort(key=lambda d:d["price"])
    selected=candidates[0]
    if re.match(r"^(show|list|search|find|browse)\b",t) and not re.search(r"\b(order|add)\b",t):
        choices="\n".join(f"- {d['name']} from {d['restaurant_name']}: Rs. {d['price']}, {d['eta_minutes']} min" for d in candidates[:3])
        return "Here are matching dishes:\n"+choices+"\nWhich one would you like to add?"
    replacement={i["id"]:i["quantity"] for i in items if (original and i["id"]!=original["id"]) or (not original and re.search(r"\b(add|also|another)\b",t))}
    replacement[selected["id"]]=replacement.get(selected["id"],0)+q
    added=await invoke("replace_cart",{"items":replacement})
    if added.get("error"):return added["error"]+". Your existing cart is unchanged. Would you like another option?"
    prefix="The exact dish was unavailable. Here is an alternative. " if alternative else ""
    if time_label: prefix+=f"Here is a {time_label} suggestion. "
    result=prefix+describe(await invoke("preview_order",{}))
    if re.search(r"\b(mangwa|mangao|chahiye|rupees? ke andar|rupaye|nahi|teekha|kuch)\b",message.lower()):
        result+="\nAgar order theek hai, 'haan' bolkar confirm karein."
    return result

def describe(preview):
    if preview.get("error"):return preview["error"]
    items=", ".join(f"{x['quantity']} x {x['name']}" for x in preview["items"])
    warning=" This exceeds your budget or the 2,000 rupee safety threshold and will need an additional confirmation." if preview["requires_extra_confirmation"] or preview["requires_budget_override"] else ""
    return f"Your preview: {items}. Total Rs. {preview['total']}, ETA {preview['eta_minutes']} min.{warning} Would you like to confirm? Say yes to approve."

