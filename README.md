# Eternal Vows Studio - Wedding Photography Business System

Production-style Django app for a luxury wedding photography, videography, and editing brand.

Internal Django project package: `sandesh_bidari`

## Features
- Public website pages: Home, About, Services, Portfolio, Films, Packages, Booking, Testimonials, Contact, Login.
- Admin/staff authentication with protected routes.
- Role-based access control (Super Admin, Admin, Editor, Staff, Viewer).
- Premium dashboard with sidebar/topbar, stats, tables, and forms.
- Full CRUD for bookings, inquiries, gallery, videos, services, packages, testimonials, content blocks, media, staff, roles, and settings.
- Website content and branding controls (hero text, SEO, colors, contact, footer, social links).
- Secure media delivery for protected photos and internal assets through Django views instead of direct media exposure.
- Animated cinematic dark-gold theme backgrounds (canvas particles + gradient layers).
- Demo seed data and default credentials.
- Split settings with `.env` support and PostgreSQL-ready database configuration.

## Quick Start
1. Activate venv and install dependencies:
   - `pip install -r requirements.txt`
2. Optional: copy `.env.example` to `.env` and adjust the environment values.
3. Run migrations:
   - `python manage.py migrate`
4. Reset and seed premium demo data:
   - `python manage.py seed_demo`
5. Start server:
   - `python manage.py runserver`

## Settings Profiles
- `DJANGO_ENV=development` loads `sandesh_bidari.settings.development`
- `DJANGO_ENV=production` loads `sandesh_bidari.settings.production`
- `DATABASE_URL` uses PostgreSQL when provided and falls back to SQLite when blank

## Demo Credentials
- Demo Admin Username: `demoadmin`
- Demo Admin Password: `AdminDemo!2026`
- Demo Staff Username: `photolead01`
- Demo Staff Password: `StaffDemo!2026`
- Client Login URL: `/client/login/`
- Demo Client Username: `client001`
- Demo Client Email: `client001@everafter-demo.test`
- Demo Client Password: `ClientDemo!2026`
- Full credential export: `media/demo_seed/exports/demo_credentials.csv`
- Preserved superusers keep their existing passwords if one already existed before seeding.

## Project Structure
- `sandesh_bidari/settings/` - split Django settings profiles.
- `core/` - shared env, permission, form, and file-delivery helpers.
- `studio/models.py` - all business models and RBAC role model.
- `studio/views.py` - public and dashboard logic.
- `studio/forms.py` - form layer.
- `studio/permissions.py` - module-based permission decorator.
- `studio/management/commands/seed_demo.py` - premium reset-and-seed command.
- `studio/premium_demo_seed.py` - premium wedding dataset generator, media builder, and export writer.
- `templates/` - public and dashboard templates.
- `static/css` and `static/js` - luxury theme and animations.
