from fastapi import FastAPI, HTTPException, Depends, Header
from pydantic import BaseModel
import jwt, hashlib, time

app = FastAPI(title="Tomato Live")
SECRET = "tomato-live-secret"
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