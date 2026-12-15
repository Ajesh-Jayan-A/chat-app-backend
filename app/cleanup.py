from datetime import datetime, timedelta

from app.database import SessionLocal
from app.models import Message
from app.drive import delete_file


FILE_RETENTION_DAYS = 14


def cleanup_expired_files():
    db = SessionLocal()

    try:
        cutoff_date = datetime.utcnow() - timedelta(
            days=FILE_RETENTION_DAYS
        )

        expired_messages = db.query(Message).filter(
            Message.file_id.isnot(None),
            Message.created_at < cutoff_date
        ).all()

        deleted_count = 0

        for message in expired_messages:
            try:
                delete_file(message.file_id)

                # Keep the message, but remove expired file metadata
                message.file_id = None
                message.file_name = None
                message.file_size = None
                message.mime_type = None
                message.message_type = "text"

                deleted_count += 1

            except Exception:
                # Don't stop cleanup if one file fails
                continue

        db.commit()

        return deleted_count

    finally:
        db.close()
