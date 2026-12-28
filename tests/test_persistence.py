from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from contactus.model.contact.submission.attempts import SubmissionAttempts
from contactus.model.contact.submission.enquiry import Enquiry


def test_concurrent_claim_and_expiry(tmp_path) -> None:
    now = 1000
    db = SubmissionAttempts(tmp_path / "claims.sqlite", lambda: now)
    db.initialise()
    data = Enquiry("a.test", "", "Test", "test@example.org", "Hello")
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda i: db.claim(data, str(i)), range(6)))
    assert results.count(True) == 1
    token = str(results.index(True))
    assert db.has_token(token)
    assert not db.claim(replace(data, message="Different"), token)
    assert db.claim(replace(data, origin="b.test"), "other")
    now += 899
    assert not db.claim(data, "new-token")
    now += 1
    assert db.claim(data, "new-token")
    assert not db.has_token(token)


def test_storage_failure_is_controlled(client, settings, payload, providers) -> None:
    settings.contact_submissions_db.unlink()
    response = client.post("/contact/send/message", json=payload)
    assert response.status_code == 500
    assert response.json() == {"error": "Unable to process request"}
    assert not providers.emails


def test_legacy_sqlite_hash(tmp_path) -> None:
    import sqlite3
    from contextlib import closing
    from hashlib import sha256

    path = tmp_path / "old.sqlite"
    attempts = SubmissionAttempts(path, lambda: 100)
    attempts.initialise()
    # JSON.stringify([origin, category, name, email, message]) in the Node service.
    legacy = '["school.test","","Élodie","e@example.org","Bonjour 👋"]'
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "INSERT INTO submission_attempts VALUES(?,?,?)",
            (sha256(legacy.encode()).hexdigest(), "previous", 101000),
        )
    assert not attempts.claim(
        Enquiry("school.test", "", "Élodie", "e@example.org", "Bonjour 👋"), "new"
    )
