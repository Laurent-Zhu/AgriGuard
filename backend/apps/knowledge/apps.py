import logging

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class KnowledgeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.knowledge'

    def ready(self):
        # Pre-warm FAISS retriever and LLM client so the first HTTP request
        # doesn't pay the model-loading cost (~5-10s for sentence-transformers).
        import os
        import threading

        # StatReloader runs ready() in both the watcher process and the server
        # subprocess. RUN_MAIN is only set in the actual server child, so we
        # skip warm-up in the watcher to avoid double-init and the file-write
        # loop that kills the reloader on Windows.
        if not os.environ.get('RUN_MAIN'):
            return

        def _warm_up():
            # Load YOLO/torch first so shm.dll is resident before
            # sentence-transformers also tries to claim virtual memory.
            try:
                from apps.recognition.services.inference import get_inference_service
                svc = get_inference_service()
                logger.warning(
                    'Inference service warm-up done. mock=%s error=%s',
                    svc._use_mock, svc._load_error or 'none',
                )
            except Exception as exc:
                logger.warning('Inference service warm-up failed: %s', exc)

            try:
                from apps.knowledge.services.faiss_retriever import get_faiss_retriever
                from apps.knowledge.services.llm_client import get_llm_client
                r = get_faiss_retriever()
                get_llm_client()
                status = 'available' if r.is_available else f'unavailable ({r._load_error})'
                logger.warning('Knowledge service warm-up done. FAISS: %s', status)
            except Exception as exc:
                logger.warning('Knowledge service warm-up failed: %s', exc)

        threading.Thread(target=_warm_up, daemon=True).start()
