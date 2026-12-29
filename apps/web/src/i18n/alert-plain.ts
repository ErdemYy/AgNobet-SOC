import type { Locale } from "./config";

/**
 * What a rule saw, in everyday words, for people who do not know the terms. Every text stays within what the rule
 * measures: none of them says that an attack took place, and each names the harmless causes that look the same.
 */
export interface PlainAlert { happened: string; why: string; now: string }

const tr: Record<string, PlainAlert> = {
  PortScan: {
    happened: "Bir adres kısa sürede çok sayıda bağlantı noktasını denedi.",
    why: "Açık bir servis arayan tarama böyle görünür. Ağ araçları ve bazı uygulamalar da aynı izi bırakabilir.",
    now: "Kaynak bu bilgisayarsa o sırada hangi programın çalıştığına bakın. Tanımadığınız bir cihazsa ağ yöneticisine sorun.",
  },
  suspected_auth_abuse: {
    happened: "Kısa sürede çok sayıda oturum açma bağlantısı denendi.",
    why: "Parola deneme girişimi olabilir. Yanlış kayıtlı bir parola veya sürekli yeniden bağlanan bir program da bunu yapar.",
    now: "Hedefteki hesabı tanıyorsanız kayıtlı parolaları denetleyin. Tanımıyorsanız olayı incelemeye alın.",
  },
  periodic_beacon_candidate: {
    happened: "Aynı adrese düzenli aralıklarla bağlanıldı.",
    why: "Zararlı yazılımlar merkezleriyle böyle konuşabilir. Güncelleme, eşitleme ve bildirim programları da aynı düzende bağlanır.",
    now: "Hedefi ve o saatlerde çalışan programları karşılaştırın. Tanıdık bir hizmetse olayı kapatabilirsiniz.",
  },
  dns_anomaly: {
    happened: "Ad sorgularında alışılmadık bir düzen görüldü.",
    why: "Veri kaçırmak için ad sorguları kullanılabilir. Güvenlik yazılımları ve içerik ağları da benzer sorgular üretir.",
    now: "Aynı anda çalışan programlara bakın. Düzen sürüyorsa olayı incelemeye alın.",
  },
  large_outbound_transfer: {
    happened: "Dışarıya alışılandan çok veri gönderildi.",
    why: "İstenmeyen bir veri aktarımı olabilir. Yedekleme, dosya paylaşımı ve görüntü yükleme de böyle görünür.",
    now: "O sırada yedekleme veya yükleme yapıp yapmadığınızı düşünün. Yapmadıysanız olayı inceleyin.",
  },
  single_source_dos_candidate: {
    happened: "Aynı hedefe kısa sürede çok sayıda paket gönderildi.",
    why: "Bir hizmeti yormaya çalışan trafik böyle görünür. Aynı adrese art arda çok sayıda yeni bağlantı açan bir program da aynı izi bırakır.",
    now: "Kaynak bu bilgisayarsa o sırada hangi programın çalıştığına bakın. Değilse kaynağı ve hedefi inceleyin.",
  },
  udp_icmp_flood_candidate: {
    happened: "Kısa sürede çok sayıda UDP veya ICMP paketi görüldü.",
    why: "Bir hedefi yormaya çalışan trafik böyle görünür. Yanıt beklemeden veri gönderen bir program da böyle görünebilir. Karşılıklı süren görüşme ve oyunlar sayılmaz.",
    now: "Bu trafiği gönderen programı veya cihazı tanıyıp tanımadığınıza bakın. Tanımıyorsanız kaynağı ve hedefi inceleyin.",
  },
  distributed_dos_candidate: {
    happened: "Çok sayıda adresten aynı hedefe kısa sürede yoğun trafik geldi.",
    why: "Dağıtık bir saldırı böyle görünebilir. Görülen adreslerin gerçekten ayrı kaynaklar olduğu buradan kanıtlanamaz.",
    now: "Hedefteki hizmetin yanıt verip vermediğine bakın. Sorun varsa internet sağlayıcınıza veya ağ yöneticinize bildirin.",
  },
  signature: {
    happened: "Trafik, bilinen bir kuralla eşleşti.",
    why: "Kural bilinen bir tehdide benzeyen içeriği işaretler; zararsız trafik de eşleşebilir.",
    now: "Kuralın adını ve hedefi inceleyin.",
  },
};
const en: Record<string, PlainAlert> = {
  PortScan: {
    happened: "One address tried many ports in a short time.",
    why: "A scan that looks for open services looks like this. Network tools and some programs leave the same trace.",
    now: "If the source is this computer, check which program was running. If it is a device you do not know, ask the network administrator.",
  },
  suspected_auth_abuse: {
    happened: "Many sign-in connections were tried in a short time.",
    why: "Someone may be trying passwords. A wrong saved password or a program that keeps reconnecting does the same.",
    now: "If you know the account at the target, check its saved passwords. If not, take the event into review.",
  },
  periodic_beacon_candidate: {
    happened: "The same address was contacted at regular intervals.",
    why: "Malicious software may talk to its control server like this. Update, sync and notification programs connect in the same rhythm.",
    now: "Compare the target with the programs that ran at that time. If it is a service you know, you can close the event.",
  },
  dns_anomaly: {
    happened: "Name lookups followed an unusual pattern.",
    why: "Name lookups can be used to carry data out. Security software and content networks produce similar lookups.",
    now: "Look at the programs that ran at that time. If the pattern goes on, take the event into review.",
  },
  large_outbound_transfer: {
    happened: "More data than usual was sent out.",
    why: "It may be an unwanted transfer. Backups, file sharing and video uploads look the same.",
    now: "Think whether you were backing up or uploading. If not, review the event.",
  },
  single_source_dos_candidate: {
    happened: "Many packets were sent to the same target in a short time.",
    why: "Traffic meant to exhaust a service looks like this. A program that opens very many new connections to one address leaves the same trace.",
    now: "If the source is this computer, check which program was running. If not, review the source and the target.",
  },
  udp_icmp_flood_candidate: {
    happened: "Many UDP or ICMP packets were seen in a short time.",
    why: "Traffic meant to exhaust a target looks like this. A program that sends data without waiting for answers can look the same. Two-way calls and games are not counted.",
    now: "Check whether you know the program or device that sends this traffic. If not, review the source and the target.",
  },
  distributed_dos_candidate: {
    happened: "Dense traffic from many addresses reached the same target in a short time.",
    why: "A distributed attack can look like this. It cannot be proved here that the addresses are really separate senders.",
    now: "Check whether the service at the target still answers. If it does not, tell your provider or network administrator.",
  },
  signature: {
    happened: "Traffic matched a known rule.",
    why: "The rule marks content that resembles a known threat; harmless traffic can match as well.",
    now: "Review the rule's name and the target.",
  },
};
const other: Record<Locale, PlainAlert> = {
  tr: { happened: "Bir kural bu trafiği işaretledi.", why: "İşaret, trafiğin kuraldaki düzene benzediğini söyler; tek başına saldırı kanıtı değildir.", now: "Kaynağı, hedefi ve zamanı inceleyin." },
  en: { happened: "A rule marked this traffic.", why: "The mark says that the traffic resembles the rule's pattern; by itself it does not prove an attack.", now: "Review the source, the target and the time." },
};

export const plainAlert = (type: string | null, locale: Locale): PlainAlert => {
  const all = locale === "tr" ? tr : en;
  return type !== null && Object.hasOwn(all, type) ? all[type]! : other[locale];
};
