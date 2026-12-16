# Architecture

Momayz is a Django backend for a mobile app that runs a student bus network in
Egypt: towns are linked to the university by recurring routes, students book
single trips or monthly packages with prepaid credits, and support runs over
a real-time chat.

- [System overview](#system-overview)
- [Apps and responsibilities](#apps-and-responsibilities)
- [Data model](#data-model)
- [How the schedule is generated](#how-the-schedule-is-generated)
- [Booking without overbooking](#booking-without-overbooking)
- [Monthly packages](#monthly-packages)
- [Real-time support chat](#real-time-support-chat)
- [Payments](#payments)
- [Authentication and phone verification](#authentication-and-phone-verification)
- [Background jobs](#background-jobs)
- [Configuration](#configuration)

---

## System overview

```mermaid
flowchart LR
    app["📱 Flutter app"]
    admin["🧑‍💼 Support / admin"]

    subgraph server["Daphne (ASGI)"]
        http["Django REST Framework<br/>HTTP + JWT"]
        ws["Django Channels<br/>WebSockets + JWT"]
    end

    subgraph jobs["Celery"]
        beat["beat<br/>(scheduler)"]
        worker["worker"]
    end

    pg[("PostgreSQL")]
    redis[("Redis")]

    s3["Amazon S3<br/>(via API Gateway)"]
    paymob["Paymob"]
    fcm["Firebase Cloud Messaging"]
    sms["SMS Misr"]

    app -- REST --> http
    app <-- chat --> ws
    admin <-- chat --> ws
    app -- images / voice notes --> s3

    http --> pg
    ws --> pg
    ws <--> redis
    beat --> redis --> worker
    worker --> pg

    paymob -- signed callback --> http
    http -- OTP --> sms
    worker -- push --> fcm
```

| Concern | Technology |
| --- | --- |
| API | Django 4.2, Django REST Framework, dj-rest-auth, SimpleJWT |
| Real time | Django Channels 4 on Daphne, Redis channel layer |
| Background jobs | Celery 5 with Redis broker, django-celery-beat, django-celery-results |
| Database | PostgreSQL (SQLite for local development and tests) |
| Media | Amazon S3 behind API Gateway (the app uploads directly, the backend stores URLs) |
| Integrations | Paymob (payments), Firebase Cloud Messaging (push), SMS Misr (OTP) |

## Apps and responsibilities

| App | Owns |
| --- | --- |
| [`users`](../users) | Custom user model (phone number login), credits ledger, push notifications |
| [`otp`](../otp) | One-time codes: generation, SMS delivery, rate limiting, verification |
| [`locations`](../locations) | Governorates and areas (home towns and destinations) |
| [`flightsInfo`](../flightsInfo) | Static timetable data: buses, weekly time slots, monthly packages |
| [`flights`](../flights) | Routes (`Program`), concrete trips (`Flight`), schedule generation, seat counting |
| [`reservations`](../reservations) | Booking, cancelling, rescheduling, subscriptions |
| [`payment`](../payment) | Paymob callback with HMAC verification, transaction log |
| [`chat`](../chat) | WebSocket consumers, JWT socket authentication, chat history |
| [`settings`](../settings) | FAQ, admin branding and the periodic Celery tasks |
| [`project`](../project) | Django settings, ASGI routing, Celery app, time helpers |

Each app keeps HTTP concerns in `views.py`, domain rules on the models, and
anything that spans models or talks to the outside world in `services.py`
(or `sms.py` / `tasks.py`).

> "Flight" is the codebase's word for a single bus trip.

## Data model

```mermaid
erDiagram
    Govern ||--o{ Area : contains
    Area ||--o{ User : "home town"
    Area ||--o{ Package : "offered in"

    Area ||--o{ Program : "move_from"
    Area ||--o{ Program : "move_to"
    Bus ||--o{ Program : runs
    Program }o--o{ Appointments : "runs at"
    Day ||--o{ Appointments : on

    Program ||--o{ Flight : generates
    Flight ||--o{ Reservation : "seats"
    User ||--o{ Reservation : books
    Subscription ||--o{ Reservation : "prepaid seats"
    Package ||--o{ Subscription : "bought as"
    User ||--o{ Subscription : owns

    User ||--o{ Payment : "tops up"
    User ||--|| Chat : has
    Chat ||--o{ Message : contains

    User {
        string username "phone number"
        string name
        string gender
        decimal credits
        string notification_token
    }
    Program {
        decimal price
        duration duration
        bool auto_create
    }
    Flight {
        date date
        time time
        int taken_seats
        int total_seats
        bool notified
    }
    Reservation {
        int seat_number "unique per flight"
        datetime reserved_at
    }
    Package {
        string name
        int num_of_flights
        decimal price
    }
    Payment {
        int transaction_id
        decimal amount_cents
        bool success
    }
```

The first design sketch is in [`images/erd.png`](../images/erd.png).

## How the schedule is generated

Operators never create trips by hand. They describe the network once:

1. **`Appointments`**: weekly slots such as *Sunday 07:30*.
2. **`Program`**: a route (town → university or back) with a bus, price,
   duration and the set of slots it runs at.

Every night the `midnight` task calls `generate_flights_for_date(today + 30)`,
which creates one `Flight` for each slot of each active program that falls on
that weekday. `get_or_create` makes it idempotent, and a program can be paused
with `auto_create = False`. The result is a rolling 30-day schedule that
students can book into.

## Booking without overbooking

A reservation touches three things that must stay consistent: the seat map,
the flight's seat counter and the user's balance. `Reservation.save()` does
all of it inside one `transaction.atomic()` block:

```mermaid
sequenceDiagram
    participant App
    participant API as ReservationView
    participant DB as PostgreSQL

    App->>API: POST /reservation/ {flight_id}
    API->>DB: BEGIN
    API->>DB: SELECT … FROM flight WHERE id = ? FOR UPDATE
    Note over API,DB: concurrent bookings for this flight wait here
    API->>DB: SELECT seat_number FROM reservation WHERE flight = ?
    API->>API: pick a free seat (women from the front, men from the back)
    API->>DB: UPDATE user SET credits = credits - price<br/>WHERE id = ? AND credits >= price
    API->>DB: UPDATE flight SET taken_seats = taken_seats + 1<br/>WHERE id = ? AND taken_seats < total_seats
    API->>DB: INSERT reservation (flight, seat_number)
    API->>DB: COMMIT
    API-->>App: 201 + ticket
```

Several layers each prevent overbooking on their own:

| Layer | Guarantees |
| --- | --- |
| `SELECT … FOR UPDATE` on the flight row | Seat picking for one flight is serialized |
| Conditional `UPDATE … WHERE taken_seats < total_seats` | The counter can never pass capacity, even from a stale object |
| Conditional `UPDATE … WHERE credits >= price` | A balance can't be spent twice by parallel requests |
| `unique_together = (flight, seat_number)` | The database rejects a double-sold seat outright |
| `transaction.atomic()` | Any failure rolls back the charge and the counter together |

**Seat assignment.** Seats are picked from the actual reservations rather
than the counter, so seats freed by cancellations are reused. Women are seated
from the front of the bus and men from the back, which keeps them apart
without fixed sections.

**Cancelling** (`Reservation.delete`) frees the seat and refunds what was
paid: the trip price, or the per-trip share of a package.

**Rescheduling** (`Reservation.replace`) moves a booking to another flight
on the same route in one transaction: lock the target, pick a seat there, then
move the counters.

## Monthly packages

A package is *N trips a month in a town*. The student picks weekdays and
times in the app:

```json
{
  "package_id": 2,
  "days": [
    {"day": "2023-11-05", "go_at": "07:30", "return_at": "15:00"},
    {"day": "2023-11-07", "go_at": "07:30", "return_at": "15:00"}
  ]
}
```

`package_flights()` repeats each day for four weeks and resolves an outbound
and a return flight for every date. `Subscription.objects.subscribe()` then
books all of them **all or nothing**: reservations are created inside one
transaction, the package price is charged once at the end, and if any flight
is full or the balance is short, everything rolls back. The API returns which
flight was full so the app can suggest another time.

## Real-time support chat

```mermaid
flowchart LR
    U["Student socket<br/>ws/chat/&lt;id&gt;/"] -- send --> C1["ChatConsumer"]
    A1["Agent socket<br/>ws/chat/&lt;id&gt;/"] -- reply --> C1
    C1 -- save --> DB[("Message")]
    C1 -- group_send --> R["group chat_&lt;id&gt;"]
    C1 -- group_send --> G["group chat_admin"]
    R --> U
    R --> A1
    G --> D["Support dashboard<br/>ws/chat-admin/"]
```

- Every user has one room, `chat_<user_id>`. Each message is saved, then
  broadcast to that room (the student and any agent in it) and to
  `chat_admin`, a single feed of every conversation for the support dashboard.
- **Authentication.** Mobile WebSocket clients can't set headers, so the JWT
  access token goes in the query string (`?token=…`).
  [`JWTAuthMiddleware`](../chat/middleware.py) validates it with SimpleJWT
  (signature and expiry). A user may only join their own room. Only staff can
  join other rooms or the admin feed, and `sent_by_admin` is decided by the
  server, not the client.
- **Read receipts.** `{"seen_by": …}` updates `user_last_seen` /
  `admin_last_seen`, which drive the unread badges in `GET /chat/list/`.
- **Media.** Images and voice notes are uploaded by the app to S3 through API
  Gateway. Only their URLs travel over the socket.

## Payments

Top-ups go through Paymob's hosted checkout. When a transaction finishes,
Paymob calls `POST /payment/?hmac=<signature>`:

1. **Verify.** Build the string Paymob signs (20 transaction fields in a fixed
   order, booleans lowercased), compute HMAC-SHA512 with the secret and compare
   with `hmac.compare_digest`. Anything else gets `401` before the payload is
   read.
2. **Deduplicate.** Paymob retries callbacks, so a `transaction_id` that was
   already recorded is acknowledged and ignored.
3. **Record and credit.** Store the transaction, add the amount to the
   user's credits atomically and send a push notification.

## Authentication and phone verification

- Users log in with **phone number + password** and get a JWT pair (15-minute
  access token, 10-day rotating refresh token). The login call also stores the
  device's FCM token, and logout clears it.
- **Sign-up and password reset** both need an SMS OTP:
  - Codes are 6 digits from `secrets`, valid for 15 minutes, and compared in constant time.
  - Only Egyptian mobile numbers (`010/011/012/015`) are accepted.
  - Each number is rate limited to 5 codes an hour, 10 a day and 20 in total.
- `GET/PATCH/DELETE /users/<id>` only ever resolves to the signed-in user.
  `credits` and `username` are read-only.

## Background jobs

| Task | Schedule | Does |
| --- | --- | --- |
| `settings.tasks.midnight` | Daily, 00:00 | Deletes reservations and flights older than 30 days and OTPs older than a day, then generates flights for the day 30 days ahead |
| `settings.tasks.flight_notification` | Every 30 min, 06:00–18:59 | Finds today's flights leaving in the next ~30 minutes that weren't notified yet and pushes a reminder to every passenger |
| `users.tasks.send_push_notification` | On demand | Sends one FCM push, retrying up to 3 times on network errors |

The beat schedule lives in [`project/celery.py`](../project/celery.py) and is
stored with `django-celery-beat`, so it can also be adjusted from the admin.

## Configuration

All configuration comes from environment variables; see
[`.env.example`](../.env.example). With nothing set, the project falls back to:

| Missing | Fallback |
| --- | --- |
| `POSTGRES_DB` | SQLite file |
| `REDIS_URL` | In-memory channel layer, and Celery tasks run inline |
| `SMS_MISR_*` | OTP codes are logged instead of sent |
| `FCM_SERVER_KEY` | Notifications are logged instead of sent |
| `PAYMOB_HMAC_SECRET` | Every payment callback is rejected |

So `git clone && pip install && migrate && runserver` works with no services
running, and production only needs environment variables.
