import re
import time
import uuid
from datetime import datetime
from sqlalchemy.orm import Session
from app.db.database import DossierDB
from app.models.dossier_schema import DossierCreate, DocState

def generate_dossier_numero(db: Session) -> str:
    """Generate a unique dossier number with format DOS-YYYYMMDD-NNN."""
    date_str = datetime.now().strftime("%Y%m%d")
    prefix = f"DOS-{date_str}-"
    existing = (
        db.query(DossierDB.numero)
        .filter(DossierDB.numero.like(f"{prefix}%"))
        .all()
    )
    max_seq = 0
    pattern = re.compile(rf"^{re.escape(prefix)}(\d+)$")
    for (num,) in existing:
        if not num:
            continue
        m = pattern.match(num.strip())
        if m:
            max_seq = max(max_seq, int(m.group(1)))
    return f"{prefix}{max_seq + 1:03d}"

def create_dossier(db: Session, dossier: DossierCreate):
    dossier_id = str(uuid.uuid4())
    numero = dossier.numero.strip() if dossier.numero and dossier.numero.strip() else generate_dossier_numero(db)
    empty_docs = {
        "carte_grise": {},
        "cin": {},
        "attestation": {},
        "constat": {},
        "facture": {},
        "permis": {},
    }
    db_dossier = DossierDB(
        id=dossier_id,
        numero=numero,
        client=dossier.client.strip(),
        createdAt=int(time.time() * 1000),
        status="brouillon",
        docs=empty_docs,
        report=None
    )
    db.add(db_dossier)
    db.commit()
    db.refresh(db_dossier)
    return db_dossier

def get_dossiers(db: Session):
    return db.query(DossierDB).order_by(DossierDB.createdAt.desc()).all()

def get_dossier(db: Session, dossier_id: str):
    return db.query(DossierDB).filter(DossierDB.id == dossier_id).first()

def update_dossier(db: Session, dossier_id: str, numero: str | None = None, client: str | None = None):
    db_dossier = get_dossier(db, dossier_id)
    if db_dossier:
        if numero is not None and numero.strip():
            db_dossier.numero = numero.strip()
        if client is not None and client.strip():
            db_dossier.client = client.strip()
        db.commit()
        db.refresh(db_dossier)
    return db_dossier

def update_doc_state(db: Session, dossier_id: str, doc_key: str, state: DocState):
    db_dossier = get_dossier(db, dossier_id)
    if db_dossier:
        # copy dict to trigger sqlalchemy json update
        docs = dict(db_dossier.docs)
        docs[doc_key] = state.model_dump(exclude_unset=True)
        db_dossier.docs = docs
        db.commit()
        db.refresh(db_dossier)
    return db_dossier

def update_dossier_report(db: Session, dossier_id: str, report: dict, status: str):
    db_dossier = get_dossier(db, dossier_id)
    if db_dossier:
        db_dossier.report = report
        db_dossier.status = status
        db.commit()
        db.refresh(db_dossier)
    return db_dossier

def update_extracted_overrides(db: Session, dossier_id: str, doc_key: str, fields: dict):
    """Merge user-edited fields into extracted_overrides for the given doc_key."""
    db_dossier = get_dossier(db, dossier_id)
    if db_dossier:
        overrides = dict(db_dossier.extracted_overrides or {})
        overrides[doc_key] = fields
        db_dossier.extracted_overrides = overrides
        db.commit()
        db.refresh(db_dossier)
    return db_dossier

def delete_document(db: Session, dossier_id: str, doc_key: str):
    """Reset a document back to empty state (remove file info)."""
    db_dossier = get_dossier(db, dossier_id)
    if db_dossier:
        docs = dict(db_dossier.docs)
        if doc_key.startswith("photos_degats"):
            docs.pop(doc_key, None)
        else:
            docs[doc_key] = {}
        db_dossier.docs = docs
        # Reset status to en_cours if it was coherent/a_verifier
        if db_dossier.status in ("coherent", "a_verifier"):
            db_dossier.status = "en_cours"
        db.commit()
        db.refresh(db_dossier)
    return db_dossier

def delete_dossier(db: Session, dossier_id: str):
    """Permanently delete a dossier."""
    db_dossier = get_dossier(db, dossier_id)
    if db_dossier:
        db.delete(db_dossier)
        db.commit()
        return True
    return False
