import pytest
from commerce import *

def user(**kw):
    return create_user({"city":"Bengaluru","diet":"veg","allergens":["peanut"],"budget":500,**kw})
def run(t,name,**kw): return access(t,TOOLS[name],kw)
def choose(t): return run(t,"search_restaurants")["dishes"][0]["id"]

def test_dataset():
    assert len(restaurants)==120 and len(dishes)==3000

def test_isolation_and_confirmation():
    a,b=user(),user()
    dish=choose(a)
    run(a,"add_to_cart",dish_id=dish)
    assert run(b,"view_cart")["total"]==0
    preview=run(a,"preview_order")
    with pytest.raises(Rejected): run(b,"place_order",confirmation_id=preview["confirmation_id"])
    with pytest.raises(Rejected): run(a,"place_order",confirmation_id="wrong")
    run(a,"update_cart_item",dish_id=dish,quantity=2)
    with pytest.raises(Rejected): run(a,"place_order",confirmation_id=preview["confirmation_id"])
    preview=run(a,"preview_order")
    order=run(a,"place_order",confirmation_id=preview["confirmation_id"],budget_override=True)
    with pytest.raises(Rejected): run(a,"place_order",confirmation_id=preview["confirmation_id"])
    with pytest.raises(Rejected): run(b,"track_order",order_id=order["order_id"])
    assert run(a,"cancel_order",order_id=order["order_id"])["status"]=="CANCELLED"

def test_safety():
    t=user()
    for d in dishes.values():
        r=restaurants[d["restaurant_id"]]
        if r["city"]=="Bengaluru" and (not r["is_open"] or d["veg_type"]!="veg" or "peanut" in d["allergens"]):
            with pytest.raises(Rejected): run(t,"add_to_cart",dish_id=d["id"])
    assert not run(t,"view_cart")["items"]

def test_budget():
    t=user(budget=100)
    run(t,"add_to_cart",dish_id=choose(t),quantity=30)
    p=run(t,"preview_order")
    assert p["requires_extra_confirmation"]
    with pytest.raises(Rejected): run(t,"place_order",confirmation_id=p["confirmation_id"])
    with pytest.raises(Rejected): run(t,"place_order",confirmation_id=p["confirmation_id"],budget_override=True)
    assert run(t,"place_order",confirmation_id=p["confirmation_id"],budget_override=True,high_value_confirmed=True)["status"]=="PLACED"

def test_filters():
    t=user(diet="jain")
    for d in run(t,"search_restaurants",max_price=300,max_eta=30,limit=100)["dishes"]:
        assert d["jain_friendly"] and d["veg_type"]=="veg" and d["price"]<=300 and d["eta_minutes"]<=30 and "peanut" not in d["allergens"]

def test_expiry():
    t=user()
    run(t,"add_to_cart",dish_id=choose(t))
    p=run(t,"preview_order")
    access(t,lambda p,s:s["preview"].update(expires_at=0))
    with pytest.raises(Rejected): run(t,"place_order",confirmation_id=p["confirmation_id"])

