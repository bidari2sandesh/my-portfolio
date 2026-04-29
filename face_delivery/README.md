# AI Face Delivery

This app adds event-based face recognition photo delivery to the existing Django project, including both the admin processing workspace and the public client portal.

## What It Includes

- Admin-side event photo upload and processing
- Public client account signup, login, profile, and password reset
- Registered client face profiles for one-click event matching
- Authenticated client event access and private matched galleries
- Face embedding storage per detected face
- Secure token-based client gallery access
- Selfie upload and camera capture search flow
- Matched-photo gallery with secure inline preview and client-only download
- Download history and upload/search audit records
- Django admin integration for operations visibility

## Current Integration

- Event model: `studio.Booking`
- User model: `studio.User`
- App: `face_delivery`
- URL prefix:
  - dashboard: `/dashboard/ai-delivery/`
  - client portal: `/client/...`
  - public gallery: `/client-gallery/<token>/`

## Setup

1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Ensure the OpenCV model files exist:

- `face_delivery/assets/models/face_detection_yunet_2023mar.onnx`
- `face_delivery/assets/models/face_recognition_sface_2021dec.onnx`

3. Apply migrations:

```bash
python manage.py migrate
```

4. Optional: seed demo permissions/data:

```bash
python manage.py seed_demo
python manage.py seed_payment_demo
```

5. Start background processing mode:

- `FACE_DELIVERY_TASK_MODE = "inline"` for local/dev
- `FACE_DELIVERY_TASK_MODE = "thread"` for lightweight async processing without Celery

If you later add Celery, keep the enqueue boundary in `face_delivery/services/queue.py` and replace `dispatch_job()` with your task delay/apply_async call.

6. Development password reset emails:

- Password reset emails are currently sent to the console via Django's console email backend.
- For production, replace the email backend settings with your SMTP or transactional email provider.

## Relevant Settings

These settings are already wired in `sandesh_bidari/settings/base.py`:

- `FACE_DELIVERY_BACKEND`
- `FACE_DELIVERY_TASK_MODE`
- `FACE_DELIVERY_SIMILARITY_THRESHOLD`
- `FACE_DELIVERY_DETECTION_SCORE`
- `FACE_DELIVERY_NMS_THRESHOLD`
- `FACE_DELIVERY_TOP_K`
- `FACE_DELIVERY_MAX_UPLOAD_BYTES`
- `FACE_DELIVERY_DETECTION_MODEL`
- `FACE_DELIVERY_RECOGNITION_MODEL`

## Admin Workflow

1. Open `AI Photo Delivery` from the dashboard sidebar.
2. Choose an event.
3. Upload one or more event images.
4. The system extracts faces and stores embeddings per event photo.
5. Share the generated client gallery link for that event.

## Client Portal Workflow

1. Client creates an account at `/client/signup/`.
2. Client logs in at `/client/login/`.
3. The client can register a face at `/client/face/`.
4. Event access appears automatically when the booking email matches the client account email.
5. The client can also claim access with:
   - a booking ID
   - a generated access code
   - an invitation token
6. Inside `/client/events/<event_id>/`, the client can:
   - use the registered face
   - upload a new selfie
   - use the camera for a fresh scan
7. Matched photos are shown only for that authorized event and account search.

## Guest Link Workflow

1. Open the client gallery link.
2. Upload a selfie or capture one with the camera.
3. The system validates that exactly one face is present.
4. Matching is limited to the selected event only.
5. Public links can preview watermarked matches only.
6. Logged-in clients can download single images or the selected matched set as a ZIP from their authorized event portal.

## Operations

Reprocess pending or failed jobs:

```bash
python manage.py process_face_delivery_pending
```

## Notes

- The public client portal reuses the shared `studio.User` auth model and marks client accounts with `account_type="client"`.
- The original guest token workflow still works alongside the authenticated client portal.
- The app is database-agnostic and works with PostgreSQL even though this local repo is currently configured with SQLite for development.
- Duplicate event photo uploads are skipped per event using a checksum match.
