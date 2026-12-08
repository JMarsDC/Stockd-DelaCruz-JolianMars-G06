## Live Deployment
- **Deployment Link:** https://your-app-name.onrender.com
- **Hosting Platform:** Render (Web Service, Python 3, Gunicorn + WhiteNoise)
- **Hosted Database:** Supabase (PostgreSQL via Session Pooler)

## Test Accounts (Demo / Test Passwords Only)
| Role | Username | Password |
| :--- | :--- | :--- |
| Admin | `JM` | `12345` |
| Customer | `Mars` | `Mars12345` |

## Deployment Steps Followed
1. Created a PostgreSQL project on **Supabase** and copied the Session Pooler connection credentials (`DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`).
2. Configured production settings in `stockd/settings.py` using `python-decouple` (`SECRET_KEY`, `DEBUG=False`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`), **WhiteNoise** (`CompressedManifestStaticFilesStorage`), and **Gunicorn**.
3. Added `build.sh` to run `pip install -r requirements.txt`, `python manage.py collectstatic --no-input`, and `python manage.py migrate`.
4. Created a Web Service on **Render** linked to the public GitHub repository's `main` branch with build command `chmod +x build.sh && ./build.sh` and start command `gunicorn stockd.wsgi:application`.
5. Set all secret keys, database credentials, `DEBUG=False`, `ALLOWED_HOSTS`, and `CSRF_TRUSTED_ORIGINS` as environment variables on Render and deployed over HTTPS.
6. Verified custom 404/403 pages, seeded sample storages and items, and verified both role test accounts on the live site.