<div align="center">

# 🚌 Momayz

**The backend of a real-world bus booking platform for university students in Egypt.**

Phone sign-up with OTP · real-time seat booking that can't overbook · monthly subscriptions ·
live support chat with voice notes and images · Paymob payments · push reminders before every trip

<br/>

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-4.2_LTS-092E20?logo=django&logoColor=white)
![DRF](https://img.shields.io/badge/REST_Framework-JWT-A30000?logo=django&logoColor=white)
![Channels](https://img.shields.io/badge/Channels-WebSockets-44B78B)
![Celery](https://img.shields.io/badge/Celery-Beat_+_Worker-37814A?logo=celery&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![AWS S3](https://img.shields.io/badge/AWS-S3_+_API_Gateway-FF9900?logo=amazonaws&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?logo=docker&logoColor=white)

<br/>

<img src="images/main-1.png" alt="Momayz app: home, my trips, today's trips, ticket and contact screens" width="100%"/>

[**Architecture**](docs/ARCHITECTURE.md) · [**API reference**](docs/API.md) · [**Download the APK**](https://drive.google.com/file/d/1z-Dt57mTGP68NIGNCPpF2VQsk6TMJTq9/view?usp=sharing)

</div>

---

## About

Momayz runs a bus network that takes students from their home towns to the
university and back. The Flutter app (in Arabic) lets students:

- sign up with their phone number
- see today's and tomorrow's trips and book a seat in two taps
- buy a monthly package that books a whole month at once
- move a ticket to another time
- top up credits by card or wallet
- chat with support, including voice notes and photos

This repository is the **backend**: a Django REST API with WebSockets for the
chat, Celery for scheduled work, PostgreSQL and Redis. It ran in production
and is published here as a portfolio project.

## Highlights

<table>
<tr>
<td width="50%" valign="top">

### 🔒 Booking that can't overbook
Each booking is one transaction: lock the flight row (`SELECT … FOR UPDATE`),
pick a seat, charge credits with a conditional `UPDATE … WHERE credits >= price`,
then increment seats with `UPDATE … WHERE taken_seats < total_seats`. A
`UNIQUE (flight, seat_number)` constraint backs it up. Two students can't get
the same seat and a balance can't be spent twice.

</td>
<td width="50%" valign="top">

### 🗓️ A schedule that builds itself
Operators define routes and weekly time slots once. Every midnight a Celery
job generates the trips for 30 days ahead, cleans up old data and keeps a
rolling booking window, with no manual data entry.

</td>
</tr>
<tr>
<td valign="top">

### 💬 Real-time support chat
Django Channels with JWT-authenticated WebSockets. Each student has a private
room, and agents get one live feed of every conversation, with read receipts,
unread badges, and voice notes and images stored on Amazon S3.

</td>
<td valign="top">

### 💳 Verified payments
Paymob callbacks are trusted only after an **HMAC-SHA512** signature check
with a constant-time comparison. Retried callbacks are deduplicated, and
credits are added atomically.

</td>
</tr>
<tr>
<td valign="top">

### 📦 All-or-nothing subscriptions
A monthly package books up to 40 trips at once. If any one of them is full or
the balance is short, everything rolls back, and the app is told which trip
failed so it can offer another time.

</td>
<td valign="top">

### 🔔 Push reminders and OTP
A Celery beat task pushes an FCM reminder 30 minutes before each departure.
Sign-up and password reset use SMS OTP codes (from `secrets`, expiring, rate
limited per number).

</td>
</tr>
</table>

Smaller details: women are seated from the front of the bus and men from the
back; seats freed by cancellations are reused; cancelling refunds the exact
amount paid, including a package's per-trip share.

## Architecture

```mermaid
flowchart LR
    app["📱 Flutter app"] -- REST + JWT --> api
    app <-- WebSocket --> ws
    agent["🧑‍💼 Support"] <-- WebSocket --> ws
    app -- media --> s3["Amazon S3"]

    subgraph daphne["Daphne · ASGI"]
        api["Django REST Framework"]
        ws["Django Channels"]
    end

    api --> pg[("PostgreSQL")]
    ws --> pg
    ws <--> redis[("Redis")]
    beat["Celery beat"] --> redis --> worker["Celery worker"]
    worker --> pg

    paymob["Paymob"] -- HMAC-signed callback --> api
    api -- OTP --> sms["SMS Misr"]
    worker -- push --> fcm["Firebase"]
```

More detail, with sequence diagrams, the data model and design decisions, is in
**[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)**.

## Tech stack

| Layer | Tools |
| --- | --- |
| API | Django 4.2 LTS, Django REST Framework, dj-rest-auth, SimpleJWT |
| Real time | Django Channels, Daphne, Redis channel layer |
| Jobs | Celery, django-celery-beat, django-celery-results |
| Data | PostgreSQL, Redis |
| Cloud and integrations | Amazon S3 + API Gateway, Paymob, Firebase Cloud Messaging, SMS Misr |
| Tooling | Docker Compose, GitHub Actions, Ruff |

## Getting started

### Option 1: just Python (no services needed)

Without Postgres or Redis configured, the project uses SQLite, an in-memory
channel layer and inline Celery tasks.

```bash
git clone https://github.com/Kar1mAhmed/Momayz-Public.git
cd Momayz-Public
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

python manage.py migrate
python manage.py seed_demo        # demo towns, routes, packages, users and 30 days of trips
python manage.py runserver        # Daphne serves both HTTP and WebSockets
```

### Option 2: the full stack with Docker

```bash
docker compose up --build                          # API, worker, beat, PostgreSQL, Redis
docker compose exec web python manage.py seed_demo
```

Then open <http://localhost:8000/admin/> or try the API:

```bash
# Log in as the demo student
curl -X POST localhost:8000/users/login/ -H "Content-Type: application/json" \
     -d '{"username": "01012345678", "password": "momayz-demo"}'

# Tomorrow's trips, then book one
curl localhost:8000/flights/tomorrow/ -H "Authorization: Bearer <access>"
curl -X POST localhost:8000/reservation/ -H "Authorization: Bearer <access>" \
     -H "Content-Type: application/json" -d '{"flight_id": 13}'
```

| Demo account | Phone | Password |
| --- | --- | --- |
| Student | `01012345678` | `momayz-demo` |
| Admin | `01000000000` | `momayz-admin` |

Configuration lives in environment variables. See [`.env.example`](.env.example).

## API at a glance

| Area | Endpoints |
| --- | --- |
| Auth | `POST /otp/generate/` · `POST /otp/verify/` · `POST /users/registration/` · `POST /users/login/` · `POST /users/rest-password/` |
| Trips | `GET /flights/today/` · `GET /flights/tomorrow/` · `GET /flights/by-date/` |
| Booking | `GET/POST /reservation/` · `POST /reservation/edit/` · `GET/POST /reservation/package/` |
| Timetable | `GET /info/packages/` · `GET /info/go-at/` · `GET /info/return-at/` |
| Chat | `GET /chat/` · `WS /ws/chat/<id>/` · `WS /ws/chat-admin/` (staff) |
| Payments | `POST /payment/` (Paymob callback) |

The full reference, with request and response examples, is in **[docs/API.md](docs/API.md)**.

## Project structure

```
├── project/          settings, ASGI routing, Celery app and beat schedule, time helpers
├── users/            custom user (phone login), credits, push notifications
├── otp/              OTP generation, SMS delivery, rate limiting
├── locations/        governorates and towns
├── flightsInfo/      buses, weekly time slots, monthly packages
├── flights/          routes, trips, schedule generation, atomic seat counting, seed_demo
├── reservations/     booking, cancelling, rescheduling, subscriptions
├── payment/          Paymob callback and HMAC verification
├── chat/             WebSocket consumers and JWT socket authentication
├── settings/         FAQ, admin setup and the periodic Celery tasks
└── docs/             architecture and API reference
```

Inside each app, `views.py` handles HTTP, the models hold the domain rules,
and `services.py` holds logic that spans models or calls external services.

## Tests

```bash
python manage.py test
ruff check . && ruff format --check .
```

48 tests cover booking, seat allocation, concurrency guards, refunds,
rescheduling, all-or-nothing subscriptions, schedule generation, OTP
flows and rate limits, Paymob signature checks, WebSocket authorization and
message routing, and account isolation. CI runs them with the linter on every push.

## Screenshots

<table>
<tr>
<td align="center"><b>Sign up and phone verification</b></td>
</tr>
<tr>
<td><img src="images/register.png" alt="Registration screens"/></td>
</tr>
<tr>
<td align="center"><b>Top-ups, card payment and monthly package scheduling</b></td>
</tr>
<tr>
<td><img src="images/main-2.png" alt="Booking and package screens"/></td>
</tr>
<tr>
<td align="center"><b>Support chat with voice notes and images</b></td>
</tr>
<tr>
<td><img src="images/chat.png" alt="Chat screens"/></td>
</tr>
<tr>
<td align="center"><b>Settings: profile, avatar, home town, logout and themes</b></td>
</tr>
<tr>
<td><img src="images/settings.png" alt="Settings screens"/></td>
</tr>
</table>

---

<div align="center">

📲 **Try the app:** [download the Android APK](https://drive.google.com/file/d/1z-Dt57mTGP68NIGNCPpF2VQsk6TMJTq9/view?usp=sharing)

</div>
