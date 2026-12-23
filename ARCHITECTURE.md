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