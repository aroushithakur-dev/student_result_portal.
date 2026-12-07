# Student Result Portal

A small Flask website with:
- Student login using roll number + password
- Profile showing student name, father's name, mother's name, roll number and optional photo
- Admin login to upload one combined results PDF and add student records
- Each student's **Check result** button returns only the PDF page number assigned to that student

## Run on your computer
1. Install Python 3.11 or newer from https://www.python.org/downloads/.
2. Open a terminal/command prompt in this folder.
3. Run `pip install -r requirements.txt`.
4. Run `python app.py`.
5. Open `http://127.0.0.1:5000` in your browser.

## Admin access
Open `/admin`. Set environment variables before running/deploying:
- `ADMIN_USER` — admin username
- `ADMIN_PASSWORD` — a strong admin password
- `SECRET_KEY` — a long random secret

Defaults are `admin` and `change-me-now` for local testing only. Change them before any public deployment.

## Add results
1. Sign in at `/admin`.
2. Upload the combined PDF once.
3. Add each student with their roll number, password, names, optional photo, and **1-based PDF page number** where their result appears.
4. Students log in at `/` and press **Check result**. The app extracts and returns only their assigned page, not the full PDF.

## Important deployment note
This starter stores its database and uploaded files on the server's local disk. Some free hosting services erase local files or replace them when the app restarts/redeploys. For a reliable public portal, use persistent storage for the database, photos and PDF, or a host that explicitly supports persistent disks. Do not publish real student personal data until the site is deployed with HTTPS, strong passwords, protected admin access, backups, and appropriate consent/permissions. The app is a starter and has not been security-audited.
