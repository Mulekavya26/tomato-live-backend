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