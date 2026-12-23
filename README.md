# A Little Better
Needs Python 3.10+.

    python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env
    uvicorn main:app --env-file .env

Open http://127.0.0.1:8000.

SQLite backup: copy `better.db`.

## Frontend
The built app is in `static/`. To change it (Node 22+):

    cd frontend && npm install && npm run dev     # backend running on port 8000
    npm run build                                 # writes to ../static

Theme: `frontend/src/theme.css`. React Bits sources: `frontend/src/bits/`.

## Sign-in and upgrading
Stop the app and back up your database first. Run `pip install -r requirements.txt`. Merge the new keys from `.env.example` into `.env`, and set OWNER_EMAIL **before your first sign-in**.

Google Cloud Console (https://console.cloud.google.com):
1. Create a project, then open Google Auth Platform and set up branding (app name, support email, External audience).
2. While in Testing, add your email under Audience, Test users.
3. Under Clients, create a Web application client with the redirect URI `http://localhost:8000/auth/callback`.
4. Copy the client ID and secret into `.env`.

Start with `uvicorn main:app --env-file .env` and open http://localhost:8000 (not 127.0.0.1: it must match APP_URL).
Migrations run at startup. For production use HTTPS, set APP_URL to it, and add its `/auth/callback` to Google.

## MySQL (recommended)
1. Install MySQL 8 (https://dev.mysql.com/downloads/).
2. In `mysql` as the admin user, with your own password:

       CREATE DATABASE better CHARACTER SET utf8mb4;
       CREATE USER 'better'@'localhost' IDENTIFIED BY 'change-me';
       GRANT ALL PRIVILEGES ON better.* TO 'better'@'localhost';

3. Set `DATABASE_URL=mysql+pymysql://better:change-me@localhost:3306/better?charset=utf8mb4` in `.env`.
4. Existing data: with the app stopped, run `python move_data.py better.db` **before first starting on MySQL**.
5. Back up with `mysqldump --no-tablespaces -u better -p better > backup.sql`.

PostgreSQL also works: use a `postgresql+psycopg://` URL.
