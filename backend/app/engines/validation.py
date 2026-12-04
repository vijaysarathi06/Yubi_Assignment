import hashlib
import json
from dataclasses import dataclass

from app.core.config import get_settings
from app.core.security import anonymize_customer_id, minimize_pii_in_metadata, sanitize_text
from app.schemas.api import CallIngestRequest


class TranscriptValidationError(ValueError):
    """Raised when an incoming call payload violates validation rules (Invariant 8)."""


@dataclass
class NormalizedCall:
    call_id: str
    agent_id: str
    customer_anon_id: str
    call_timestamp: object
    duration_seconds: float
    transcript: list[dict]
    transcript_hash: str
    metadata: dict


def validate_and_normalize_call(payload: CallIngestRequest) -> NormalizedCall:
    settings = get_settings()

    call_id = sanitize_text(payload.call_id)
    agent_id = sanitize_text(payload.agent_id)
    if not call_id:
        raise TranscriptValidationError("call_id must not be empty.")
    if not agent_id:
        raise TranscriptValidationError("agent_id must not be empty.")

    if not payload.transcript:
        raise TranscriptValidationError("transcript must contain at least one turn.")
    if len(payload.transcript) > settings.MAX_TRANSCRIPT_TURNS:
        raise TranscriptValidationError(
            f"transcript exceeds maximum allowed turns ({settings.MAX_TRANSCRIPT_TURNS})."
        )

    normalized_turns: list[dict] = []
    has_meaningful_text = False
    has_speaker = False

    for idx, turn in enumerate(payload.transcript):
        speaker = sanitize_text(turn.speaker).lower()
        text = sanitize_text(turn.text)
        if not speaker or speaker in {"unknown", "none", "null", "n/a"}:
            raise TranscriptValidationError(
                f"Turn {idx} is missing a valid speaker identifier."
            )
        if not text:
            raise TranscriptValidationError(f"Turn {idx} has empty text after sanitization.")
        if len(text) > settings.MAX_TURN_CHARS:
            raise TranscriptValidationError(
                f"Turn {idx} exceeds maximum character length ({settings.MAX_TURN_CHARS})."
            )

        has_speaker = True
        has_meaningful_text = True
        normalized_turns.append(
            {
                "turn_index": idx,
                "speaker": speaker,
                "text": text,
                "timestamp_offset_sec": turn.timestamp_offset_sec,
            }
        )

    if not (has_speaker and has_meaningful_text):
        raise TranscriptValidationError("Transcript lacks valid speaker-attributed content.")

    transcript_canonical = json.dumps(normalized_turns, sort_keys=True, ensure_ascii=False)
    transcript_hash = hashlib.sha256(transcript_canonical.encode("utf-8")).hexdigest()

    return NormalizedCall(
        call_id=call_id,
        agent_id=agent_id,
        customer_anon_id=anonymize_customer_id(payload.customer_id),
        call_timestamp=payload.timestamp,
        duration_seconds=payload.duration_seconds,
        transcript=normalized_turns,
        transcript_hash=transcript_hash,
        metadata=minimize_pii_in_metadata(payload.metadata),
    )
