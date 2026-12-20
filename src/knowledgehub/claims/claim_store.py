"""Persist new claims alongside immutable trainer seed claims."""
from __future__ import annotations
import os
import sqlite3
from datetime import date, datetime, timezone
from pathlib import Path
from threading import RLock
from uuid import uuid4
from pydantic import BaseModel, Field, field_validator
from knowledgehub.claims.repository import get_claims, get_policies

DB = Path(os.getenv('KNOWLEDGEHUB_CLAIMS_DB', 'data/claims/day37_claims.sqlite'))
DB.parent.mkdir(parents=True, exist_ok=True)
LOCK = RLock()

class NewClaim(BaseModel):
    policy_number: str = Field(min_length=1)
    incident_date: date
    damage_type: str = Field(min_length=1)
    vehicle_type: str = Field(min_length=1)
    severity: str = Field(min_length=1)
    description: str = Field(default='', max_length=4000)

    @field_validator('policy_number', 'damage_type', 'vehicle_type', 'severity')
    @classmethod
    def clean(cls, value):
        value = value.strip()
        if not value:
            raise ValueError('Cannot be blank')
        return value


def connect():
    conn = sqlite3.connect(str(DB), timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute('CREATE TABLE IF NOT EXISTS claims (claim_id TEXT PRIMARY KEY, payload TEXT NOT NULL, created_at TEXT NOT NULL)')
    return conn


def list_claims():
    import json
    seed = [dict(c) for c in get_claims()]
    with LOCK, connect() as conn:
        custom = [json.loads(row['payload']) for row in conn.execute('SELECT payload FROM claims ORDER BY created_at DESC')]
    return seed + custom


def find_claim(claim_id):
    return next((c for c in list_claims() if c.get('claim_id') == claim_id), None)


def create_claim(request: NewClaim):
    import json
    if not any(p.get('policy_number') == request.policy_number for p in get_policies()):
        raise ValueError('Unknown policy number. Register/verify policy first.')
    # UUID-based identifiers avoid collision with seeded CLM-100x records.
    claim = {'claim_id': 'CLM-' + str(uuid4().int % 900000000 + 100000000), **request.model_dump(mode='json')}
    with LOCK, connect() as conn:
        conn.execute('INSERT INTO claims (claim_id,payload,created_at) VALUES (?,?,?)',
                     (claim['claim_id'], json.dumps(claim), datetime.now(timezone.utc).isoformat()))
    return claim
