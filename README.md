# Food Delivery System

A Python backend and React frontend application for managing restaurants,
customers, orders, payments, delivery, and rider operations.

The database platform is Microsoft SQL Server. Database scripts and migrations
should be reviewed and managed using SQL Server Management Studio (SSMS).

## Current project status

This repository contains the initial development setup, project governance,
versioned SQL Server schema with test data, and the initial Flask backend
foundation. The React application has not yet been implemented.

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
- Flask with Flask-SQLAlchemy, SQLAlchemy, and `pyodbc`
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
```

The Flask backend uses SQLAlchemy ORM with `pyodbc`. Set `DATABASE_URL` to a
SQLAlchemy `mssql+pyodbc` URL for the `FoodDelivery_Test` database before
starting the application. Do not point development or tests at
`FoodDelivery_Prod`.

For Windows authentication, URL-encode the ODBC connection string:

```powershell
$odbcConnection = 'DRIVER={ODBC Driver 17 for SQL Server};SERVER=<server>\<instance>;DATABASE=FoodDelivery_Test;Trusted_Connection=yes;'
$encodedOdbcConnection = [System.Uri]::EscapeDataString($odbcConnection)
$env:DATABASE_URL = "mssql+pyodbc:///?odbc_connect=$encodedOdbcConnection"
.venv\Scripts\python.exe -m flask --app backend.app:create_app run --debug
```

The database health endpoint is `GET /health`. It checks database connectivity
with `SELECT 1` and returns `503` if the database is unavailable.

Run backend tests with:

```powershell
.venv\Scripts\python.exe -m pytest
```

## Available npm commands

```powershell
npm run format
npm run format:check
npm run lint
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

- Install React and its test dependencies
- Define the React application structure
- Implement authentication, restaurant and order APIs, and Saver batching
- Add initial frontend tests
