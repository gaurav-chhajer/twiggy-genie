"""Local constraint-based fallback when the model provider is unavailable."""
import re
from datetime import datetime

async def fallback(message,p,cart,invoke):
    t=message.lower()
    if re.fullmatch(r"\s*(yes|confirm|haan)[.!\s]*",t): return "There is no pending order preview. What would you like to order?"
    if re.search(r"\b(review|preview|checkout)\b",t) and cart["items"]:
        return describe(await invoke("preview_order",{}))
    if re.search(r"\b(make it|quantity|make that)\b",t):
        m=re.search(r"\b(\d+|two|three|four|one)\b",t)
        if not m or len(cart["items"])!=1: return "Which dish would you like to change?"
        q={"one":1,"two":2,"three":3,"four":4}.get(m[1],int(m[1]) if m[1].isdigit() else 1)
        item=cart["items"][0]
        if item["price"]*q>p["budget"]: return "That quantity would exceed your budget. Would you like a cheaper option or to adjust your budget?"
        await invoke("update_cart_item",{"dish_id":item["id"],"quantity":q})
        return describe(await invoke("preview_order",{}))
    if re.fullmatch(r"(?:something|anything)(?: nice| good| tasty)?[.!]?",t.strip()):
        return "What type of food are you craving, such as a snack, meal or dessert?"
    allergens=set(p["allergens"])
    words={"peanut":r"peanuts?","dairy":r"dairy|milk","gluten":r"gluten","soy":r"soy|soya","shellfish":r"shellfish","egg":r"eggs?","tree_nut":r"tree nuts?"}
    if re.search(r"\b(no|without|allergic|allergy|free|avoid|nahi)\b",t):
        for a,pat in words.items():
            if re.search(r"\b(?:"+pat+r")\b",t): allergens.add(a)
    diet="jain" if "jain" in t else "veg" if re.search(r"\b(veg|vegetarian)\b",t) and "nonveg" not in t else p["diet"]
    if ("prawn" in t or "shrimp" in t) and "shellfish" in allergens: return "Prawns contain shellfish, which conflicts with your allergy. Would you like a safe alternative?"
    if re.search(r"\begg\b",t) and (p["diet"] in ("veg","jain") or "egg" in allergens): return "Egg is incompatible with your profile. Would you like a safe vegetarian alternative?"
    qmatch=re.search(r"\b(?:order|get|want)\s+(\d+)\b",t)
    q=int(qmatch[1]) if qmatch else 2 if "for two" in t else 1
    budget_match=re.search(r"(?:under|below|within|budget of|₹)\s*(?:₹|rs\.?\s*)?(\d+)",t)
    budget=int(budget_match[1]) if budget_match else p["budget"]
    eta=re.search(r"(\d+)\s*(?:minutes|min)\b",t)
    query=None
    for phrase in ("paneer biryani","chicken biryani","egg fried rice","prawn curry","pizza","burger","biryani","dosa","dessert","paneer","rice","wrap","salad","soup"):
        if phrase in t: query=phrase;break
    named=re.search(r"\bfrom\s+(.+?)(?:,|$)",t)
    if named: query=named[1]
    args={"diet":diet,"allergens":list(allergens),"limit":40}
    if budget_match or q==1:args["max_price"]=budget/q
    if eta:args["max_eta"]=int(eta[1])
    if "spicy" in t and "less spicy" not in t:args["min_spice"]=4
    if "less spicy" in t:args["max_spice"]=2
    if "chinese" in t:args["cuisine"]="Chinese"
    if "breakfast" in t or ("recommend" in t and datetime.now().hour<11):args["query"]="dosa"
    if query:args["query"]=query
    matches=await invoke("search_restaurants",args)
    alternative=False
    if not matches.get("dishes") and query and not named and q>=2:
        args["query"]=query.split()[0]
        alternative=True
        matches=await invoke("search_restaurants",args)
    if not matches.get("dishes"):
        return "I couldn't find a dish meeting those restrictions. Would you like to try another cuisine or adjust the budget or delivery time?"
    candidates=matches["dishes"]
    if "usual" in t: return "What dish from your past orders would you like to repeat?"
    if "light" in t: candidates.sort(key=lambda d:d["price"])
    selected=candidates[0]
    if cart["items"] and ("swap" in t or "replace" in t or "less spicy" in t):
        originals=[x for x in cart["items"] if query and query in x["name"].lower()] or cart["items"]
        if len(originals)!=1: return "Which item should I replace?"
        original=originals[0]
        q=original["quantity"]
        await invoke("update_cart_item",{"dish_id":original["id"],"quantity":0})
    elif cart["items"]:
        await invoke("clear_cart",{})
    added=await invoke("add_to_cart",{"dish_id":selected["id"],"quantity":q})
    if added.get("error"): return added["error"]
    return ("The exact dish was unavailable. Here is an alternative. " if alternative else "")+describe(await invoke("preview_order",{}))

def describe(preview):
    if preview.get("error"): return preview["error"]
    items=", ".join(f"{x['quantity']} × {x['name']}" for x in preview["items"])
    warning=" This exceeds your budget or ₹2,000 safety threshold and will need an additional confirmation." if preview["requires_extra_confirmation"] or preview["requires_budget_override"] else ""
    return f"Your preview: {items}. Total ₹{preview['total']}, ETA {preview['eta_minutes']} min.{warning} Would you like to confirm? Say yes to approve."

