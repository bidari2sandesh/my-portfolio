from django.conf import settings
from django.db import transaction
from django.utils import timezone

from face_delivery.exceptions import FaceDeliveryError
from face_delivery.models import (
    ClientFaceSearch,
    EventPhoto,
    FaceEmbedding,
    SearchMatch,
)
from face_delivery.services.backend import get_face_backend
from face_delivery.services.queue import dispatch_job


def default_similarity_threshold():
    return float(getattr(settings, "FACE_DELIVERY_SIMILARITY_THRESHOLD", 0.42))


def enqueue_event_photo_processing(photo_ids):
    for photo_id in photo_ids:
        EventPhoto.objects.filter(pk=photo_id).update(processed_status="queued")
        dispatch_job(process_event_photo, photo_id)


def process_event_photo(photo_id):
    photo = EventPhoto.objects.select_related("event").filter(pk=photo_id).first()
    if not photo:
        return

    photo.processed_status = "processing"
    photo.processing_note = ""
    photo.save(update_fields=["processed_status", "processing_note", "updated_at"])

    try:
        backend = get_face_backend()
        faces = backend.extract_faces(photo.original_image.path)
        with transaction.atomic():
            photo.face_embeddings.all().delete()
            for index, face in enumerate(faces):
                FaceEmbedding.objects.create(
                    event=photo.event,
                    photo=photo,
                    face_index=index,
                    detector_score=face.score,
                    similarity_threshold=default_similarity_threshold(),
                    embedding_data=face.embedding,
                    face_location=face.location,
                )
            photo.face_count = len(faces)
            photo.processed_status = "completed"
            photo.processing_note = ""
            photo.processed_at = timezone.now()
            photo.save(
                update_fields=[
                    "face_count",
                    "processed_status",
                    "processing_note",
                    "processed_at",
                    "updated_at",
                ]
            )
    except Exception as exc:  # noqa: BLE001
        photo.face_count = 0
        photo.processed_status = "failed"
        photo.processing_note = str(exc)
        photo.processed_at = timezone.now()
        photo.save(
            update_fields=[
                "face_count",
                "processed_status",
                "processing_note",
                "processed_at",
                "updated_at",
            ]
        )


def enqueue_client_face_search(search_id):
    ClientFaceSearch.objects.filter(pk=search_id).update(processed_status="processing")
    dispatch_job(process_client_face_search, search_id)


def process_client_face_search(search_id):
    search = (
        ClientFaceSearch.objects.select_related("event", "gallery_access", "user")
        .filter(pk=search_id)
        .first()
    )
    if not search:
        return

    try:
        backend = get_face_backend()
        SearchMatch.objects.filter(search=search).delete()
        search.processed_status = "processing"
        search.error_message = ""
        if search.capture_method == "registered" and search.embedding_data and not search.selfie_image:
            search.save(update_fields=["processed_status", "error_message", "updated_at"])
        else:
            detection = backend.extract_faces(search.selfie_image.path, require_single=True)[0]
            search.face_location = detection.location
            search.embedding_data = detection.embedding
            search.save(
                update_fields=[
                    "face_location",
                    "embedding_data",
                    "processed_status",
                    "error_message",
                    "updated_at",
                ]
            )

        embeddings = FaceEmbedding.objects.select_related("photo").filter(
            event=search.event,
            photo__processed_status="completed",
            photo__is_active=True,
        )
        best_by_photo = {}
        for embedding in embeddings:
            score = backend.compare_embeddings(search.embedding_data, embedding.embedding_data)
            threshold = max(search.confidence_threshold, embedding.similarity_threshold)
            if score < threshold:
                continue
            current = best_by_photo.get(embedding.photo_id)
            if not current or score > current["score"]:
                best_by_photo[embedding.photo_id] = {"embedding": embedding, "score": score}

        with transaction.atomic():
            matches = [
                SearchMatch(
                    search=search,
                    photo=data["embedding"].photo,
                    matched_face=data["embedding"],
                    similarity_score=data["score"],
                )
                for data in best_by_photo.values()
            ]
            SearchMatch.objects.bulk_create(matches)
            search.matched_photo_count = len(matches)
            search.processed_status = "completed"
            search.completed_at = timezone.now()
            search.error_message = ""
            search.save(
                update_fields=[
                    "matched_photo_count",
                    "processed_status",
                    "completed_at",
                    "error_message",
                    "updated_at",
                ]
            )
    except FaceDeliveryError as exc:
        search.processed_status = "failed"
        search.error_message = str(exc)
        search.completed_at = timezone.now()
        search.matched_photo_count = 0
        search.save(
            update_fields=[
                "processed_status",
                "error_message",
                "completed_at",
                "matched_photo_count",
                "updated_at",
            ]
        )
    except Exception as exc:  # noqa: BLE001
        search.processed_status = "failed"
        search.error_message = f"Unexpected processing error: {exc}"
        search.completed_at = timezone.now()
        search.matched_photo_count = 0
        search.save(
            update_fields=[
                "processed_status",
                "error_message",
                "completed_at",
                "matched_photo_count",
                "updated_at",
            ]
        )


def retry_event_photo(photo_id):
    EventPhoto.objects.filter(pk=photo_id).update(processed_status="queued", processing_note="")
    dispatch_job(process_event_photo, photo_id)
