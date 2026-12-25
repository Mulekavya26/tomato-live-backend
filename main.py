from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel
import jwt, hashlib, time, math, threading, os

app = FastAPI(title="Tomato Live")
SECRET = os.getenv("JWT_SECRET", "dev-only-change-me")
EVAL_ENABLED = os.getenv("EVAL_ENABLED", "true").lower() == "true"
users = {}  # email -> {name, password_hash, role}

class RegisterBody(BaseModel):
    name: str
    email: str
    password: str
    role: str  # customer, restaurant, rider, admin

class LoginBody(BaseModel):
    email: str
    password: str

def hash_password(p):
    return hashlib.sha256(p.encode()).hexdigest()

@app.get("/")
def home():
    return {"message": "Tomato Live backend is running"}

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/api/auth/register")
def register(body: RegisterBody):
    if body.role not in ["customer", "restaurant", "rider", "admin"]:
        raise HTTPException(400, "Invalid role")
    if body.email in users:
        raise HTTPException(400, "Email already registered")
    users[body.email] = {"name": body.name, "password": hash_password(body.password), "role": body.role}
    return {"message": "Registered", "email": body.email, "role": body.role}

@app.post("/api/auth/login")
def login(body: LoginBody):
    user = users.get(body.email)
    if not user or user["password"] != hash_password(body.password):
        raise HTTPException(401, "Wrong email or password")
    token = jwt.encode({"email": body.email, "role": user["role"], "exp": int(time.time()) + 86400}, SECRET, algorithm="HS256")
    return {"token": token, "role": user["role"]}

def current_user(authorization: str = Header(default="")):
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Token missing")
    try:
        return jwt.decode(authorization[7:], SECRET, algorithms=["HS256"])
    except Exception:
        raise HTTPException(401, "Invalid token")

@app.get("/api/me")
def me(user=Depends(current_user)):
    return user

    import uuid
orders = {}       # order_id -> order
idempotency = {}  # key -> order_id
TRANSITIONS = {
    "PLACED": ["ACCEPTED", "CANCELLED"],
    "ACCEPTED": ["READY", "CANCELLED"],
    "READY": ["PICKED_UP"],
    "PICKED_UP": ["DELIVERED"],
    "DELIVERED": [],
    "CANCELLED": [],
}

class OrderBody(BaseModel):
    restaurant_id: str
    items: list
    total: float
    customer_lat: float = 12.97
    customer_lng: float = 77.59
    restaurant_lat: float = 12.96
    restaurant_lng: float = 77.58

class StatusBody(BaseModel):
    status: str

@app.post("/api/orders")
def create_order(body: OrderBody, idempotency_key: str = Header(default="", alias="Idempotency-Key"), user=Depends(current_user)):
    if idempotency_key and idempotency_key in idempotency:
        return orders[idempotency[idempotency_key]]
    order_id = str(uuid.uuid4())[:8]
    order = {"id": order_id, "status": "PLACED", "total": body.total,
             "restaurant_id": body.restaurant_id, "items": body.items,
             "customer": user["email"], "rider_id": None,
             "customer_lat": body.customer_lat, "customer_lng": body.customer_lng,
             "restaurant_lat": body.restaurant_lat, "restaurant_lng": body.restaurant_lng,
             "payment_status": "PENDING", "created_at": int(time.time())}
    orders[order_id] = order
    if idempotency_key:
        idempotency[idempotency_key] = order_id
    return order

@app.get("/api/orders/{order_id}")
def get_order(order_id: str):
    if order_id not in orders:
        raise HTTPException(404, "Order not found")
    return orders[order_id]

@app.post("/api/orders/{order_id}/status")
def change_status(order_id: str, body: StatusBody, user=Depends(current_user)):
    if order_id not in orders:
        raise HTTPException(404, "Order not found")
    order = orders[order_id]
    if body.status not in TRANSITIONS[order["status"]]:
        raise HTTPException(400, f"Cannot go from {order['status']} to {body.status}")
    order["status"] = body.status
    return order


    import math, threading
riders = {}  # rider_id -> {lat, lng, last_ping, capacity, active_orders}
offers = {}  # offer_id -> {order_id, rider_id, expires_at, status}
lock = threading.Lock()

class LocationBody(BaseModel):
    lat: float
    lng: float

def distance_km(lat1, lng1, lat2, lng2):
    R = 6371
    dlat = math.radians(lat2 - lat1)
    dlng = math.radians(lng2 - lng1)
    a = math.sin(dlat/2)*2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlng/2)*2
    return R * 2 * math.asin(math.sqrt(a))

@app.post("/api/riders/{rider_id}/location")
def rider_location(rider_id: str, body: LocationBody):
    r = riders.get(rider_id, {"capacity": 2, "active_orders": 0})
    r.update({"lat": body.lat, "lng": body.lng, "last_ping": int(time.time())})
    riders[rider_id] = r
    return {"rider_id": rider_id, "online": True}

def nearest_riders(lat, lng, radius_km=5):
    now = int(time.time())
    result = []
    for rid, r in riders.items():
        if now - r["last_ping"] > 60:  # silent 60s = offline
            continue
        if r["active_orders"] >= r["capacity"]:
            continue
        d = distance_km(lat, lng, r["lat"], r["lng"])
        if d <= radius_km:
            result.append((d, rid))
    return [rid for d, rid in sorted(result)]

def dispatch(order_id):
    order = orders[order_id]
    for rider_id in nearest_riders(order["restaurant_lat"], order["restaurant_lng"]):
        with lock:
            if order.get("rider_id"):
                return
            offer_id = str(uuid.uuid4())[:8]
            offers[offer_id] = {"id": offer_id, "order_id": order_id, "rider_id": rider_id,
                                "expires_at": int(time.time()) + 30, "status": "PENDING"}
        return offer_id
    return None

@app.post("/api/orders/{order_id}/dispatch")
def start_dispatch(order_id: str, user=Depends(current_user)):
    if order_id not in orders:
        raise HTTPException(404, "Order not found")
    offer_id = dispatch(order_id)
    if not offer_id:
        raise HTTPException(404, "No rider available nearby")
    return offers[offer_id]

@app.get("/api/riders/{rider_id}/offers")
def rider_offers(rider_id: str):
    now = int(time.time())
    return [o for o in offers.values() if o["rider_id"] == rider_id and o["status"] == "PENDING" and o["expires_at"] > now]

@app.post("/api/riders/{rider_id}/offers/{offer_id}/accept")
def accept_offer(rider_id: str, offer_id: str):
    with lock:  # lock stops two riders taking same order
        offer = offers.get(offer_id)
        if not offer or offer["rider_id"] != rider_id:
            raise HTTPException(404, "Offer not found")
        if int(time.time()) > offer["expires_at"]:
            offer["status"] = "EXPIRED"
            raise HTTPException(400, "Offer expired")
        order = orders[offer["order_id"]]
        if order.get("rider_id"):
            raise HTTPException(400, "Order already taken")
        if riders[rider_id]["active_orders"] >= riders[rider_id]["capacity"]:
            raise HTTPException(400, "Rider at full capacity")
        offer["status"] = "ACCEPTED"
        order["rider_id"] = rider_id
        riders[rider_id]["active_orders"] += 1
        return {"message": "Offer accepted", "order_id": order["id"], "rider_id": rider_id}


        import hmac
from fastapi import Request
from fastapi.responses import StreamingResponse
import asyncio, json

@app.get("/api/orders/{order_id}/track")
async def track_order(order_id: str):
    if order_id not in orders:
        raise HTTPException(404, "Order not found")
    async def stream():
        for _ in range(30):
            order = orders[order_id]
            rider = riders.get(order.get("rider_id") or "", {})
            eta = None
            if rider.get("lat"):
                dist = distance_km(rider["lat"], rider["lng"], order["customer_lat"], order["customer_lng"])
                eta = round(dist / 25 * 60)  # 25 kmph average
            data = {"order_id": order_id, "status": order["status"],
                    "rider_lat": rider.get("lat"), "rider_lng": rider.get("lng"),
                    "eta_minutes": eta}
            yield f"data: {json.dumps(data)}\n\n"
            await asyncio.sleep(2)
    return StreamingResponse(stream(), media_type="text/event-stream")

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "whsec_aiopen_r2_test")
processed_payments = set()

@app.post("/api/payments/webhook")
async def payment_webhook(request: Request):
    body = await request.body()
    signature = request.headers.get("x-signature", "")
    expected = hmac.new(WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(401, "Invalid signature")
    data = json.loads(body)
    event_id = data.get("event_id")
    if event_id in processed_payments:
        return {"message": "Already processed"}
    processed_payments.add(event_id)
    order = orders.get(data.get("order_id"))
    if order and data.get("status") == "SUCCESS":
        order["payment_status"] = "PAID"
    return {"message": "Webhook received"}


class SupportBody(BaseModel):
    order_id: str
    question: str = ""

@app.post("/api/support/ask")
def support_ask(body: SupportBody):
    order = orders.get(body.order_id)
    if not order:
        return {"answer": "Sorry, I cannot find this order. Please check order id.", "order_id": body.order_id}
    rider = riders.get(order.get("rider_id") or "", {})
    eta = None
    if rider.get("lat"):
        dist = distance_km(rider["lat"], rider["lng"], order["customer_lat"], order["customer_lng"])
        eta = round(dist / 25 * 60)
    age_minutes = (int(time.time()) - order["created_at"]) // 60
    delay = "on time"
    if order["status"] in ["PLACED", "ACCEPTED"] and age_minutes > 30:
        delay = "delayed at restaurant"
    elif order["status"] == "READY" and not order.get("rider_id"):
        delay = "waiting for rider"
    answer = f"Your order is {order['status']}. Payment: {order['payment_status']}."
    if eta is not None:
        answer += f" Rider is coming, ETA {eta} minutes."
    answer += f" Status: {delay}."
    return {"answer": answer, "order_id": body.order_id, "status": order["status"], "eta_minutes": eta, "delay": delay}

class EvalBody(BaseModel):
    riders_count: int = 10
    orders_count: int = 20

@app.post("/api/eval/actors")
def eval_actors(body: EvalBody):
    if not EVAL_ENABLED:
        raise HTTPException(404, "Eval actors disabled")
    created_riders = []
    for i in range(body.riders_count):
        rid = f"rider-{i+1}"
        riders[rid] = {"lat": 12.96 + i * 0.001, "lng": 77.58 + i * 0.001,
                       "last_ping": int(time.time()), "capacity": 2, "active_orders": 0}
        created_riders.append(rid)
    created_orders = []
    for i in range(body.orders_count):
        oid = str(uuid.uuid4())[:8]
        orders[oid] = {"id": oid, "status": "READY", "total": 250, "restaurant_id": "rest-1",
                       "items": [], "customer": "eval@test.com", "rider_id": None,
                       "customer_lat": 12.97, "customer_lng": 77.59,
                       "restaurant_lat": 12.96, "restaurant_lng": 77.58,
                       "payment_status": "PAID", "created_at": int(time.time())}
        created_orders.append(oid)
    return {"riders": created_riders, "orders": created_orders}