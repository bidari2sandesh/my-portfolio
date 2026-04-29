from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from django.conf import settings

from face_delivery.exceptions import (
    FaceNotFoundError,
    MultipleFacesFoundError,
    RecognitionBackendUnavailable,
)


@dataclass
class FaceDetectionResult:
    embedding: list[float]
    score: float
    location: dict


class OpenCVFaceRecognitionBackend:
    def __init__(self):
        try:
            import cv2  # type: ignore
            import numpy  # type: ignore
        except ImportError as exc:
            raise RecognitionBackendUnavailable(
                "OpenCV face delivery dependencies are not installed. Install "
                "`numpy` and `opencv-contrib-python-headless`."
            ) from exc

        self.cv2 = cv2
        self.numpy = numpy
        self.detector_path = self._resolve_setting_path(
            "FACE_DELIVERY_DETECTION_MODEL",
            Path(settings.BASE_DIR) / "face_delivery" / "assets" / "models" / "face_detection_yunet_2023mar.onnx",
        )
        self.recognizer_path = self._resolve_setting_path(
            "FACE_DELIVERY_RECOGNITION_MODEL",
            Path(settings.BASE_DIR) / "face_delivery" / "assets" / "models" / "face_recognition_sface_2021dec.onnx",
        )
        if not self.detector_path.exists():
            raise RecognitionBackendUnavailable(
                f"Face detection model not found at {self.detector_path}."
            )
        if not self.recognizer_path.exists():
            raise RecognitionBackendUnavailable(
                f"Face recognition model not found at {self.recognizer_path}."
            )

    @staticmethod
    def _resolve_setting_path(setting_name, default_path):
        configured = getattr(settings, setting_name, default_path)
        return Path(configured)

    def _create_detector(self):
        score_threshold = float(getattr(settings, "FACE_DELIVERY_DETECTION_SCORE", 0.85))
        nms_threshold = float(getattr(settings, "FACE_DELIVERY_NMS_THRESHOLD", 0.3))
        top_k = int(getattr(settings, "FACE_DELIVERY_TOP_K", 5000))
        return self.cv2.FaceDetectorYN.create(
            str(self.detector_path),
            "",
            (320, 320),
            score_threshold,
            nms_threshold,
            top_k,
        )

    def _create_recognizer(self):
        return self.cv2.FaceRecognizerSF.create(str(self.recognizer_path), "")

    def extract_faces(self, image_path, require_single=False):
        image = self.cv2.imread(str(image_path))
        if image is None:
            raise FaceNotFoundError("The uploaded image could not be read.")

        height, width = image.shape[:2]
        detector = self._create_detector()
        detector.setInputSize((width, height))
        _, faces = detector.detect(image)
        if faces is None or len(faces) == 0:
            raise FaceNotFoundError("No clear face was found in the image.")
        if require_single and len(faces) != 1:
            raise MultipleFacesFoundError(
                "Please upload or scan a clear image with only one face."
            )

        recognizer = self._create_recognizer()
        results = []
        for face_index, row in enumerate(faces):
            aligned = recognizer.alignCrop(image, row)
            embedding = recognizer.feature(aligned).flatten().astype(float).tolist()
            location = {
                "index": face_index,
                "x": float(row[0]),
                "y": float(row[1]),
                "width": float(row[2]),
                "height": float(row[3]),
                "score": float(row[14]),
                "landmarks": [
                    {"x": float(row[4]), "y": float(row[5])},
                    {"x": float(row[6]), "y": float(row[7])},
                    {"x": float(row[8]), "y": float(row[9])},
                    {"x": float(row[10]), "y": float(row[11])},
                    {"x": float(row[12]), "y": float(row[13])},
                ],
            }
            results.append(
                FaceDetectionResult(
                    embedding=embedding,
                    score=float(row[14]),
                    location=location,
                )
            )
        return results

    def compare_embeddings(self, first_embedding, second_embedding):
        first = self.numpy.array(first_embedding, dtype=self.numpy.float32).reshape(1, -1)
        second = self.numpy.array(second_embedding, dtype=self.numpy.float32).reshape(1, -1)
        recognizer = self._create_recognizer()
        return float(
            recognizer.match(
                first,
                second,
                self.cv2.FaceRecognizerSF_FR_COSINE,
            )
        )


@lru_cache(maxsize=1)
def get_face_backend():
    backend_path = getattr(settings, "FACE_DELIVERY_BACKEND", "opencv")
    if backend_path != "opencv":
        raise RecognitionBackendUnavailable(
            "Only the OpenCV backend is configured in this project."
        )
    return OpenCVFaceRecognitionBackend()
