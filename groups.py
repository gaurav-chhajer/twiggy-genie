"""Invite-scoped group carts. Guests can browse and contribute, while only owners can check out."""
import hashlib
import json
import secrets
import time
from sqlalchemy import text
from commerce import db, URL, Rejected, search_restaurants, add_to_cart, view_cart, safe, dishes, validate_cart

def digest(value):return hashlib.sha256(value.encode()).hexdigest()

def begin(c):
    if URL.startswith("sqlite"):c.exec_driver_sql("BEGIN IMMEDIATE")

def user_row(c,token):
    row=c.execute(text("SELECT id,profile,state FROM users WHERE token=:token"),{"token":digest(token)}).mappings().first()
    if not row:raise Rejected("Invalid bearer token")
    return row

def create_invite(token):
    with db.begin() as c:
        begin(c)
        owner=user_row(c,token)
        code=secrets.token_urlsafe(24)
        expires=time.time()+7200
        c.execute(text("INSERT INTO group_invites (code_hash, owner_id, expires_at) VALUES (:code,:owner,:expires)"),{"code":digest(code),"owner":owner["id"],"expires":expires})
        return {"code":code,"expires_at":expires}

def revoke_invite(token,code):
    with db.begin() as c:
        begin(c)
        owner=user_row(c,token)
        result=c.execute(text("UPDATE group_invites SET expires_at=0 WHERE code_hash=:code AND owner_id=:owner"),{"code":digest(code),"owner":owner["id"]})
        if not result.rowcount:raise Rejected("Unknown group invitation")
        return {"ok":True}

def group_cart(token,code,action="view",dish_id=None,quantity=1,query=None):
    with db.begin() as c:
        begin(c)
        guest=user_row(c,token)
        lock="" if URL.startswith("sqlite") else " FOR UPDATE"
        invite=c.execute(text("SELECT owner_id,expires_at FROM group_invites WHERE code_hash=:code"+lock),{"code":digest(code)}).mappings().first()
        if not invite or invite["expires_at"]<time.time():raise Rejected("Group invitation has expired or is invalid")
        owner=c.execute(text("SELECT id,profile,state FROM users WHERE id=:id"+lock),{"id":invite["owner_id"]}).mappings().first()
        if not owner:raise Rejected("Unknown group cart")
        p,s=json.loads(owner["profile"]),json.loads(owner["state"])
        gp,gs=json.loads(guest["profile"]),json.loads(guest["state"])
        if action=="search":
            # Delivery is to the owner's address, while both profiles govern safety.
            candidates=search_restaurants(p,s,query=query,limit=100)
            allowed=[d for d in candidates["dishes"] if safe(d,gp,gs.get("constraints",{}).get("allergens",[]),gs.get("constraints",{}).get("diet"))]
            return {"dishes":allowed[:30],"city":p["city"]}
        if action=="add":
            d=dishes.get(dish_id)
            if not d or not safe(d,gp,gs.get("constraints",{}).get("allergens",[]),gs.get("constraints",{}).get("diet")):raise Rejected("Dish violates guest dietary restrictions")
            result=add_to_cart(p,s,dish_id,quantity)
            c.execute(text("UPDATE users SET state=:state WHERE id=:id"),{"state":json.dumps(s),"id":owner["id"]})
            return result
        if action!="view":raise Rejected("Unknown group operation")
        return {"cart":view_cart(p,s),"city":p["city"],"expires_at":invite["expires_at"],"is_owner":guest["id"]==owner["id"]}

