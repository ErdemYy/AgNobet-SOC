"""Bilingual (EN/TR) titles and explanations for correlation results.

Wording rules (ADR-006): describe what was *observed* and *related*; never
claim a compromise, a successful login, exfiltration or a block. Every
summary ends with the investigation disclaimer.
"""

from __future__ import annotations

from agnobet_correlator.rules import RuleHit

DETECTOR_NAMES = {
    "port_scan": ("port scanning", "port taraması"),
    "ssh_bruteforce": ("SSH brute force", "SSH kaba kuvvet"),
    "beaconing": ("beacon-like", "beacon benzeri"),
    "dns_tunneling": ("DNS tunneling indicator", "DNS tünelleme göstergesi"),
    "dga": ("DGA-like DNS", "DGA benzeri DNS"),
    "outbound_transfer": ("unusual outbound transfer", "olağandışı dışa aktarım"),
    "threat_intel": ("threat-intelligence", "tehdit istihbaratı"),
}

TITLES: dict[str, tuple[str, str]] = {
    "recon_to_ssh": (
        "Reconnaissance followed by SSH activity ({actor} → {target})",
        "Keşif sonrası SSH etkinliği ({actor} → {target})",
    ),
    "recon_to_suspicious_comm": (
        "Reconnaissance followed by suspicious communication from {actor}",
        "{actor} kaynağında keşif sonrası şüpheli iletişim",
    ),
    "ssh_to_beacon": (
        "SSH activity toward {target}, then beacon-like traffic from it",
        "{target} hedefine SSH etkinliği, ardından bu cihazdan beacon benzeri trafik",
    ),
    "dns_tunnel_to_outbound": (
        "DNS tunneling indicators and unusual outbound communication from {actor}",
        "{actor} kaynağında DNS tünelleme göstergeleri ve olağandışı dış iletişim",
    ),
    "dga_to_beacon": (
        "DGA-like queries and beacon-like connections to a resolved address ({actor})",
        "DGA benzeri sorgular ve çözümlenen adrese beacon benzeri bağlantılar ({actor})",
    ),
    "intel_destination_corroboration": (
        "Suspicious activity toward a listed destination ({destination})",
        "Listelenmiş bir hedefe yönelik şüpheli etkinlik ({destination})",
    ),
    "intel_source_corroboration": (
        "Activity from a listed address ({actor})",
        "Listelenmiş bir adresten etkinlik ({actor})",
    ),
    "repeated_activity": (
        "Repeated {detector_en} activity: {entity}",
        "Tekrarlanan {detector_tr} etkinliği: {entity}",
    ),
}

RELATIONS: dict[str, tuple[str, str]] = {
    "scan_target_match": (
        "{actor} scanned {target} and SSH activity from the same address to that target "
        "followed within {gap}.",
        "{actor} adresi {target} hedefini taradı; {gap} içinde aynı adresten bu hedefe SSH "
        "etkinliği görüldü.",
    ),
    "same_internal_host": (
        "Both signals come from the same internal host {actor} within {gap} in the same capture.",
        "İki sinyal de aynı yakalamada, {gap} içinde aynı iç ağ cihazından ({actor}) geliyor.",
    ),
    "target_becomes_source": (
        "{target} was the target of SSH activity from {actor} and afterwards showed "
        "beacon-like traffic to {destination} (within {gap}).",
        "{target}, {actor} kaynağından SSH etkinliğinin hedefiydi ve ardından {destination} "
        "adresine beacon benzeri trafik gösterdi ({gap} içinde).",
    ),
    "dns_resolution": (
        "{actor} resolved names whose DNS answers contained {destination}, then connected "
        "to it (within {gap}).",
        "{actor}, DNS yanıtlarında {destination} bulunan adları çözümledi ve ardından bu "
        "adrese bağlandı ({gap} içinde).",
    ),
    "intel_destination": (
        "{actor} also contacted {destination}, which threat intelligence lists (reputation "
        "context, not proof; it adds no independent evidence for the same traffic).",
        "{actor} ayrıca tehdit istihbaratının listelediği {destination} hedefiyle iletişim "
        "kurdu (itibar bağlamıdır, kanıt değildir; aynı trafik için bağımsız kanıt eklemez).",
    ),
    "intel_source": (
        "{actor} is listed by threat intelligence and is the acting address of this "
        "behavior (reputation context, not proof).",
        "{actor} tehdit istihbaratında listeleniyor ve bu davranışın kaynağı (itibar "
        "bağlamıdır, kanıt değildir).",
    ),
    "same_entity": (
        "The same {detector_en} pattern for {entity} recurred in a separate window (within {gap}).",
        "{entity} için aynı {detector_tr} örüntüsü ayrı bir pencerede tekrarlandı ({gap} içinde).",
    ),
}

DISCLAIMER = (
    "This is a correlated case for investigation, not a confirmed compromise. AğNöbet took "
    "no containment or blocking action.",
    "Bu, incelenmesi gereken ilişkilendirilmiş bir vakadır; doğrulanmış bir ihlal değildir. "
    "AğNöbet herhangi bir engelleme veya izolasyon işlemi yapmadı.",
)


def _gap(seconds: float, tr: bool) -> str:
    if seconds < 1:
        return "aynı zaman aralığı" if tr else "the same time span"
    minutes = seconds / 60
    if minutes < 1:
        return f"{seconds:.0f} sn" if tr else f"{seconds:.0f} s"
    if minutes < 120:
        return f"{minutes:.0f} dk" if tr else f"{minutes:.0f} min"
    return f"{minutes / 60:.1f} sa" if tr else f"{minutes / 60:.1f} h"


def _params(hit: RuleHit, tr: bool) -> dict[str, str]:
    names = DETECTOR_NAMES.get(hit.params.get("detector", ""), ("activity", "etkinlik"))
    return {
        "actor": "?",
        "target": "?",
        "destination": "?",
        "entity": "?",
        **hit.params,
        "detector_en": names[0],
        "detector_tr": names[1],
        "gap": _gap(hit.gap_seconds, tr),
    }


def title(hit: RuleHit) -> tuple[str, str]:
    en, tr = TITLES.get(
        hit.rule.id, ("Correlated activity ({actor})", "İlişkili etkinlik ({actor})")
    )
    return en.format(**_params(hit, False))[:200], tr.format(**_params(hit, True))[:200]


def explanation(hit: RuleHit) -> tuple[str, str]:
    en, tr = RELATIONS[hit.relation]
    return en.format(**_params(hit, False))[:1000], tr.format(**_params(hit, True))[:1000]


def summary(hits: list[RuleHit]) -> tuple[str, str]:
    """Up to five relation sentences plus the disclaimer."""
    seen: list[tuple[str, str]] = []
    for hit in hits:
        line = explanation(hit)
        if line not in seen:
            seen.append(line)
    en = " ".join(e for e, _ in seen[:5])
    tr = " ".join(t for _, t in seen[:5])
    return f"{en} {DISCLAIMER[0]}"[:4000], f"{tr} {DISCLAIMER[1]}"[:4000]


def extend_summary(en: str, tr: str, hits: list[RuleHit]) -> tuple[str, str]:
    """Add the explanations of newly matched relations (deduplicated, at most five
    relation sentences), keeping the disclaimer last."""
    base_en = en.replace(DISCLAIMER[0], "").strip()
    base_tr = tr.replace(DISCLAIMER[1], "").strip()
    for hit in hits:
        e, t = explanation(hit)
        if e in base_en or base_en.count(". ") >= 8:
            continue
        base_en = f"{base_en} {e}".strip()
        base_tr = f"{base_tr} {t}".strip()
    return f"{base_en} {DISCLAIMER[0]}"[:4000], f"{base_tr} {DISCLAIMER[1]}"[:4000]
