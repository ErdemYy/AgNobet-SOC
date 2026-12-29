import type { Locale } from "./config";

/** The AI page of the Windows application: live analysis, analysis of a stored recording, and what differed from the usual level. */
const tr = {
  tabs: { live: "Doğrulama durumu", recorded: "Kayıtlı analiz" },
  source: { live: ["Canlı ağ", "Uyarı üretmez"], recorded: ["Kayıtlı trafik · Gerçek model analizi", "Şu anki trafiğiniz değil"] } as Record<"live" | "recorded", [string, string]>,
  headline: { over: "Model son bir dakikayı işaretledi", under: "Model son bir dakikayı işaretlemedi", none: "Son bir dakika için puan yok" } as Record<"over" | "under" | "none", string>,
  notes: {
    over: "Bu, saldırı olduğu anlamına gelmez. Aşağıdaki farklar inceleme gerektirebilir.",
    under: "Bu, trafiğin güvenli olduğu anlamına gelmez. Yalnız modelin olağan saydığını gösterir.",
    none: "Eksik ölçüm sıfır sayılmaz ve olağan kabul edilmez.",
  } as Record<"over" | "under" | "none", string>,
  ended: "İzleme bitti. Aşağıdaki sonuç biten oturuma aittir.",
  lastMinute: "Son bir dakikada ölçülen farklar", noDifference: "Puanı yükselten ölçümlerin hiçbiri tek başına belirgin biçimde olağan dışı değil.",
  measured: "ölçülen {value}, olağan {usual}", measuredOnly: "ölçülen {value}",
  effect: "Puandaki artışın %{n} kadarı", effectNote: "Çizgi, her farkın puandaki artışa payını gösterir. Bu pay modelin kendi hesabından çıkar; trafiğin nedenini göstermez.",
  marks: "İşaretlenen bölümler", earlier: "Daha önce işaretlenen bölümler", more: "{n} bölüm daha var; hepsi grafikte görünür.",
  rules: "Kurallarla karşılaştırma", rulesNote: "Aynı oturumda sekiz kuralın uyarı verdiği anlarla karşılaştırılır. Hangisinin haklı olduğunu göstermez.", rulesUnknown: "Kuralların bu oturumdaki uyarıları okunamadı.",
  facts: { model: "Model", state: "Durum", score: "Olağan dışılık puanı", range: "Analiz edilen aralık", last: "Son analiz", windows: "Puan verilen ölçüm", delay: "Sonuç gecikmesi" },
  scoreOf: "{score} · sınır {limit}", scoreNote: "Puan bir olasılık veya yüzde değildir. Sınırın üstü, olağandan uzak demektir.", ofAll: "{n} / {all}",
  choose: "Gösterilen analiz", option: "{model} · izlenen adres {n}",
  noLine: "Puan olmadığı için grafik de yok.", noLineNote: "Modelleri hazır bir kayıtta çalıştırıp sonucu görebilirsiniz.", tryIt: "Kayıtlı analizi aç",
  settings: "Ayar ve son değerlendirme",
  technical: "Teknik ayrıntılar", cpu: "İşlemci süresi", memory: "En yüksek bellek", evaluation: "Bir ölçümün hesabı", queue: "Bekleyen gözlem", input: "Girdi", inputs: "{n} ölçüm, sürüm {v}", ofLimit: "{n} / {all} MB", seconds: "{n} sn", ms: "{n} ms",
  inputNames: {
    packets_per_second: "Saniyedeki paket", ip_bytes_per_second: "Saniyedeki veri (bayt)", peak_second_packet_share: "En yoğun saniyenin payı", inbound_packet_share: "Gelen paket payı",
    inbound_byte_share: "Gelen veri payı", udp_packet_share: "UDP payı", active_flows: "Etkin bağlantı", new_flow_share: "Yeni bağlantı payı", tcp_attempts_out: "Dışarıya bağlantı denemesi",
    tcp_reset_packet_share: "Aniden kesilen payı", remote_hosts: "Konuşulan adres", remote_ports_contacted: "Kullanılan farklı kapı (port)", remote_host_entropy_bits: "Adreslere dağılım",
    attempts_answered_share_1m: "Yanıtlanan deneme payı", attempts_out_unanswered_share: "Yanıtsız deneme payı", attempts_out_refused_share: "Reddedilen deneme payı", syn_repeat_share: "Yinelenen istek payı",
    one_way_peer_share: "Tek yönlü adres payı", attempt_targets_1m: "Bir dakikada denenen adres", long_flow_share: "Uzun bağlantı payı", mean_ip_packet_bytes: "Ortalama paket (bayt)", top_remote_packet_share: "En yoğun adresin payı",
  } as Record<string, string>, otherInput: "Diğer ölçüm",
};
const en: typeof tr = {
  tabs: { live: "Validation state", recorded: "Recorded analysis" },
  source: { live: ["Live network", "Raises no alert"], recorded: ["Recorded traffic · Real model analysis", "Not your present traffic"] },
  headline: { over: "The model marked the last minute", under: "The model did not mark the last minute", none: "There is no score for the last minute" },
  notes: {
    over: "This does not mean that there is an attack. The differences below may be worth a look.",
    under: "This does not mean that the traffic is safe. It only shows that the model found it usual.",
    none: "A missing measurement is not counted as zero and not taken as usual.",
  },
  ended: "Monitoring has ended. The result below belongs to the session that ended.",
  lastMinute: "Differences measured in the last minute", noDifference: "None of the measurements that raised the score is clearly unusual by itself.",
  measured: "measured {value}, usually {usual}", measuredOnly: "measured {value}",
  effect: "About {n}% of the rise in the score", effectNote: "The bar shows each difference's part of the rise in the score. That part comes from the model's own sums; it does not show the cause of the traffic.",
  marks: "Marked parts", earlier: "Parts marked earlier", more: "There are {n} more parts; all of them are in the chart.",
  rules: "Beside the rules", rulesNote: "Compared with the times at which the eight rules raised an alert in the same session. It does not show which one is right.", rulesUnknown: "The alerts of the rules in this session could not be read.",
  facts: { model: "Model", state: "State", score: "Unusualness score", range: "Time analysed", last: "Last analysis", windows: "Measurements with a score", delay: "Result delay" },
  scoreOf: "{score} · limit {limit}", scoreNote: "The score is not a probability or a percentage. Over the limit means far from usual.", ofAll: "{n} / {all}",
  choose: "Analysis shown", option: "{model} · monitored address {n}",
  noLine: "There is no score, so there is no chart either.", noLineNote: "You can run the models on a stored recording and see the result.", tryIt: "Open recorded analysis",
  settings: "Setting and latest result",
  technical: "Technical details", cpu: "Processor time", memory: "Highest memory", evaluation: "Time for one measurement", queue: "Observations waiting", input: "Input", inputs: "{n} measurements, version {v}", ofLimit: "{n} / {all} MB", seconds: "{n} s", ms: "{n} ms",
  inputNames: {
    packets_per_second: "Packets per second", ip_bytes_per_second: "Data per second (bytes)", peak_second_packet_share: "Share of the busiest second", inbound_packet_share: "Share of incoming packets",
    inbound_byte_share: "Share of incoming data", udp_packet_share: "Share of UDP", active_flows: "Active connections", new_flow_share: "Share of new connections", tcp_attempts_out: "Outgoing attempts",
    tcp_reset_packet_share: "Share cut off suddenly", remote_hosts: "Addresses contacted", remote_ports_contacted: "Different ports used", remote_host_entropy_bits: "Spread over addresses",
    attempts_answered_share_1m: "Share of attempts answered", attempts_out_unanswered_share: "Share of attempts unanswered", attempts_out_refused_share: "Share of attempts refused", syn_repeat_share: "Share of repeated requests",
    one_way_peer_share: "Share of one-way addresses", attempt_targets_1m: "Addresses tried in a minute", long_flow_share: "Share of long connections", mean_ip_packet_bytes: "Mean packet (bytes)", top_remote_packet_share: "Share of the busiest address",
  }, otherInput: "Another measurement",
};
export type AnalysisText = typeof tr;
export const analysisTexts: Record<Locale, AnalysisText> = { tr, en };
