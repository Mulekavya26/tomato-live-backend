# Tomato Live — Architecture

Tomato Live is a food delivery backend. Customer orders food, restaurant accepts, nearest free rider gets an offer, and customer tracks the rider live.

## Tech used
- Python and FastAPI
- JWT token for login
- SSE for live tracking
- GitHub for code, Render for live link

## Main flow
Customer login -> place order -> payment success -> restaurant accepts -> food ready -> nearest rider offer -> rider accepts -> pickup -> live tracking -> delivered

## M1 Login
JWT token, roles customer/restaurant/rider/admin.

## M2 Orders
PLACED -> ACCEPTED -> READY -> PICKED_UP -> DELIVERED. Same Idempotency-Key = one order only.

## M3 Rider location
Location ping, 60 seconds silent = offline. Haversine nearest rider.

## M4 Dispatch
30 seconds accept, lock stops double rider, capacity 2.

## M5 Live tracking
SSE every 2 seconds, ETA distance / 25 kmph.

## M6 Payment
HMAC signature check, same payment one time only.

## M7 Support
Answers from real order data, never invents status.

Live:
https://tomato-live-backend-no44.onrender.com/docs


Customer -> FastAPI -> Order -> Dispatch -> Rider
                     |
                 SSE Tracking -> Customer
Payment Webhook -> FastAPI

## Data model

Data is stored in memory using Python dictionaries:

- users: email -> name, password_hash, role
- orders: order id -> status, total, restaurant_id, items, customer, rider_id, customer_lat, customer_lng, restaurant_lat, restaurant_lng, payment_status, created_at
- riders: rider id -> lat, lng, last_ping, capacity, active_orders
- offers: offer id -> order, rider, expiry time, status
- idempotency_keys: Idempotency-Key -> order id
- processed_payments: set of processed payment event ids

## Trade-offs

- In-memory dictionaries are simple and fast for this project, but data is lost when the server restarts. A real database is the next step.
- One main.py file keeps the project easy to review, but a bigger project should split auth, orders, dispatch, tracking, and payments into modules.
- Dispatch currently runs inside the API flow. An async queue worker with timeout re-dispatch is the next improvement.
- SSE is simple for one-way live tracking updates. WebSockets would be better if two-way live communication is needed.
- Haversine distance is simple for nearest-rider calculation, but it does not use real road distance or traffic.
- Passwords are hashed, but production should use a stronger password hashing method like bcrypt or Argon2.
- Render free hosting can sleep, so the first live-link open can be slow.