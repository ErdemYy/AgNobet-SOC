"""One work record per threat class: input, output, code, profile, tests and evidence.

    python -m research.coverage.registry            the table as Markdown
    python -m research.coverage.registry <class> <table.json>    assess one anonymous table

The records name code and tests by symbol. A test follows every name, so a renamed function or a
deleted test breaks the build and not just a document.
"""

import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from research.coverage import availability, gateway, identity, names, periodic, volume
from research.coverage import contract as c

HERE = "research/coverage/tests/test_coverage_research.py"
PRODUCT = "deploy/professional-live/live_ids.py"


@dataclass(frozen=True)
class Work:
    threat: str
    title: str
    before: str  # state in the rc.4 matrix; rules and thresholds did not change since
    product: tuple[str, ...]  # rule classes in the Windows engine
    main_system: tuple[str, ...]  # rules that only the Docker profile runs
    research: str
    needs: str
    positive: str
    normal: str
    missing: str
    evidence: str


WORK = (
    Work("dos", "DoS", "partial", ("SingleSourceFlood", "UdpIcmpFlood"), (),
         "availability.assess_dos", "10 sn özet, yanıt sayımı, hizmet sağlığı kaydı",
         "test_dos_volume_and_a_service_in_trouble_agree",
         "test_dos_busy_but_healthy_service_is_no_attack",
         "test_dos_a_reply_share_nobody_could_see_is_null_and_not_zero",
         "LIVE-03: 1 alarm (B14, UNRESOLVED)"),
    Work("ddos", "DDoS", "partial", ("DistributedFlood",), (),
         "availability.assess_ddos", "Hedefin yanında ölçüm, önceki temas, hizmet sağlığı",
         "test_ddos_many_new_sources_and_a_service_in_trouble_agree",
         "test_ddos_a_crowd_of_known_visitors_is_named",
         "test_ddos_one_participant_cannot_judge_the_whole",
         "IoT-23: 3 epizotta 0 sinyal; kayıt tek bir gönderenin yanında alınmış"),
    Work("port_scan", "Port taraması", "supported", ("PortScan",), ("port_scan",),
         "scan_rule.assess_scan", "TCP başlıkları, yanıt yönü; bağlantı denemesi kayıtları",
         "test_scan_both_measures_together_flag_a_wide_and_repeated_probe",
         "test_scan_ordinary_repeats_and_many_ordinary_targets_stay_quiet",
         "test_scan_a_source_without_attempts_is_not_evaluable",
         "CICIDS2017: 3/3 epizot; IoT-23: 6 epizodun 2'si (geliştirme verisi)"),
    Work("auth_abuse", "Kimlik doğrulama suistimali", "partial", ("AuthAbuse",),
         ("ssh_bruteforce",), "identity.assess_auth", "Sunucunun kendi oturum günlüğü",
         "test_auth_failed_logins_in_the_server_record_support_the_alarm",
         "test_auth_many_accepted_logins_are_ordinary_use",
         "test_auth_without_a_usable_record_there_is_no_label",
         "IoT-23: 101 alarm, etiketi yok; yanlış alarm denemez"),
    Work("dns_tunnel", "DNS tünelleme", "partial", ("DnsAnomaly",), ("dns_tunneling",),
         "names.assess_dns", "Açık DNS üst verisi, kesilme payı, tanınan hizmetler",
         "test_dns_encoded_names_are_an_anomaly_and_not_a_proven_tunnel",
         "test_dns_long_cdn_names_are_ordinary",
         "test_dns_encrypted_or_cut_names_give_no_answer", "Yok"),
    Work("dga", "DGA", "partial", ("DnsAnomaly",), ("dga",),
         "names.assess_dns", "Yanıt kodları ve ad çeşitliliği",
         "test_dga_random_missing_names_have_no_family",
         "test_dga_a_wrong_search_suffix_and_ordinary_names_are_not_dga",
         "test_dga_needs_response_codes_and_variety", "Yok"),
    Work("botnet", "Botnet", "unsupported", (), (),
         "periodic.assess_botnet", "Birden çok cihaz ve en az iki bağımsız kaynak",
         "test_botnet_devices_and_independent_sources_must_agree",
         "test_botnet_one_device_or_one_sign_is_never_membership",
         "test_botnet_one_computer_or_one_source_gives_no_answer", "Yok"),
    Work("c2_beacon", "C2 beaconing", "partial", ("Beacon",), ("beaconing",),
         "periodic.assess_beacon", "En az 8 bağlantı başlangıcı (7 aralık)",
         "test_beacon_eight_starts_are_seven_intervals",
         "test_beacon_a_declared_update_service_is_ordinary",
         "test_beacon_a_short_session_waits",
         "IoT-23: 6.740 epizodun 17'sinde alarm (geliştirme verisi)"),
    Work("exfiltration", "Veri sızdırma", "partial", ("OutboundVolume",), ("outbound_transfer",),
         "volume.assess_upload", "İki yönün bayt sayısı, sabit listeden etkinlik adı",
         "test_upload_a_large_one_sided_transfer_says_nothing_about_content",
         "test_upload_a_declared_backup_is_ordinary",
         "test_upload_half_a_conversation_and_free_text_are_refused", "IoT-23: 1 alarm, etiketsiz"),
    Work("arp_spoofing", "ARP sahteciliği", "unsupported", (), (),
         "gateway.assess_neighbours", "Maskeli komşuluk değişim kaydı, en az 24 saat geçmiş",
         "test_arp_one_device_claims_the_gateway_too",
         "test_arp_dhcp_and_a_known_standby_gateway_are_ordinary",
         "test_arp_without_history_there_is_no_answer", "Yok"),
    Work("mitm", "Şüpheli MITM", "unsupported", (), (),
         "gateway.assess_mitm", "Sertifika olayları ve ağ geçidi geçmişi",
         "test_mitm_certificates_and_gateway_change_together",
         "test_mitm_renewal_proxy_and_network_change_are_ordinary",
         "test_mitm_without_histories_there_is_no_answer", "Yok"),
    Work("lateral_movement", "Yanal hareket", "research", (), ("recon_to_ssh",),
         "identity.assess_lateral", "İki cihazın görünürlüğü ve sunucu oturum günlüğü",
         "test_lateral_an_accepted_login_after_the_scan_agrees",
         "test_lateral_announced_maintenance_and_wrong_order_are_not_findings",
         "test_lateral_one_computer_does_not_see_the_network", "Yok"),
    Work("unusual_behaviour", "Olağandışı davranış", "research", (), (),
         "volume.assess_behaviour", "En az 14 gün, aynı rol, aynı gün türü ve saat dilimi",
         "test_behaviour_a_value_far_from_its_own_past_is_only_an_indicator",
         "test_behaviour_an_ordinary_day_and_another_time_of_day",
         "test_behaviour_waits_until_there_is_a_baseline", "Yok"),
)  # fmt: skip
STATE = {"supported": "Destekleniyor (hızlı TCP)", "partial": "Kısmi gösterge",
         "research": "Araştırma", "unsupported": "Desteklenmiyor"}  # fmt: skip


def table() -> str:
    head = ("| # | Sınıf | Windows durumu | Windows kuralı | Yalnız ana sistem | Araştırma işlevi "
            "| Gereken girdi | Kayıtlı gözlem |")  # fmt: skip
    rows = [head, "|---|---|---|---|---|---|---|---|"]
    for i, w in enumerate(WORK, 1):
        code = [", ".join(f"`{x}`" for x in names_) or "–" for names_ in (w.product, w.main_system)]
        rows.append(f"| {i} | {w.title} | {STATE[w.before]} | {code[0]} | {code[1]} "
                    f"| `{w.research}` | {w.needs} | {w.evidence} |")  # fmt: skip
    rows += ["", "| # | Olumlu sözleşme | Normal karşı örnek | Eksik veya bozuk veri |",
             "|---|---|---|---|"]  # fmt: skip
    rows += [f"| {i} | `{w.positive}` | `{w.normal}` | `{w.missing}` |"
             for i, w in enumerate(WORK, 1)]  # fmt: skip
    return "\n".join(rows)


def assess(threat: str, data: Any) -> list[dict[str, Any]]:
    """One table for one class. ``data`` holds the arguments of the class's function."""
    match threat:
        case "dos":
            found = [availability.assess_dos(data)]
        case "ddos":
            found = [availability.assess_ddos(data)]
        case "dns_tunnel" | "dga":
            found = list(names.assess_dns(data))
        case "c2_beacon":
            found = [periodic.assess_beacon(data)]
        case "exfiltration":
            found = [volume.assess_upload(data)]
        case "botnet":
            found = [periodic.assess_botnet(data["signs"], devices_in_view=data["devicesInView"])]
        case "arp_spoofing":
            found = [gateway.assess_neighbours(data["changes"], start=data["start"],
                                               end=data["end"])]  # fmt: skip
        case "auth_abuse":
            log = None if data["log"] is None else identity.read_log(data["log"])
            found = [identity.assess_auth(data["alarm"], log)]
        case "unusual_behaviour":
            found = [volume.assess_behaviour(data["history"], data["current"])]
        case _:
            raise c.InputError("unknown_word")
    return [a.public() for a in found]


def main(arguments: list[str]) -> str:
    if not arguments:
        return table()
    threat, path = arguments
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return json.dumps(assess(threat, data), indent=1, ensure_ascii=False)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    print(main(sys.argv[1:]))
