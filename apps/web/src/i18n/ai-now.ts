import type { Locale } from "./config";

/** What artificial intelligence does today, for a reader without training. Every sentence depends on the server's own diagnosis. */
const tr = {
  title: "Yapay zekâ bugün ne yapıyor?",
  live: {
    off: ["Onaylı canlı model yok", "Bu cihazda onaylı bir model çalışmıyor."],
    noModel: ["Onaylı canlı model yok", "Denenen modellerin hiçbiri kabul koşullarının hepsini geçmedi. Onaylı bir model yok."],
    trial: ["Bir model deneme olarak puan veriyor", "Sonuçları uyarı üretmez ve kararı etkilemez."],
    unreadable: ["Yapay zekânın durumu okunamadı", "Çalışıp çalışmadığı bilinmiyor."],
    old: ["Canlı yapay zekâ analizi yok", "Bu sunucu sürümü ayrıntı vermiyor."],
    loading: ["Okunuyor…", ""],
  } as Record<"off" | "noModel" | "trial" | "unreadable" | "old" | "loading", [string, string]>,
  rules: "Kurallarla kontrol", rulesNote: "Bütün uyarıları açık kurallar üretir; yapay zekâ değildir.", rulesOpen: "Kontrolleri aç",
  ruleState: { real_live: "Çalışıyor", isolated_lab: "Denemede çalışıyor", idle: "İzleme kapalı", historical: "İzleme kapalı", checking: "Soruluyor", unknown: "Bilinmiyor", demo: "Kapalı" } as Record<string, string>,
  shadow: "Deneme analizi", shadowNote: "Araştırma kuralı ve varsa model, trafiğe ayrı bir süreçte bakar. İzlemeyi etkilemez; dursa da izleme sürer.",
  why: "Neden puan yok?", whyNote: "Bir puanın çıkması için aşağıdaki adımların hepsi tamam olmalı.",
  layers: { setting: "Ayar", authorization: "Yetki", session: "İzleme oturumu", process: "Analiz süreci", model: "Onaylı model", schema: "Girdi biçimi", windows: "Yeterli ölçüm süresi", data: "Ölçüm verisi", score: "Puan" } as Record<string, string>,
  layerStates: { ok: "Tamam", waiting: "Bekleniyor", blocked: "Burada durdu", not_reached: "Sıra gelmedi" } as Record<string, string>,
  otherLayer: "Diğer adım", otherReason: "Diğer neden",
  reasons: { switch_off: "Deneme analizi kapalı.", sign_in_ended: "Yöneticinin oturumu bitince kendiliğinden kapandı.", time_ended: "Araştırma izninin süresi dolunca kendiliğinden kapandı.", right_ended: "Yetki sona erdi.", no_capture_session: "Süren bir izleme yok.", process_starting: "Süreç başlıyor.", no_complete_window: "İlk ölçüm henüz tamamlanmadı.", history_too_short: "Geçmiş henüz yeterli değil." } as Record<string, string>,
  tabs: { label: "Yapay zekâ bölümleri", shadow: "Deneme analizi", tried: "Denenen modeller", research: "Araştırma ölçümleri", records: "Model kayıtları" },
  trial: {
    title: "Olağan düzeyden sapma denemesi", badge: "Araştırma sonucu · canlı değil",
    lead: "Her bilgisayarın trafiği kendi geçmişiyle karşılaştırıldı. Puan, olağan düzeyden uzaklıktır; saldırı olasılığı veya güven yüzdesi değildir.",
    rows: { isolation: ["Isolation Forest", "Kabul edilmedi", "Olağan trafikte işaretlenen ölçüm payı en kötü bilgisayarda %{worst}, ortancada %{median}."],
      robust: ["Medyan ve sapma", "Yalnız karşılaştırma için", "Olağan trafikte işaretlenen ölçüm payı en kötü bilgisayarda %{worst}, ortancada %{median}."] } as Record<"isolation" | "robust", [string, string, string]>,
    sample: "Örnek kayıtta {all} ölçümün {scored} tanesine puan verildi. Bu bir başarı oranı değildir. Kalan {left} ölçümün nedeni kayıtta yazmıyor.",
    data: "{n} ofis bilgisayarının CICIDS2017 kayıtları kullanıldı. Bu veri geliştirmede daha önce görüldü; sonuç bağımsız bir doğrulama değildir.",
  },
};
const en: typeof tr = {
  title: "What does artificial intelligence do today?",
  live: {
    off: ["No approved live model", "No approved model runs on this device."],
    noModel: ["No approved live model", "None of the models that were tried met every acceptance condition. There is no approved model."],
    trial: ["A model gives scores as a trial", "Its results raise no alert and decide nothing."],
    unreadable: ["The state of the AI could not be read", "Whether it runs is not known."],
    old: ["There is no live AI analysis", "This server version gives no details."],
    loading: ["Reading…", ""],
  },
  rules: "Checks by rules", rulesNote: "Plain rules raise every alert; they are not artificial intelligence.", rulesOpen: "Open the checks",
  ruleState: { real_live: "Running", isolated_lab: "Running in a safe test", idle: "Monitoring is off", historical: "Monitoring is off", checking: "Asking", unknown: "Unknown", demo: "Off" },
  shadow: "Trial analysis", shadowNote: "A research rule, and a model if there is one, look at the traffic in a separate process. It does not affect monitoring; monitoring goes on if it stops.",
  why: "Why is there no score?", whyNote: "A score needs every step below.",
  layers: { setting: "Setting", authorization: "Permission", session: "Monitoring session", process: "Analysis process", model: "Approved model", schema: "Form of the input", windows: "Enough measuring time", data: "Measured data", score: "Score" },
  layerStates: { ok: "Done", waiting: "Waiting", blocked: "Stopped here", not_reached: "Not reached" },
  otherLayer: "Another step", otherReason: "Another reason",
  reasons: { switch_off: "Trial analysis is off.", sign_in_ended: "It turned itself off when the administrator's sign-in ended.", time_ended: "It turned itself off when the time of the research permission was over.", right_ended: "The permission ended.", no_capture_session: "No monitoring is running.", process_starting: "The process is starting.", no_complete_window: "The first measurement is not complete yet.", history_too_short: "There is not enough history yet." },
  tabs: { label: "AI sections", shadow: "Trial analysis", tried: "Models tried", research: "Research measurements", records: "Model records" },
  trial: {
    title: "Trial: distance from the usual level", badge: "Research result · not live",
    lead: "The traffic of each computer was compared with its own past. The score is a distance from the usual level, not a probability of attack or a confidence percentage.",
    rows: { isolation: ["Isolation Forest", "Not accepted", "Share of usual measurements it marked: {worst}% on the worst computer, {median}% at the median."],
      robust: ["Median and deviation", "For comparison only", "Share of usual measurements it marked: {worst}% on the worst computer, {median}% at the median."] },
    sample: "In the sample recording {scored} of {all} measurements got a score. This is not a success rate. The record does not say why the other {left} did not.",
    data: "CICIDS2017 recordings of {n} office computers were used. This data was seen during development before; the result is not an independent validation.",
  },
};
export const aiNow: Record<Locale, typeof tr> = { tr, en };

/** Recorded results of `m07-deviation-1`; ai-now.test.tsx reads the same numbers from docs/evidence. */
export const DEVIATION = { computers: 11, isolation: { median: 0.02507, worst: 0.15723 }, robust: { median: 0.0077, worst: 0.03254 }, sample: { all: 239, scored: 226 } } as const;
