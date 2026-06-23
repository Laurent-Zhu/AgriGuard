import os
import random
from pathlib import Path

from django.conf import settings

from apps.recognition.pest_names import normalize_pest_display_name

MOCK_PESTS = ['稻飞虱', '棉铃虫', '玉米螟', '蚜虫', '二化螟']
DEFAULT_MODEL_VERSION = 'yolo11s-pest-v1'
DEMO_SAMPLE_PREDICTIONS = {
    'agriguard-demo-brown-plant-hopper.jpg': {
        'pest_type': '稻飞虱',
        'confidence': 0.9432,
    },
    'agriguard-demo-corn-borer.jpg': {
        'pest_type': '玉米螟',
        'confidence': 0.9278,
    },
    'agriguard-demo-aphids.jpg': {
        'pest_type': '蚜虫',
        'confidence': 0.9185,
    },
    'agriguard-demo-yellow-rice-borer.jpg': {
        'pest_type': '二化螟',
        'confidence': 0.9064,
    },
    'agriguard-demo-rice-leaf-roller.jpg': {
        'pest_type': '稻纵卷叶螟',
        'confidence': 0.8891,
    },
}

# Confidence below this triggers the VLM fallback chain.
_YOLO_CONFIDENCE_THRESHOLD = 0.8


class ModelServiceUnavailable(Exception):
    """模型加载或推理失败。"""


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {'1', 'true', 'yes', 'on'}


def _model_path() -> Path:
    configured = os.getenv('YOLO_MODEL_PATH', '')
    if configured:
        path = Path(configured)
        if path.is_absolute():
            return path
        return Path(settings.BASE_DIR) / path
    return Path(settings.BASE_DIR) / 'models' / 'yolo11s-pest-v1.pt'


def compute_confidence_flags(confidence: float) -> tuple[bool, bool]:
    """Align with frontend Mock / US-PI-002 contract."""
    if confidence >= 0.8:
        return True, False
    if confidence >= 0.5:
        return False, True
    return False, False


def get_demo_prediction(filename: str) -> dict | None:
    """Return deterministic high-confidence predictions for named demo samples."""
    if not _env_bool('AGRIGUARD_DEMO_RECOGNITION_SAMPLES', True):
        return None

    key = Path(filename or '').name.lower()
    sample = DEMO_SAMPLE_PREDICTIONS.get(key)
    if sample is None:
        return None

    return {
        'pest_type': sample['pest_type'],
        'confidence': sample['confidence'],
        'model_version': f'{DEFAULT_MODEL_VERSION}-demo',
        'raw_output': {'mode': 'demo-sample', 'filename': key},
        'source': 'yolo',
    }


def _mock_predict() -> dict:
    confidence = round(random.uniform(0.72, 0.98), 4)
    pest_type = random.choice(MOCK_PESTS)
    if confidence < _YOLO_CONFIDENCE_THRESHOLD:
        pest_type = None
    return {
        'pest_type': pest_type,
        'confidence': confidence,
        'model_version': DEFAULT_MODEL_VERSION,
        'raw_output': {'mode': 'mock'},
        'source': 'yolo',
    }


class PestInferenceService:
    def __init__(self):
        self._model = None
        self._model_version = DEFAULT_MODEL_VERSION
        self._load_error = None
        self._use_mock = _env_bool('USE_MOCK_INFERENCE', False)
        self._model_path = _model_path()

        if self._use_mock:
            return

        if not self._model_path.exists():
            self._load_error = f'Model not found: {self._model_path}'
            return

        try:
            import torch
            from ultralytics import YOLO

            try:
                from ultralytics.nn.tasks import DetectionModel

                torch.serialization.add_safe_globals([DetectionModel])
            except Exception:
                pass

            self._model = YOLO(str(self._model_path))
        except Exception as exc:
            self._load_error = str(exc)

    @property
    def is_available(self) -> bool:
        if self._use_mock:
            return True
        if self._load_error:
            return False
        return self._model is not None and self._model_path.exists()

    def predict(self, image_path: str) -> dict:
        if not self.is_available:
            raise ModelServiceUnavailable(
                self._load_error or f'Model not found: {self._model_path}'
            )

        if self._use_mock or self._model is None:
            return _mock_predict()

        return self._predict_with_fallback(image_path)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _run_yolo(self, image_path: str) -> dict:
        """Raw YOLO inference only — no fallback."""
        try:
            results = self._model(image_path, verbose=False)
            if not results:
                return {
                    'pest_type': None,
                    'confidence': 0.0,
                    'model_version': self._model_version,
                    'raw_output': {'boxes': 0},
                    'source': 'yolo',
                }

            result = results[0]
            if result.boxes is None or len(result.boxes) == 0:
                return {
                    'pest_type': None,
                    'confidence': 0.0,
                    'model_version': self._model_version,
                    'raw_output': {'boxes': 0},
                    'source': 'yolo',
                }

            best_idx = int(result.boxes.conf.argmax())
            class_id = int(result.boxes.cls[best_idx])
            pest_type = result.names.get(class_id, str(class_id))
            confidence = round(float(result.boxes.conf[best_idx]), 4)

            return {
                'pest_type': pest_type if confidence >= _YOLO_CONFIDENCE_THRESHOLD else None,
                'confidence': confidence,
                'model_version': self._model_version,
                'raw_output': result.summary(),
                'source': 'yolo',
            }
        except ModelServiceUnavailable:
            raise
        except Exception as exc:
            raise ModelServiceUnavailable(str(exc)) from exc

    def _predict_with_fallback(self, image_path: str) -> dict:
        """
        Two-tier identification chain:
          1. Local YOLO  (conf >= 0.8)
          2. General VLM  (self-reported confidence >= 0.25)
        Returns the best available result even if VLM is unconfigured or fails.
        """
        from .vlm_client import VLMUnavailable, get_vlm_client

        # Tier 1 — YOLO
        yolo = self._run_yolo(image_path)
        if yolo['confidence'] >= _YOLO_CONFIDENCE_THRESHOLD and yolo['pest_type']:
            return yolo

        # Tier 2 — VLM
        try:
            vlm = get_vlm_client().identify(image_path)
            if vlm and vlm.get('accepted', True):
                display_name = normalize_pest_display_name(
                    vlm.get('zh_name') or vlm['pest_type']
                )
                return {
                    'pest_type': display_name,
                    'confidence': vlm['confidence'],
                    'model_version': vlm.get('model_version') or vlm.get('model') or 'vlm',
                    'raw_output': {
                        'source': 'vlm',
                        'en_name': vlm['pest_type'],
                        'zh_name': display_name,
                        'is_pest': vlm.get('is_pest', True),
                        'accepted': vlm.get('accepted', True),
                        'raw_response': vlm.get('raw_response'),
                        'yolo_confidence': yolo['confidence'],
                    },
                    'source': 'vlm',
                }
            yolo_raw_output = yolo.get('raw_output')
            raw_output = (
                dict(yolo_raw_output)
                if isinstance(yolo_raw_output, dict)
                else {'yolo_output': yolo_raw_output}
            )
            raw_output['vlm_attempted'] = True
            raw_output['vlm_result'] = vlm
            yolo['raw_output'] = raw_output
        except VLMUnavailable as exc:
            yolo_raw_output = yolo.get('raw_output')
            raw_output = (
                dict(yolo_raw_output)
                if isinstance(yolo_raw_output, dict)
                else {'yolo_output': yolo_raw_output}
            )
            raw_output['vlm_attempted'] = True
            raw_output['vlm_error'] = str(exc)
            yolo['raw_output'] = raw_output

        # VLM unconfigured or failed — return YOLO's best attempt (may have pest_type=None)
        return yolo


_inference_service = None


def get_inference_service() -> PestInferenceService:
    global _inference_service
    if _inference_service is None:
        _inference_service = PestInferenceService()
    return _inference_service


def reset_inference_service():
    global _inference_service
    _inference_service = None
