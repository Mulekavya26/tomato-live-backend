from fastapi import FastAPI

app = FastAPI(title="Tomato Live")

@app.get("/")
def home():
    return {"message": "Tomato Live backend is running"}

@app.get("/health")
def health():
    return {"status": "ok"}