from celery import Task
from workers.celery_app import celery_app


class BaseTask(Task):
    autoretry_for = (Exception,)
    max_retries = 3
    retry_backoff = True
    retry_backoff_max = 300
    retry_jitter = True


@celery_app.task(bind=True, base=BaseTask)
def analyze_document(self, document_id: str):
    """Analyze document type (digital, scanned, handwritten)"""
    try:
        return {"status": "completed", "document_id": document_id}
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(bind=True, base=BaseTask)
def process_ocr(self, document_id: str):
    """Extract text from scanned documents"""
    try:
        return {"status": "completed", "document_id": document_id}
    except Exception as exc:
        raise self.retry(exc=exc)


@celery_app.task(bind=True, base=BaseTask)
def export_document(self, document_id: str):
    """Generate final PDF with all edits applied"""
    try:
        return {"status": "completed", "document_id": document_id}
    except Exception as exc:
        raise self.retry(exc=exc)
