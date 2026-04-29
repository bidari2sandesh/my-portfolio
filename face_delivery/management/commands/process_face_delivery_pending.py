from django.core.management.base import BaseCommand
from django.db.models import Count, Q

from face_delivery.models import ClientFaceSearch, EventPhoto
from face_delivery.services.processing import process_client_face_search, process_event_photo


class Command(BaseCommand):
    help = "Process queued uploads/searches and repair photos marked completed without face embeddings."

    def add_arguments(self, parser):
        parser.add_argument(
            "--event-id",
            type=int,
            help="Limit processing to a single event id.",
        )

    def handle(self, *args, **kwargs):
        event_id = kwargs.get("event_id")
        photo_queryset = EventPhoto.objects.annotate(embedding_count=Count("face_embeddings")).filter(
            Q(processed_status__in=["pending", "queued", "failed"])
            | Q(processed_status="completed", embedding_count=0)
        )
        search_queryset = ClientFaceSearch.objects.filter(processed_status__in=["pending", "processing"])
        if event_id:
            photo_queryset = photo_queryset.filter(event_id=event_id)
            search_queryset = search_queryset.filter(event_id=event_id)

        photo_ids = list(
            photo_queryset.order_by("created_at", "id").values_list("id", flat=True)
        )
        search_ids = list(
            search_queryset.order_by("created_at", "id").values_list("id", flat=True)
        )

        for photo_id in photo_ids:
            process_event_photo(photo_id)
        for search_id in search_ids:
            process_client_face_search(search_id)

        self.stdout.write(
            self.style.SUCCESS(
                f"Processed {len(photo_ids)} photo(s) and {len(search_ids)} search(es)."
            )
        )
