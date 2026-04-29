import threading

from django.conf import settings
from django.utils.module_loading import import_string


def dispatch_job(func, *args, **kwargs):
    mode = str(getattr(settings, "FACE_DELIVERY_TASK_MODE", "inline")).lower()
    if mode == "thread":
        thread = threading.Thread(target=func, args=args, kwargs=kwargs, daemon=True)
        thread.start()
        return
    if mode == "celery":
        dispatcher_path = str(getattr(settings, "FACE_DELIVERY_CELERY_DISPATCHER", "")).strip()
        if not dispatcher_path:
            raise RuntimeError(
                "FACE_DELIVERY_CELERY_DISPATCHER must be configured when FACE_DELIVERY_TASK_MODE is 'celery'."
            )
        dispatcher = import_string(dispatcher_path)
        dispatcher(func, *args, **kwargs)
        return
    func(*args, **kwargs)
