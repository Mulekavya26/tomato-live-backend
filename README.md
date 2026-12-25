# Tomato Live Backend

Food delivery backend like Zomato — order dispatch and live tracking.
AccioJob India AI Open Round 2 project by Kavya Mule.

Live link: https://tomato-live-backend-no44.onrender.com/docs

## Features
- M1 Auth: register/login with JWT, roles customer/restaurant/rider/admin
- M2 Orders: state machine PLACED→ACCEPTED→READY→PICKED_UP→DELIVERED, cancel rules, idempotent create
- M3 Rider location pings, silent 60s = offline, nearest rider by haversine distance
- M4 Dispatch: nearest rider offer, 30s accept window, lock prevents double assignment, capacity 2
- M5 Live tracking SSE with rider location, status and ETA
- M6 Payment webhook with HMAC SHA256 signature check, idempotent
- M7 Support ask answers from real order data, delay classification; eval actors for simulator
 
## Run locally
pip install -r requirements.txt
uvicorn main:app --reload
Open http://127.0.0.1:8000/docs

## Tech
Python, FastAPI, PyJWT, SSE
