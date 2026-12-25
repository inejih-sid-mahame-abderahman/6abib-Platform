# Naje7 — ناجح

منصة موريتانية رقمية للتحضير للمسابقات الوطنية عبر اختبارات QCM ومحاكاة الامتحانات.

---

## Features

- **Public homepage** with competitions preview, mission, testimonials, FAQ, resources.
- **Public concours pages** (`/c/<slug>/`) — no login required, contact via WhatsApp.
- **Paid resources** (`/paidressoure/`) — a single select form, JS-driven info preview, WhatsApp checkout.
- **Student dashboard** — progress, stats, daily goal, referral credit.
- **QCM engine** — difficulty tiers (easy → medium → hard), timer, flagging, feedback, per-tier breakdown.
- **AI helper** — guided preparation sessions.
- **Referral system** — codes, credit balance, reward redemption, admin approval.
- **Custom admin panel** (`/manage/`) — users, concours, questions, resources, payments, paid-resource sales, statistics.
- **Bilingual UI** — AR / FR / EN with RTL support.
- **Dark mode** on public pages.

---

## Tech Stack

- **Backend**: Django 5.x
- **Database**: SQLite (dev) / PostgreSQL (prod)
- **Frontend**: TailwindCSS (CDN) + vanilla JS
- **Media**: Cloudinary (via `core/cloudinary_config.py`)
- **Fonts**: IBM Plex Sans Arabic + Material Symbols

---

## Project Structure

```
naje7/
├── core/
│   ├── models.py            # User, Concours, Question, QcmAttempt, Payment, Referral, PaidResourcePayment, StandaloneResource ...
│   ├── views.py             # Public + student + admin views
│   ├── urls.py              # All routes under /core/
│   ├── forms.py
│   ├── cloudinary_config.py
│   ├── admin_urls.py        # (if separated) /manage/ routes
│   ├── templates/
│   │   ├── core/            # public + student pages
│   │   └── admin/           # admin panel pages
│   └── static/
├── naje7/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
├── manage.py
├── requirements.txt
├── .env.example
└── README.md
```

---

## Setup (local)

```bash
# 1. Clone
git clone https://github.com/<your-user>/naje7.git
cd naje7

# 2. Virtualenv
python -m venv .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate

# 3. Install
pip install -r requirements.txt

# 4. Env
cp .env.example .env
# edit .env

# 5. Migrate
python manage.py makemigrations
python manage.py migrate

# 6. Superuser
python manage.py createsuperuser

# 7. Run
python manage.py runserver
```

Open http://127.0.0.1:8000/

---

## Environment Variables

See `.env.example`.

```env
DJANGO_SECRET_KEY=change-me
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost

CLOUDINARY_CLOUD_NAME=your_cloud
CLOUDINARY_API_KEY=your_key
CLOUDINARY_API_SECRET=your_secret

WHATSAPP_NUMBER=22231708835
```

---

## Main URLs

| URL | Purpose |
|---|---|
| `/` | Public homepage |
| `/c/<slug>/` | Public concours detail |
| `/paidressoure/` | Paid resources (public, no login) |
| `/explore/` | Browse all concours |
| `/dashboard/` | Student dashboard |
| `/qcm/` | QCM engine |
| `/referrals/` | Referral dashboard |
| `/manage/` | Admin panel |

---

## Payments

Manual / WhatsApp-based:

1. User selects a concours or resource.
2. UI shows the 4 payment channels: **Bankily, Masrivi, BIM, Sedad**.
3. User transfers to the shown account number.
4. User sends the receipt on WhatsApp.
5. Admin approves in `/manage/payments/` → access is granted.
6. Paid resources have their own separate register (`/manage/paid-resources/`).

---

## Deployment Notes

- Set `DJANGO_DEBUG=False`.
- Use PostgreSQL.
- Configure `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS`.
- Serve static with `whitenoise` or a CDN.
- Put behind Nginx / Caddy with HTTPS.
- Run with `gunicorn` + `systemd` or Docker.

---

## License

Proprietary — © 2026 Naje7. All rights reserved.
