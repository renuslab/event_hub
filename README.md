# EventHub – Event Ticketing API

A Django REST Framework backend API for a simplified event ticketing platform. EventHub allows users to browse events, reserve seats, and cancel reservations.

The application uses PostgreSQL for persistent storage and implements transaction-safe reservation management to prevent overbooking when multiple users attempt to reserve the last available seats simultaneously.

## 1. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.12+ | Backend programming language |
| Django | Backend framework |
| Django REST Framework | REST API development |
| PostgreSQL 18 | Relational database |
| Django ORM | Database operations |
| Docker Compose | PostgreSQL container management |
| psycopg | PostgreSQL database driver |
| Postman | API testing |

## 2. Features

- Create, retrieve, update and delete events.
- Browse events with status and venue filtering.
- Create reservations for available events.
- Validate seat availability and event status.
- Cancel reservations and automatically restore seats.
- Prevent duplicate seat restoration during repeated cancellation requests.
- Prevent overselling through PostgreSQL row-level locking.
- Maintain database integrity using constraints and indexes.
- Calculate confirmed reservation counts for events.
- Log incoming HTTP requests, response status codes and execution times.
- Automated API and PostgreSQL concurrency tests.

## 3. Project Structure

```text
event_hub/
│
├── manage.py
├── requirements.txt
├── README.md
├── compose.yaml
├── .env.example
├── .gitignore
│
├── eventhub/
│   ├── __init__.py
│   ├── settings.py
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
│
└── events/
    ├── __init__.py
    ├── models.py
    ├── serializers.py
    ├── views.py
    ├── urls.py
    ├── middleware.py
    ├── tests.py
    ├── test_concurrency.py
    ├── admin.py
    │
    └── migrations/
        ├── __init__.py
        ├── 0001_initial.py
        └── 0002_event_event_total_seats_gte_one.py
```

## 4. Database Design

### Event

Stores event information, including its venue, date, seat capacity and availability.

| Field | Type | Description |
|---|---|---|
| id | AutoField | Primary key |
| title | CharField | Event title |
| venue | CharField | Event venue |
| date | DateField | Event date |
| total_seats | PositiveIntegerField | Original seat capacity |
| available_seats | PositiveIntegerField | Remaining seats |
| status | CharField | Event status |
| created_at | DateTimeField | Record creation timestamp |

Supported event statuses:

- upcoming
- ongoing
- completed
- cancelled

### Reservation

Stores attendee and reservation information.

| Field | Type | Description |
|---|---|---|
| id | AutoField | Primary key |
| event | ForeignKey | Associated event |
| attendee_name | CharField | Attendee name |
| attendee_email | EmailField | Attendee email |
| seats_reserved | PositiveIntegerField | Number of reserved seats |
| status | CharField | Reservation status |
| created_at | DateTimeField | Record creation timestamp |

Supported reservation statuses:

- confirmed
- cancelled

### Database Relationship

One Event can have multiple Reservations.

The relationship is implemented using a Django ForeignKey with `related_name='reservations'`.

## 5. Database Integrity

The application implements database-level constraints to protect important business rules.

**Event constraints:**

- Total seats must be at least one.
- Available seats cannot exceed total seats.

**Reservation constraints:**

- The number of reserved seats must be at least one.

Database indexes are added to support commonly used queries, including filtering events by status and date and reservations by event and status.

## 6. Installation and Setup

### Prerequisites

- Python 3.12 or later.
- Docker Desktop with Docker Compose.
- Git.
- pip.

### Step 1: Clone the repository

```bash
git clone <your-github-repository-url>
cd event_hub
```

### Step 2: Create a virtual environment

```bash
python -m venv .venv
```

Activate it.

Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

macOS/Linux:

```bash
source .venv/bin/activate
```

### Step 3: Install dependencies

```bash
python -m pip install -r requirements.txt
```

Dependencies include:

- Django
- djangorestframework
- psycopg[binary]
- python-dotenv

### Step 4: Configure environment variables

Create a `.env` file in the project root by copying `.env.example`.

Generate a Django secret key:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Configure `.env`:

```env
DJANGO_SECRET_KEY=your-generated-secret-key
DEBUG=True

DB_NAME=C24_eventhub
DB_USER=C24_eventhub_user
DB_PASSWORD=your-local-database-password
DB_HOST=127.0.0.1
DB_PORT=5432
```

Use your own generated secret key and local database password.

Never commit the actual `.env` file or production credentials to GitHub.

### Step 5: Start PostgreSQL using Docker Compose

The project uses Docker Compose to run PostgreSQL.

```bash
docker compose up -d
```

Verify the container:

```bash
docker compose ps
```

Wait until the PostgreSQL container reports a healthy status.

To inspect database logs:

```bash
docker compose logs db
```

### Step 6: Apply database migrations

```bash
python manage.py migrate
```

This applies the existing Django and EventHub migrations to PostgreSQL.

To generate new migrations after modifying models:

```bash
python manage.py makemigrations
```

Then apply them:

```bash
python manage.py migrate
```

### Step 7: Start the Django development server

```bash
python manage.py runserver
```

The API is available at:

`http://127.0.0.1:8000/api/`

## 7. API Endpoints

### Event APIs

Base path: `/api/events/`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/events/` | List all events |
| POST | `/api/events/` | Create a new event |
| GET | `/api/events/{id}/` | Retrieve an event |
| PUT | `/api/events/{id}/` | Fully update an event |
| PATCH | `/api/events/{id}/` | Partially update an event |
| DELETE | `/api/events/{id}/` | Delete an event |

**Event filtering**

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/events/?status=upcoming` | Filter by event status |
| GET | `/api/events/?venue=mumbai` | Search by venue |
| GET | `/api/events/?status=upcoming&venue=mumbai` | Combine filters |

Venue filtering is case-insensitive and supports partial matches.

### Reservation APIs

Base path: `/api/reservations/`

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/reservations/` | List all reservations |
| POST | `/api/reservations/` | Create a reservation |
| GET | `/api/reservations/{id}/` | Retrieve a reservation |
| GET | `/api/reservations/?event_id=1` | Filter reservations by event |
| POST | `/api/reservations/{id}/cancel/` | Cancel a reservation |

Reservation PUT, PATCH and DELETE operations are intentionally disabled. Reservations must be cancelled through the custom cancellation endpoint to maintain seat inventory consistency.

Cancelled reservations remain in the database for reservation history.

### API Root

`GET /api/`

Displays the registered API resources.

## 8. Sample API Requests and Responses

### Create an Event

**POST** `/api/events/`

Request:

```json
{
    "title": "PyCon India 2027",
    "venue": "NIMHANS Convention Centre, Bangalore",
    "date": "2027-09-20",
    "total_seats": 500,
    "available_seats": 500,
    "status": "upcoming"
}
```

Expected response: `201 Created`

```json
{
    "id": 1,
    "title": "PyCon India 2027",
    "venue": "NIMHANS Convention Centre, Bangalore",
    "date": "2027-09-20",
    "total_seats": 500,
    "available_seats": 500,
    "status": "upcoming",
    "reservations_count": 0
}
```

The response also includes the actual `created_at` timestamp.

### Create a Reservation

**POST** `/api/reservations/`

Request:

```json
{
    "event": 1,
    "attendee_name": "Priya Sharma",
    "attendee_email": "priya@example.com",
    "seats_reserved": 2
}
```

Expected response: `201 Created`

The reservation is confirmed and two seats are deducted from the event's available seat count.

### Overbooking Attempt

If the requested seat count exceeds the available seats, the API returns:

`400 Bad Request`

Example response:

```json
{
    "seats_reserved": [
        "Only 1 seat(s) available."
    ]
}
```

### Cancel a Reservation

**POST** `/api/reservations/1/cancel/`

No request body is required.

Expected response: `200 OK`

The reservation status changes to `cancelled`, and the reserved seats are restored to the associated event.

Attempting to cancel an already cancelled reservation returns:

`400 Bad Request`

## 9. Important Design Decision: Concurrency-Safe Seat Reservation

**Problem**

Consider an event with only one available seat.

If two users attempt to reserve that seat simultaneously, both requests might initially read the same available-seat count.

Without appropriate concurrency control, both users could receive confirmed reservations, resulting in overbooking.

**Solution**

The reservation creation logic uses:

- `transaction.atomic()`
- `select_for_update()`
- A second availability check after acquiring the database lock.

The reservation flow is:

1. Validate the incoming reservation data.
2. Start a database transaction.
3. Lock the corresponding event row using `select_for_update()`.
4. Recheck event status and available seats.
5. Deduct the requested seats.
6. Create the reservation.
7. Commit both database changes together.

If an error occurs, the transaction rolls back both changes.

Cancellation follows the same transactional approach. It locks the reservation and event, restores seats and changes the reservation status in one transaction.

This design prevents overselling and duplicate seat restoration when multiple requests overlap.

**Why PostgreSQL?**

PostgreSQL supports row-level locking through `SELECT FOR UPDATE`, which is used by Django's `select_for_update()`.

SQLite does not provide equivalent row-level locking behavior, so PostgreSQL is used for concurrency verification.

## 10. Automated Testing

The project includes automated API tests and a separate PostgreSQL concurrency test.

### Run all tests

```bash
python manage.py test events
```

### Run API tests

```bash
python manage.py test events.tests
```

### Run PostgreSQL concurrency test

```bash
python manage.py test events.test_concurrency -v 2
```

### Testing Coverage

The automated tests cover:

- Event creation and listing.
- Event filtering by status and venue.
- Event seat-capacity validation.
- Reservation creation and seat deduction.
- Overbooking rejection.
- Reservation cancellation.
- Seat restoration after cancellation.
- Duplicate cancellation prevention.
- Restrictions on completed-event reservations.
- Reservation deletion restrictions.
- Concurrent attempts to book the last available seat.

### Concurrent Booking Test

The concurrency test uses two independent worker threads and separate database connections.

Both requests attempt to reserve the last available seat simultaneously.

Expected results:

| Request | Expected result |
|---|---|
| First reservation | 201 Created |
| Second reservation | 400 Bad Request |
| Final available seats | 0 |
| Confirmed reservations | 1 |

The concurrency test uses Django's `TransactionTestCase` and PostgreSQL.

## 11. Request Logging Middleware

The project includes:

`events/middleware.py`

The custom `RequestLoggingMiddleware` records:

- HTTP request method.
- Request path.
- Response status code.
- Request processing time.

Example terminal output:

```text
Request received: POST /api/reservations/
POST /api/reservations/ - 201 - 0.03s
```

The middleware is registered in Django's `MIDDLEWARE` configuration and uses Python's standard logging system.

## 12. Postman Testing Evidence

The following screenshots should be included in the repository as actual Postman captures.

| Screenshot | Test scenario | Expected status |
|---|---|---|
| 01-reservation-success.png | Successful reservation | 201 Created |
| 02-overbooking-failure.png | Overbooking attempt | 400 Bad Request |
| 03-reservation-cancel.png | Successful cancellation | 200 OK |

Suggested folder structure:

```text
docs/
└── postman/
    ├── 01-reservation-success.png
    ├── 02-overbooking-failure.png
    └── 03-reservation-cancel.png
```

Screenshots should show the request URL, HTTP method, response body and status code.

## 13. Security and Repository Guidelines

- Keep `.env` out of Git.
- Never commit real secret keys or production database passwords.
- Include `.env.example` with placeholder values.
- Commit all application migrations.
- Exclude the virtual environment and Python cache files.
- Use secure credentials and appropriate Django settings for production deployment.

Example `.gitignore`:

```gitignore
.env
.venv/
__pycache__/
*.py[cod]
*.sqlite3
.vscode/
.idea/
```

## 14. Future Improvements

Potential future enhancements include:

- User authentication and role-based permissions.
- Reservation expiration and temporary seat holds.
- Payment integration.
- Email confirmations and notifications.
- Pagination for event and reservation listings.
- API throttling and rate limiting.
- Deployment using Dockerized Django and PostgreSQL.
- Monitoring and structured application logging.

## 15. Project Summary

EventHub demonstrates Django REST Framework API development with PostgreSQL integration, ORM relationships, serializer validation, ViewSets, router-based URL configuration and custom middleware.

The main engineering focus is maintaining accurate seat inventory when multiple users reserve or cancel tickets concurrently.

The project uses PostgreSQL transactions, row-level locks and automated concurrency testing to demonstrate reliable reservation management.