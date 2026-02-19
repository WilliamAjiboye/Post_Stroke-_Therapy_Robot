# Rehab Robot Platform

This project connects:
- ESP32 EMG/HR/angle telemetry ingestion
- Adaptive therapy recommendations
- A Flask web platform with multi-user login and admin account management

## Web Module (Now Multi-User)

The web app now supports:
- Public landing page at `/`
- User login at `/login`
- Authenticated therapy dashboard at `/dashboard`
- Dedicated profile management page at `/profile`
- Dedicated training plan page at `/training-plan`
- Admin dashboard at `/admin`
- Admin user management at `/admin/users`
- Session start/stop controls that issue hardware commands
- Account detail update, password reset, and account verification from the profile page

Admin capabilities include:
- Create users
- Enable/disable accounts
- Promote/demote roles (`user` / `admin`)
- Reset passwords

## Database

Authentication users are stored with SQLAlchemy.
Default setup in this project now uses SQLite (file-based DB).

Credentials are loaded from a project `.env` file.
Operational robot/app settings are defined in `config.py`.
On startup, tables are created automatically and a default admin is seeded from `.env` values.

## Required `.env` Credentials

Create a `.env` file in project root (or copy `.env.example`) and set:

```env
SECRET_KEY=replace-with-a-strong-secret
ADMIN_USERNAME=margaret_admin
ADMIN_EMAIL=you@example.com
ADMIN_PASSWORD=replace-with-a-strong-password
```

## Runtime Settings In `config.py`

Update these in `config.py`:
- `SIMULATION_MODE`
- `SERIAL_PORT`
- `BAUD_RATE`
- `EMG_ACTIVE_THRESHOLD`
- `HR_DISCOMFORT_LIMIT`
- `READINGS_PER_SESSION`
- `ABSOLUTE_MAX_ANGLE`
- `ABSOLUTE_MIN_SPEED`
- `ABSOLUTE_MAX_SPEED`
- `ML_MODEL_ENABLED`
- `ML_MODEL_PATH`

SQLite file location:
- Flask/SQLAlchemy relative SQLite URIs are created under `instance/`
- This project uses `sqlite:///rehab_robot.db`, so your DB file will be `instance/rehab_robot.db`

## Install

```bash
pip install -r requirements.txt
```

## Run

```bash
python run.py
```

Then open:
- `http://127.0.0.1:5000/` for landing/login
- `http://127.0.0.1:5000/dashboard` for telemetry/session view
- `http://127.0.0.1:5000/profile` for account/profile management

## API Endpoints (Login Required)

- `GET /api/data`
- `GET /api/patient`
- `GET /api/history?n=10`
- `POST /api/session/start`
- `POST /api/session/stop`
- `GET /api/training-plan`
- `POST /api/profile/account`
- `POST /api/profile/password`
- `POST /api/profile/verify`

Legacy aliases still available:
- `/data`
- `/patient`
- `/history`

## Core Corrections Made

- Fixed shared patient reference mismatch between web and sensor thread.
- Fixed invalid `ml/model_interface.py` implementation (ML mode was broken).
- Added query validation for `/history` to prevent server errors on bad input.
- Made `pyserial` optional in simulation mode.
- Added per-user session summaries/history and per-user log folders.

## Per-User Logs

Session and ML CSVs are now written into user-specific folders:

- `logs/user_<USER_ID>/PAT_U<USER_ID>_sessions.csv`
- `logs/user_<USER_ID>/PAT_U<USER_ID>_ml_training.csv`
- `logs/user_<USER_ID>/events.log`
