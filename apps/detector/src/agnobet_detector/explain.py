"""Bilingual (EN/TR) titles, explanations and ATT&CK rationales.

Templates contain wording only. Every value comes from ``Draft.params``, i.e.
from the evaluated observations and the configured thresholds. A unit test
renders every template with every detector's real parameter set, so a
template can never reference a value the detector does not compute.
Signals describe *suspected patterns*; no template claims a confirmed
compromise.
"""

from __future__ import annotations

from typing import Any

Text = dict[str, str]  # {"en": ..., "tr": ...}

TITLES: dict[str, Text] = {
    "port_scan.vertical": {
        "en": "Possible vertical port scan",
        "tr": "Olası dikey port taraması",
    },
    "port_scan.horizontal": {
        "en": "Possible horizontal port scan",
        "tr": "Olası yatay port taraması",
    },
    "ssh_bruteforce.failed_authentication": {
        "en": "SSH brute-force pattern (inferred failed authentications)",
        "tr": "SSH kaba kuvvet örüntüsü (çıkarsanan başarısız kimlik doğrulamalar)",
    },
    "ssh_bruteforce.connection_burst": {
        "en": "Suspected SSH authentication-attempt burst (outcome not observable)",
        "tr": "Şüpheli SSH kimlik doğrulama denemesi yoğunluğu (sonuç gözlemlenemiyor)",
    },
    "beaconing.periodic": {
        "en": "Periodic beacon-like connections",
        "tr": "Periyodik, beacon benzeri bağlantılar",
    },
    "dns_tunneling.encoded_queries": {
        "en": "DNS tunneling indicators",
        "tr": "DNS tünelleme göstergeleri",
    },
    "dga.dga_like_burst": {
        "en": "DGA-like domain activity",
        "tr": "DGA benzeri alan adı etkinliği",
    },
    "outbound_transfer.unusual_upload": {
        "en": "Unusual outbound transfer",
        "tr": "Olağandışı dışa doğru veri aktarımı",
    },
}

EXPLANATIONS: dict[str, Text] = {
    "port_scan.vertical": {
        "en": (
            "Source {src} attempted connections to {breadth} distinct ports on {dst} within "
            "{window} s ({attempts} attempts, {failed} rejected or unanswered = {failed_pct}%). "
            "Thresholds: {threshold} ports and {min_failed_pct}% failed. This is a suspected "
            "service-discovery pattern, not a confirmed attack."
        ),
        "tr": (
            "{src} kaynağı {window} saniye içinde {dst} hedefinde {breadth} farklı porta "
            "bağlantı denedi ({attempts} deneme, {failed} reddedildi veya yanıtsız kaldı = "
            "%{failed_pct}). Eşikler: {threshold} port ve %{min_failed_pct} başarısızlık. Bu "
            "şüpheli bir servis keşfi örüntüsüdür, doğrulanmış bir saldırı değildir."
        ),
    },
    "port_scan.horizontal": {
        "en": (
            "Source {src} attempted connections to port {port} on {breadth} distinct hosts "
            "within {window} s ({attempts} attempts, {failed_pct}% rejected or unanswered). "
            "Thresholds: {threshold} hosts and {min_failed_pct}% failed. Suspected network "
            "service discovery, not a confirmed attack."
        ),
        "tr": (
            "{src} kaynağı {window} saniye içinde {breadth} farklı cihazın {port} numaralı "
            "portuna bağlantı denedi ({attempts} deneme, %{failed_pct} reddedildi veya yanıtsız). "
            "Eşikler: {threshold} cihaz ve %{min_failed_pct} başarısızlık. Şüpheli ağ servis "
            "keşfidir, doğrulanmış bir saldırı değildir."
        ),
    },
    "ssh_bruteforce.failed_authentication": {
        "en": (
            "Zeek inferred {failed} failed SSH authentication attempts from {src} to {dst} "
            "within {window} s across {sessions} sessions ({successes} inferred successes). "
            "Threshold: {threshold} failed attempts. The outcome is inferred from encrypted "
            "traffic, so review the server's authentication logs."
        ),
        "tr": (
            "Zeek, {window} saniye içinde {src} kaynağından {dst} hedefine {sessions} oturumda "
            "{failed} başarısız SSH kimlik doğrulama denemesi çıkarsadı ({successes} başarılı "
            "çıkarım). Eşik: {threshold} başarısız deneme. Sonuç şifreli trafikten "
            "çıkarsandığından sunucunun kimlik doğrulama kayıtları incelenmelidir."
        ),
    },
    "ssh_bruteforce.connection_burst": {
        "en": (
            "{src} opened {sessions} SSH sessions to {dst} within {window} s (threshold "
            "{threshold}). The authentication outcome was observable for only {known} of them, "
            "so failed logins are NOT confirmed. This may be an attempt burst or legitimate "
            "automation."
        ),
        "tr": (
            "{src}, {window} saniye içinde {dst} hedefine {sessions} SSH oturumu açtı (eşik "
            "{threshold}). Kimlik doğrulama sonucu yalnızca {known} oturumda gözlemlenebildi; "
            "bu nedenle başarısız girişler DOĞRULANMIŞ DEĞİLDİR. Bu bir deneme yoğunluğu veya "
            "meşru bir otomasyon olabilir."
        ),
    },
    "beaconing.periodic": {
        "en": (
            "{src} connected to {dst}:{port} {n} times over {duration} min with a mean interval "
            "of {mean} s (variation {cv_pct}%, {regular_pct}% of intervals regular; consistent "
            "sizes: {size}; protocol: {app}). Timing alone does not identify malware; scheduled "
            "updates and health checks look the same."
        ),
        "tr": (
            "{src}, {dst}:{port} hedefine {duration} dakika içinde {n} kez bağlandı; ortalama "
            "aralık {mean} saniye (değişkenlik %{cv_pct}, aralıkların %{regular_pct}'i düzenli; "
            "tutarlı boyut: {size}; protokol: {app}). Zamanlama tek başına zararlı yazılımı "
            "kanıtlamaz; zamanlanmış güncellemeler ve sağlık kontrolleri de benzer görünür."
        ),
    },
    "dns_tunneling.encoded_queries": {
        "en": (
            "{src} sent {n} DNS queries under {domain} within {window} s. {met} of {total} "
            "indicators held (minimum {min}): {indicators}. Mean subdomain length {length}, "
            "mean entropy {entropy} bits/char, {unique_pct}% unique subdomains."
        ),
        "tr": (
            "{src}, {window} saniye içinde {domain} altında {n} DNS sorgusu gönderdi. {total} "
            "göstergeden {met} tanesi sağlandı (en az {min}): {indicators}. Ortalama alt alan "
            "uzunluğu {length}, ortalama entropi {entropy} bit/karakter, alt alanların "
            "%{unique_pct}'i benzersiz."
        ),
    },
    "dga.dga_like_burst": {
        "en": (
            "{src} queried {n} DGA-like domains out of {total} distinct domains within {window} s "
            "(threshold {threshold}; NXDOMAIN share: {nx_pct}%). Examples: {examples}. "
            "Heuristic, explainable scoring; no malware family is identified."
        ),
        "tr": (
            "{src}, {window} saniye içinde sorguladığı {total} farklı alan adından {n} tanesi "
            "DGA benzeri (eşik {threshold}; NXDOMAIN oranı: %{nx_pct}). Örnekler: {examples}. "
            "Sezgisel, açıklanabilir puanlama; bir zararlı yazılım ailesi tespit edilmemiştir."
        ),
    },
    "outbound_transfer.unusual_upload": {
        "en": (
            "{src} sent {out} to external {dst} within {window} s and received {in} (ratio "
            "{ratio}; thresholds {threshold} and ratio {min_ratio}) over {n} connections "
            "(protocol: {app}). Host baseline: {history} earlier windows (needs {min_history}). "
            "An unusual transfer is not proof of data theft."
        ),
        "tr": (
            "{src}, {window} saniye içinde harici {dst} hedefine {out} gönderdi ve {in} aldı "
            "(oran {ratio}; eşikler {threshold} ve oran {min_ratio}), {n} bağlantı üzerinden "
            "(protokol: {app}). Cihaz temel çizgisi: {history} önceki pencere (gereken "
            "{min_history}). Olağandışı bir aktarım veri hırsızlığının kanıtı değildir."
        ),
    },
}

MITRE_RATIONALE: dict[str, Text] = {
    "port_scan:T1046": {
        "en": "Many distinct services probed with mostly failed attempts matches Network Service Discovery.",
        "tr": "Çoğu başarısız denemelerle çok sayıda farklı servisin yoklanması Ağ Servis Keşfi ile uyumludur.",
    },
    "ssh_bruteforce:T1110": {
        "en": "Repeated authentication failures (inferred by Zeek) are consistent with Brute Force.",
        "tr": "Tekrarlanan kimlik doğrulama başarısızlıkları (Zeek çıkarımı) Kaba Kuvvet ile uyumludur.",
    },
    "beaconing:T1071": {
        "en": "Regular sessions over an identified application-layer protocol are compatible with Application Layer Protocol C2.",
        "tr": "Tanımlanmış bir uygulama katmanı protokolü üzerindeki düzenli oturumlar Uygulama Katmanı Protokolü ile C2 ile uyumludur.",
    },
    "dns_tunneling:T1071.004": {
        "en": "Encoded-looking, high-volume subdomain queries are compatible with DNS as a C2/transfer channel.",
        "tr": "Kodlanmış görünen, yüksek hacimli alt alan sorguları DNS'in C2/aktarım kanalı olarak kullanımı ile uyumludur.",
    },
    "dga:T1568.002": {
        "en": "Bursts of algorithmic-looking domain names are characteristic of Domain Generation Algorithms.",
        "tr": "Algoritmik görünen alan adı yoğunlukları Alan Adı Üretim Algoritmalarına özgüdür.",
    },
    "outbound_transfer:T1048": {
        "en": "Large upload-dominant transfer over a non-web or unidentified protocol is compatible with Exfiltration Over Alternative Protocol.",
        "tr": "Web dışı veya tanımlanamayan bir protokol üzerinden yükleme ağırlıklı büyük aktarım Alternatif Protokol Üzerinden Sızdırma ile uyumludur.",
    },
}

MITRE_NOTES: dict[str, Text] = {
    "ssh.no_outcome": {
        "en": "T1110 is not asserted: the authentication outcome was not observable, so failed logins cannot be confirmed from network metadata.",
        "tr": "T1110 öne sürülmemiştir: kimlik doğrulama sonucu gözlemlenemediğinden başarısız girişler ağ meta verisinden doğrulanamaz.",
    },
    "beacon.no_app": {
        "en": "No technique is asserted: the application protocol was not identified and timing alone does not establish a C2 channel.",
        "tr": "Bir teknik öne sürülmemiştir: uygulama protokolü tanımlanamadı ve zamanlama tek başına bir C2 kanalını kanıtlamaz.",
    },
    "outbound.web_protocol": {
        "en": "No exfiltration technique is asserted: the transfer used a common web protocol and the evidence does not show a C2 or alternative channel.",
        "tr": "Bir sızdırma tekniği öne sürülmemiştir: aktarım yaygın bir web protokolü kullandı ve kanıt bir C2 veya alternatif kanal göstermiyor.",
    },
}


def render(template: Text, params: dict[str, Any]) -> Text:
    return {lang: text.format_map(params) for lang, text in template.items()}


def explain(detector: str, rule: str, params: dict[str, Any]) -> tuple[Text, Text]:
    key = f"{detector}.{rule}"
    return dict(TITLES[key]), render(EXPLANATIONS[key], params)
