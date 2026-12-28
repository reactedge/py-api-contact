from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

from contactus.model.contact.submission.attempts import SubmissionAttempts
from contactus.model.contact.submission.enquiry import Enquiry


def test_concurrent_claim_and_expiry(tmp_path) -> None:
    now_seconds = 1000
    attempts = SubmissionAttempts(tmp_path / "claims.sqlite", lambda: now_seconds)
    attempts.initialise()
    enquiry = Enquiry("a.test", "", "Test", "test@example.org", "Hello")
    with ThreadPoolExecutor(max_workers=6) as pool:
        claim_results = list(
            pool.map(lambda token_index: attempts.claim(enquiry, str(token_index)), range(6))
        )
    assert claim_results.count(True) == 1
    claimed_token = str(claim_results.index(True))
    assert attempts.has_token(claimed_token)
    assert not attempts.claim(replace(enquiry, message="Different"), claimed_token)
    assert attempts.claim(replace(enquiry, origin="b.test"), "other")
    now_seconds += 899
    assert not attempts.claim(enquiry, "new-token")
    now_seconds += 1
    assert attempts.claim(enquiry, "new-token")
    assert not attempts.has_token(claimed_token)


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
    legacy_enquiry_json = '["school.test","","Élodie","e@example.org","Bonjour 👋"]'
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "INSERT INTO submission_attempts VALUES(?,?,?)",
            (sha256(legacy_enquiry_json.encode()).hexdigest(), "previous", 101000),
        )
    assert not attempts.claim(
        Enquiry("school.test", "", "Élodie", "e@example.org", "Bonjour 👋"), "new"
    )
