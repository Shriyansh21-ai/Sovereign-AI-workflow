from .process import Process
from .case import Case
from .resource import Resource
from .task import Task
from .audit_log import AuditLog
from .genai_task_log import GenAITaskLog  # ADD THIS if exists
# Register DocumentChunk on the shared metadata so the baseline migration's
# idempotent create_all provisions `document_chunks` on a fresh (migration-only)
# database. Without this import the model was never registered at migration
# time, so RAG/ingest would hit a missing table on a clean deploy. Additive and
# idempotent: existing databases already have the table (create_all is a no-op).
from .document_chunk import DocumentChunk