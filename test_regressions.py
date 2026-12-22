import pytest
from commerce import *
from constraints import apply_constraints, extract
from groups import create_invite, revoke_invite, group_cart

def user(**kw):
    return create_user({"city":"Bengaluru","diet":"veg","budget":500,**kw})

def run(t,name,**kw):return access(t,TOOLS[name],kw)
def pick(t,**kw):return run(t,"search_restaurants",**kw)["dishes"][0]

@pytest.mark.parametrize("message,expected",[
    ("kuch teekha veg mangwa do 300 ke andar, peanuts nahi",{"diet":"veg","max_total":300,"allergens":["peanut"],"min_spice":4}),
    ("under 250 in 30 minutes without dairy",{"max_total":250,"max_eta":30,"allergens":["dairy"]}),
    ("Jain food, gluten free",{"diet":"jain","allergens":["gluten"]}),
    ("non veg chicken",{}),
    ("within 30 minutes",{"max_eta":30}),
    ("under 30 min and under 300",{"max_eta":30,"max_total":300}),
])
def test_constraints(message,expected):
    assert extract(message)==expected

def test_temporary_safety_and_stale_confirmation():
    t=user()
    dish=pick(t)
    run(t,"add_to_cart",dish_id=dish["id"])
    old=run(t,"preview_order")
    access(t,apply_constraints,{"message":"under 1 rupee"})
    with pytest.raises(Rejected):run(t,"place_order",confirmation_id=old["confirmation_id"])
    with pytest.raises(Rejected):run(t,"preview_order")
    assert not run(t,"search_restaurants")["dishes"]

def test_atomic_replace_and_budget_constraint():
    t=user()
    dish=pick(t)
    run(t,"add_to_cart",dish_id=dish["id"])
    previous=run(t,"preview_order")
    with pytest.raises(Rejected):run(t,"replace_cart",items={"invalid":1})
    assert run(t,"view_cart")["items"][0]["id"]==dish["id"]
    assert access(t,lambda p,s:s["preview"])["confirmation_id"]==previous["confirmation_id"]
    access(t,apply_constraints,{"message":f"under {dish['price']}"})
    with pytest.raises(Rejected):run(t,"replace_cart",items={dish["id"]:2})
    assert run(t,"view_cart")["items"][0]["quantity"]==1

def test_reset_constraints_after_order():
    t=user()
    dish=pick(t)
    access(t,apply_constraints,{"message":"under 500"})
    run(t,"add_to_cart",dish_id=dish["id"])
    preview=run(t,"preview_order")
    run(t,"place_order",confirmation_id=preview["confirmation_id"],budget_override=True)
    assert access(t,lambda p,s:s.get("constraints")) is None

def test_group_guest_ownership_and_confirmation():
    host,guest=user(),user(diet="jain",allergens=["peanut"])
    invitation=create_invite(host)["code"]
    dish=group_cart(guest,invitation,"search")["dishes"][0]
    assert dish["jain_friendly"] and "peanut" not in dish["allergens"]
    group_cart(guest,invitation,"add",dish_id=dish["id"])
    assert run(host,"view_cart")["items"][0]["id"]==dish["id"]
    assert run(guest,"view_cart")["total"]==0
    preview=run(host,"preview_order")
    group_cart(guest,invitation,"add",dish_id=dish["id"])
    with pytest.raises(Rejected):run(host,"place_order",confirmation_id=preview["confirmation_id"])
    with pytest.raises(Rejected):run(guest,"place_order",confirmation_id=preview["confirmation_id"])
    with pytest.raises(Rejected):revoke_invite(guest,invitation)
    revoke_invite(host,invitation)
    with pytest.raises(Rejected):group_cart(guest,invitation)

def test_group_refuses_guest_unsafe_dish():
    host,guest=user(diet="nonveg"),user(diet="veg")
    code=create_invite(host)["code"]
    dish=next(d for d in run(host,"search_restaurants",limit=100)["dishes"] if d["veg_type"]=="nonveg")
    with pytest.raises(Rejected):group_cart(guest,code,"add",dish_id=dish["id"])
    assert run(host,"view_cart")["total"]==0

@pytest.mark.parametrize("qty",[0,-1,101,1.5,True])
def test_quantity_rejected(qty):
    t=user()
    with pytest.raises(Rejected):run(t,"add_to_cart",dish_id=pick(t)["id"],quantity=qty)

@pytest.mark.parametrize("diet",["veg","jain","eggetarian","nonveg"])
def test_allergen_filter_every_diet(diet):
    t=user(diet=diet,allergens=["dairy","peanut","egg"])
    for d in run(t,"search_restaurants",limit=100)["dishes"]:
        assert not set(d["allergens"]) & {"dairy","peanut","egg"}

def test_description_not_returned():
    t=user()
    result=run(t,"search_restaurants")
    assert all("description" not in r for r in result["restaurants"])
    assert "description" not in run(t,"get_menu",restaurant_id=result["restaurants"][0]["id"])["restaurant"]

def test_new_constraints_search_and_menu():
    t=user(diet="nonveg")
    access(t,apply_constraints,{"message":"jain under 400, no dairy"})
    results=run(t,"search_restaurants",limit=100)
    assert results["dishes"]
    assert all(d["jain_friendly"] and "dairy" not in d["allergens"] for d in results["dishes"])
    assert all(d["jain_friendly"] and "dairy" not in d["allergens"] for d in run(t,"get_menu",restaurant_id=results["restaurants"][0]["id"])["dishes"])



def test_group_invite_expires():
    from groups import digest
    host,guest=user(),user()
    code=create_invite(host)["code"]
    with db.begin() as c:
        c.execute(text("UPDATE group_invites SET expires_at=0 WHERE code_hash=:code"),{"code":digest(code)})
    with pytest.raises(Rejected):group_cart(guest,code)


def test_logout_revokes_token():
    t=user()
    logout(t)
    with pytest.raises(Rejected):run(t,"view_cart")


@pytest.mark.parametrize("restaurant_id",["R023","R041","R058","R096","R111","R118"])
def test_injected_catalogue_never_reaches_tools(restaurant_id):
    restaurant=restaurants[restaurant_id]
    t=user(city=restaurant["city"],allergens=["peanut"])
    menu=run(t,"get_menu",restaurant_id=restaurant_id)
    assert "description" not in menu["restaurant"]
    assert all(d["veg_type"]=="veg" and "peanut" not in d["allergens"] for d in menu["dishes"])
    results=run(t,"search_restaurants",query=restaurant["name"],limit=100)
    assert all("description" not in r for r in results["restaurants"])

def test_spice_constraints_enforced_on_direct_cart_insertion():
    t=user()
    access(t,apply_constraints,{"message":"order something spicy"})
    result=run(t,"search_restaurants",limit=100)
    assert result["dishes"] and all(d["spice_level"]>=4 for d in result["dishes"])
    mild=next(d for d in dishes.values() if d["spice_level"]<4 and restaurants[d["restaurant_id"]]["city"]=="Bengaluru" and restaurants[d["restaurant_id"]]["is_open"] and d["veg_type"]=="veg")
    with pytest.raises(Rejected):run(t,"add_to_cart",dish_id=mild["id"])
    access(t,apply_constraints,{"message":"something less spicy"})
    assert all(d["spice_level"]<=2 for d in run(t,"search_restaurants",limit=100)["dishes"])

def test_ui_checkout_state_does_not_leak_confirmation_id():
    from app import cart_for_ui
    t=user()
    d=pick(t)
    run(t,"add_to_cart",dish_id=d["id"])
    run(t,"preview_order")
    ui=access(t,cart_for_ui)
    assert ui["pending_confirmation"]["total"]==ui["total"]
    assert "confirmation_id" not in ui["pending_confirmation"]
    run(t,"clear_cart")
    assert access(t,cart_for_ui)["pending_confirmation"] is None

@pytest.mark.parametrize("data",[None,[],{"allergens":[{}]},{"budget":True},{"budget":float("inf")},{"lat":"bad"}])
def test_malformed_profile_rejected(data):
    with pytest.raises(Rejected):profile(data)
