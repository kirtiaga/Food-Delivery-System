# Food Delivery System

A Python backend and React frontend application for managing restaurants,
customers, orders, payments, delivery, and rider operations.

The database platform is Microsoft SQL Server. Database scripts and migrations
should be reviewed and managed using SQL Server Management Studio (SSMS).

## Current project status

This repository contains the SQL Server schema and test data, a Flask API, and
a React application with authentication, administrator-approved rider and
restaurant onboarding, and customer restaurant/menu browsing.

## Development tools

### Node.js and frontend tooling

- Node.js 24.12.0
- npm 11.6.2
- Prettier 3.10.3
- ESLint 10.17.0
- React Hooks and React Refresh ESLint plugins
- TypeScript ESLint support

### Python tooling

- Python 3.12.10
- Project virtual environment: `.venv`
- Flask with Flask-SQLAlchemy, SQLAlchemy, Flask-JWT-Extended, and `pyodbc`
- Black 26.12.0
- Ruff 0.17.8

### Database

- Microsoft SQL Server
- SQL Server Management Studio

## Setup

### Prerequisites

- Node.js and npm
- Python 3.12
- Git
- Microsoft SQL Server
- ODBC Driver 17 for SQL Server
- SQL Server Management Studio

### Install JavaScript dependencies

```powershell
npm install
```

### Create the Python environment

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item .env.example .env
```

The Flask backend uses SQLAlchemy ORM with `pyodbc`. In `.env`, set a unique
`JWT_SECRET_KEY` and set `DATABASE_URL` to a SQLAlchemy
`mssql+pyodbc` URL for the `FoodDelivery_Test` database. Do not point
development or tests at `FoodDelivery_Prod`. Keep `JWT_COOKIE_SECURE=false`
only for local HTTP development; use HTTPS and `JWT_COOKIE_SECURE=true` in
deployed environments.

For Windows authentication, URL-encode the ODBC connection string:

```powershell
$odbcConnection = 'DRIVER={ODBC Driver 17 for SQL Server};SERVER=<server>\<instance>;DATABASE=FoodDelivery_Test;Trusted_Connection=yes;'
$encodedOdbcConnection = [System.Uri]::EscapeDataString($odbcConnection)
$env:DATABASE_URL = "mssql+pyodbc:///?odbc_connect=$encodedOdbcConnection"
$env:JWT_SECRET_KEY = '<long random secret stored outside source control>'
$env:JWT_COOKIE_SECURE = 'false'
.venv\Scripts\python.exe -m flask --app backend.app:create_app run --debug
```

The database health endpoint is `GET /health`. It checks database connectivity
with `SELECT 1` and returns `503` if the database is unavailable.

Start the React application in a second terminal:

```powershell
npm run dev
```

Vite serves the frontend on its local development port and proxies `/api`
requests to Flask on `127.0.0.1:5000`, keeping authentication cookies
same-origin during development.

Authentication endpoints:

- `POST /api/auth/register` - create a CUSTOMER account or submit a pending
  RIDER/RESTAURANT application
- `POST /api/auth/login` - sign in an approved CUSTOMER, RESTAURANT, RIDER, or
  ADMIN account
- `GET /api/auth/me` - restore the current access-token session
- `POST /api/auth/refresh` - renew the access cookie using the refresh cookie
- `POST /api/auth/logout` - clear the JWT cookies
- `GET /api/auth/applications` - list pending applications (ADMIN only)
- `POST /api/auth/applications/<userId>/decision` - approve or reject an
  application (ADMIN only)

Customer restaurant discovery endpoints:

- `GET /api/restaurants?limit=20&offset=0&city=Bengaluru` - list active
  restaurants in active cities, with optional case-insensitive exact city
  filtering and pagination (approved CUSTOMER only)
- `GET /api/restaurants/<restaurantId>/menu` - list active menu items and their
  availability for an active restaurant (approved CUSTOMER only)

The customer home screen lists restaurants and links to each menu. Unavailable
items remain visible with their availability status; inactive menu items and
restaurants are not exposed. Browsing requires an approved customer session.
Menu prices are returned as decimal strings to preserve SQL Server precision.
Ordering and cart management are not part of this module.

The browser sends the CSRF cookie value in `X-CSRF-TOKEN` for refresh and
logout. Customer registration activates immediately. Rider and restaurant
registration creates a pending application that requires administrator
approval; restaurant applicants type a city and state/province, and new Indian
cities are added automatically. Restaurant coordinates are not collected or
stored. Rider applicants must choose a vehicle type. Admin accounts are
provisioned by a trusted operator with the Flask `create-admin` command and are
not publicly registered. Logout clears browser cookies, but copied tokens are
not revoked server-side and remain valid until expiry; token revocation or
refresh-token rotation is a tracked follow-up.

Run backend tests with:

```powershell
.venv\Scripts\python.exe -m pytest
```

## Available npm commands

```powershell
npm run dev
npm run build
npm test
npm run lint
npm run format
npm run format:check
npm run lint:fix
npm run python:format
npm run python:format:check
npm run python:lint
```

## Project standards

Project decisions and work history are maintained in the `.cursor` directory:

- `.cursor/skills/mandatory-skill/SKILL.md`
- `.cursor/skills/pr-review/SKILL.md`
- `.cursor/skills/project-change-log/SKILL.md`
- `.cursor/skills/decision-brainstorming/SKILL.md`
- `.cursor/project-history/CHANGE_LOG.md`
- `.cursor/project-history/DECISIONS.md`
- `.cursor/project-history/OPEN_ISSUES.md`

## Git workflow

For future completed features, the approved workflow is to run the applicable
checks and review, commit on the feature branch, push it to `origin`, and open
a PR targeting `dev`. Do not push directly to `dev` or `main`, or merge a PR
without separate approval. This standing authorization does not apply to the
already active Flask foundation work.

## Next setup

- Implement customer address management, cart, and order placement workflows
- Implement Saver batching and the restaurant/rider operations
- Add end-to-end coverage across the authenticated customer journeys
