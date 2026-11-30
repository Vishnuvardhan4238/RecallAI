from uuid import UUID

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.models import Conversation, Document, Message, Workspace

DEFAULT_WORKSPACE_ID = UUID("00000000-0000-0000-0000-000000000001")


def ensure_workspace(session: Session) -> Workspace:
    workspace = session.get(Workspace, DEFAULT_WORKSPACE_ID)
    if workspace is None:
        workspace = Workspace(id=DEFAULT_WORKSPACE_ID, name="RecallAI")
        session.add(workspace)
        session.flush()
    return workspace


def documents(session: Session, workspace_id: UUID) -> list[Document]:
    return list(session.scalars(select(Document).where(Document.workspace_id == workspace_id).order_by(Document.created_at.desc(), Document.id)))


def document(session: Session, workspace_id: UUID, record_id: UUID) -> Document | None:
    return session.scalar(select(Document).where(Document.id == record_id, Document.workspace_id == workspace_id))


def create_document(session: Session, workspace_id: UUID, **metadata) -> Document:
    record = Document(workspace_id=workspace_id, **metadata)
    session.add(record)
    session.flush()
    return record


def update_document(session: Session, record: Document, **changes) -> Document:
    for name, value in changes.items():
        setattr(record, name, value)
    session.flush()
    return record


def delete_document(session: Session, record: Document) -> None:
    session.delete(record)


def conversations(session: Session, workspace_id: UUID) -> list[Conversation]:
    return list(session.scalars(select(Conversation).where(Conversation.workspace_id == workspace_id).order_by(Conversation.updated_at.desc(), Conversation.id)))


def conversation(session: Session, workspace_id: UUID, record_id: UUID) -> Conversation | None:
    return session.scalar(select(Conversation).where(Conversation.id == record_id, Conversation.workspace_id == workspace_id))


def create_conversation(session: Session, workspace_id: UUID, title: str, project_id=None) -> Conversation:
    record = Conversation(workspace_id=workspace_id, title=title, project_id=project_id)
    session.add(record)
    session.flush()
    return record


def rename_conversation(session: Session, record: Conversation, title: str) -> Conversation:
    record.title = title
    session.flush()
    return record


def delete_conversation(session: Session, record: Conversation) -> None:
    session.delete(record)


def messages(session: Session, conversation_id: UUID) -> list[Message]:
    return list(session.scalars(select(Message).where(Message.conversation_id == conversation_id).order_by(
        Message.created_at, case((Message.role == "assistant", 1), else_=0), Message.id)))


def create_message(session: Session, conversation_id: UUID, role: str, content: str) -> Message:
    record = Message(conversation_id=conversation_id, role=role, content=content)
    session.add(record)
    session.flush()
    return record


def message(session: Session, conversation_id: UUID, message_id: UUID) -> Message | None:
    return session.scalar(select(Message).where(Message.id == message_id, Message.conversation_id == conversation_id))


def delete_message(session: Session, record: Message) -> None:
    session.delete(record)
