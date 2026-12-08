"""Retained inputs and source links for a synthesized research answer."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.models.evidence import EvidenceStatus


class SynthesisMode(StrEnum):
    MODEL = "model"
    DETERMINISTIC = "deterministic_evidence"
    LIMITATION = "evidence_limitation"


class EvidencePassage(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    source_id: str
    title: str
    url: HttpUrl
    excerpt: str
    locator: str | None = None


class PacketClaim(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    id: str
    text: str
    status: EvidenceStatus
    passages: tuple[EvidencePassage, ...]
    facet_ids: tuple[str, ...] = ()


class EvidencePacket(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    claims: tuple[PacketClaim, ...] = ()
    limitations: tuple[str, ...] = ()


class ResolvedCitation(EvidencePassage):
    claim_id: str
    number: int = Field(ge=1)


class SynthesisRecord(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: SynthesisMode
    packet: EvidencePacket
    claim_ids: tuple[str, ...] = ()
    citations: tuple[ResolvedCitation, ...] = ()
