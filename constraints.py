"""Interpret explicit user constraints without granting the model ordering authority."""
import re

ALLERGY_TERMS = {
    "peanut": r"peanuts?|groundnuts?|moongphali|mungfali",
    "dairy": r"dairy|milk|lactose|doodh",
    "gluten": r"gluten|wheat|gehun",
    "soy": r"soy|soya",
    "shellfish": r"shellfish|prawns?|shrimp",
    "egg": r"eggs?|anda",
    "tree_nut": r"tree nuts?|cashews?|almonds?|badam|kaju",
}
BUDGET = re.compile(r"(?:under|below|within|budget(?: of)?|upto|up to|less than|\u20b9|rs\.?|inr)\s*(?:\u20b9|rs\.?\s*)?([0-9]+)|([0-9]+)\s*(?:rupees?|rs\.?|rupaye)?\s*(?:ke andar|se kam|tak)",re.I)
ETA = re.compile(r"(?:within|under|in|arrives? in|deliver(?:ed)? in)\s*(\d+)\s*(?:min(?:ute)?s?)|\b(\d+)\s*(?:min(?:ute)?s?)\s*(?:mein|me|ke andar)",re.I)
def normalize(message):
    t=message.lower().strip()
    substitutions={"mangwa do":"order","mangwa":"order","mangao":"order","chahiye":"want","kuch":"something","teekha":"spicy","tikha":"spicy","kam spicy":"less spicy","kam teekha":"less spicy","meetha":"dessert","bina":"without","do kar do":"make it two","do kar":"make it two","mera usual":"my usual"}
    for a,b in sorted(substitutions.items(),key=lambda pair:-len(pair[0])): t=re.sub(r"\b"+re.escape(a)+r"\b",b,t)
    return t

def extract(message):
    t=normalize(message)
    result={}
    allergens=[]
    if re.search(r"\b(no|without|allergic|allergy|free|avoid|nahi|nahin|mat)\b",t):
        allergens=[a for a,pat in ALLERGY_TERMS.items() if re.search(r"\b(?:"+pat+r")\b",t)]
    if allergens: result["allergens"]=allergens
    if re.search(r"\bjain\b",t): result["diet"]="jain"
    elif re.search(r"\b(?:veg|vegetarian|shakahari)\b",t) and not re.search(r"\bnon[- ]?veg\b",t): result["diet"]="veg"
    if re.search(r"\b(less spicy|mild|not spicy|no spice|low spice)\b",t):
        result["max_spice"]=2
    elif re.search(r"\b(spicy|hot food)\b",t):
        result["min_spice"]=4
    eta=ETA.search(t)
    if eta: result["max_eta"]=int(eta[1] or eta[2])
    # Remove delivery time spans before interpreting money amounts.
    budget=BUDGET.search(ETA.sub(" ",t))
    if budget: result["max_total"]=int(budget[1] or budget[2])
    return result

def apply_constraints(p,s,message):
    new=extract(message)
    c=s.setdefault("constraints",{})
    if "allergens" in new: new["allergens"]=sorted(set(c.get("allergens",[]))|set(new["allergens"]))
    if c.get("diet")=="jain" and new.get("diet")=="veg": new["diet"]="jain"
    # A new explicit spice preference supersedes the prior spice range.
    original=c.copy()
    if "min_spice" in new and "max_spice" in c:
        c.pop("max_spice")
    if "max_spice" in new and "min_spice" in c:
        c.pop("min_spice")
    c.update(new)
    if c!=original:
        s["version"]+=1
        s["preview"]=None

