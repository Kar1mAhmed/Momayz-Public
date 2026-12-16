# API reference

Base URL: `http://localhost:8000`. Bodies are JSON. Unless marked
**public**, endpoints need `Authorization: Bearer <access token>`.

User-facing `detail` messages are in Arabic, because the app is.

- [Auth and account](#auth-and-account)
- [Phone verification](#phone-verification)
- [Locations](#locations)
- [Flights](#flights)
- [Timetable and packages](#timetable-and-packages)
- [Reservations](#reservations)
- [Payments](#payments)
- [Chat](#chat)
- [Settings](#settings)

---

## Auth and account

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/users/registration/` | **Public.** Sign up (verify the phone number with OTP first) |
| `POST` | `/users/login/` | **Public.** Log in and get a JWT pair |
| `POST` | `/users/logout/` | Log out and stop push notifications to this device |
| `POST` | `/users/token/refresh/` | **Public.** Exchange a refresh token for a new pair |
| `GET` | `/users/user/` | The signed-in user's profile |
| `GET` `PATCH` `DELETE` | `/users/<id>` | Your own account only (any other id → `404`) |
| `POST` | `/users/rest-password/` | **Public.** Reset the password with an OTP |

**Register**

```json
POST /users/registration/
{
  "username": "01012345678",
  "password": "s3cure-pass",
  "password2": "s3cure-pass",
  "name": "Mariam Ali",
  "email": "mariam@example.com",
  "gender": "F",
  "city": 2,
  "notification_token": "<fcm token>"
}
```

**Login**

```json
POST /users/login/
{ "username": "01012345678", "password": "s3cure-pass", "notification_token": "<fcm token>" }

200 OK
{
  "access": "eyJ…",
  "refresh": "eyJ…",
  "user": { "id": 1, "username": "01012345678", "name": "Mariam Ali", "credits": "250.00", "city": 2, "city_name": "أبوتيج", … }
}
```

**Reset password**

```json
POST /users/rest-password/
{ "username": "01012345678", "password": "new-pass", "password2": "new-pass", "otp": "482913" }
```

## Phone verification

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/otp/generate/` | **Public.** Send a code. `{"phone_number": "010…", "reset": false}` |
| `POST` | `/otp/verify/` | **Public.** Check a code. `{"phone_number": "010…", "code": "482913"}` |

| Status | Meaning |
| --- | --- |
| `201` | Code sent |
| `400` | Not an Egyptian mobile number, or (with `reset`) no such user |
| `403` | Rate limit reached |
| `409` | Number already registered (send `"reset": true` to reset a password) |
| `502` | The SMS gateway failed |

## Locations

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/locations/govern/` | **Public.** Governorates |
| `GET` | `/locations/city/?govern_id=1` | **Public.** Home towns in a governorate |

## Flights

Only flights with free seats are returned.

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/flights/today/` | Today's flights to or from your town |
| `GET` | `/flights/tomorrow/` | Tomorrow's flights to or from your town |
| `GET` | `/flights/by-date/?date=2023-11-05&move_from=أبوتيج&move_to=الجامعة` | Search one route on one day |

```json
[
  {
    "id": 13,
    "date": "2023-11-05",
    "time": "07:00:00",
    "arrive_at": "07:30:00",
    "taken_seats": 3,
    "total_seats": 14,
    "move_from": "أبوتيج",
    "move_to": "الجامعة",
    "price": "25.00",
    "flight_type": "ذهاب"
  }
]
```

`flight_type` is `ذهاب` (outbound, to the university) or `عودة` (return).

## Timetable and packages

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/info/packages/` | Monthly packages in your town |
| `GET` | `/info/go-at/` | Weekly outbound slots from your town |
| `GET` | `/info/return-at/` | Weekly return slots to your town |

## Reservations

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/reservation/` | Your upcoming tickets |
| `POST` | `/reservation/` | Book a trip. `{"flight_id": 13}` |
| `POST` | `/reservation/edit/` | Move a ticket to another flight on the same route |
| `GET` | `/reservation/package/` | Your current package (or a summary of your last 30 days of single trips) |
| `POST` | `/reservation/package/` | Buy a monthly package |

**Book**

```json
POST /reservation/
{ "flight_id": 13 }

201 Created
{
  "detail": "تم حجز الرحلة بنجاح.",
  "reservation_info": {
    "id": 7, "seat_number": 1, "move_from": "أبوتيج", "move_to": "الجامعة",
    "date": "2023-11-05", "time": "07:00:00", "arrive_at": "07:30:00", "price": "25.00", "subscription": null
  }
}
```

`400` means not enough credits or the flight is full. `404` means the flight doesn't exist.

**Reschedule**

```json
POST /reservation/edit/
{ "reservation_to_cancel": 7, "flight_to_reserve": 21 }
```

A trip can't be rescheduled on the day it leaves.

**Buy a package**

```json
POST /reservation/package/
{
  "package_id": 2,
  "days": [
    { "day": "2023-11-05", "go_at": "07:00", "return_at": "14:00" },
    { "day": "2023-11-07", "go_at": "08:30", "return_at": "16:30" }
  ]
}
```

`days` needs exactly `num_of_flights / 8` entries (4 weeks × 2 trips a day).
If any flight is full, nothing is booked and the response says which one:

```json
400 Bad Request
{ "detail": "Flight is full.", "error_at_flight": { "id": 57, "date": "2023-11-19", … } }
```

## Payments

| Method | Path | Description |
| --- | --- | --- |
| `POST` | `/payment/?hmac=<signature>` | Paymob transaction callback (server-to-server, HMAC-signed) |

Callbacks with a missing or wrong signature get `401`. Retries of a recorded
transaction are acknowledged and ignored.

## Chat

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/chat/` | Your message history |
| `GET` | `/chat/list/` | **Staff.** Every conversation, with last message and unread flags |
| `WS` | `/ws/chat/<user_id>/?token=<access>` | Your conversation (staff can open anyone's) |
| `WS` | `/ws/chat-admin/?token=<access>` | **Staff.** Live feed of every conversation |

Client → server frames:

```json
{ "text": "Is the 7:00 bus running?" }
{ "image": "https://<bucket>.s3.amazonaws.com/…jpg" }
{ "voice": "https://<bucket>.s3.amazonaws.com/…m4a" }
{ "seen_by": "user" }
```

Server → client frames:

```json
{ "message": { "id": 31, "chat": 4, "text": "Is the 7:00 bus running?", "image": null, "voice": null, "sent_by_admin": false, "time": "…" } }
{ "message": { "seen_by": "admin", "chat_id": 4 } }
```

Connections without a valid token, or to someone else's room, are refused at the handshake.

## Settings

| Method | Path | Description |
| --- | --- | --- |
| `GET` | `/settings/QA/` | FAQ entries |
