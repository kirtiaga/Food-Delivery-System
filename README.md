# Food Delivery System

A Python backend and React frontend application for managing restaurants,
customers, orders, payments, delivery, and rider operations.

The database platform is Microsoft SQL Server. Database scripts and migrations
should be reviewed and managed using SQL Server Management Studio (SSMS).

## Current project status

This repository contains the initial development setup, project governance,
and a versioned SQL Server schema with test data. Application source code,
React dependencies, and Flask backend dependencies/scaffolding are not yet
implemented.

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

Do not commit or push without explicit user permission. Before committing or
pushing, use the project formatting, linting, testing, and review skills.

## Next setup

- Create the Flask backend structure and install its dependencies
- Install React and its test dependencies
- Define the application folder structure
- Configure SQL Server connection settings through environment variables
- Create the first database migration
- Add initial backend and frontend tests
