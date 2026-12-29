import type { CheckId, CheckState } from "@/lib/research-permit";
import type { Locale } from "./config";

/** The research display: a permission with an end for one model that is not accepted. */
const tr = {
  title: "Araştırma gösterimi", mode: "Araştırma modu", notAlarm: "Alarm değildir",
  what: "Kabul edilmemiş tek bir modelin canlı puanını sınırlı süreyle gösterir. Modeli onaylamaz; uyarıları ve sekiz kuralı değiştirmez.",
  tally: "{n} / {all} koşul tamam", conditions: "Açılması için gereken koşullar",
  left: "Kalan süre {n} dk", lessThanAMinute: "Kalan süre bir dakikadan az", ends: "saat {time} olunca kendiliğinden kapanır",
  waiting: "Model bir sonraki izleme oturumunda çalışmaya başlar.", stop: "Durdur",
  measuring: "Yalnız süre, kayıp ve yük ölçülüyor. Puanlar gösterilmez ve saklanmaz.", soFar: "Sayılan süre {n} dk, gereken 60 dk",
  states: { met: "Tamam", failed: "Sınırı geçemedi", missing: "Kanıt yok" } as Record<CheckState, string>,
  checks: {
    alarms_unchanged: "Uyarılar model açıkken ve kapalıyken aynı", no_way_to_an_alert: "Model uyarı, olay veya bildirim üretemez", third_day: "Modelin görmediği günde tek sınama",
    model_file: "Model dosyası doğru ve süresi geçerli", same_score: "Canlı puan, sonradan hesaplananla aynı", explanation: "Açıklama, puanı yükselten ölçümleri doğru söylüyor",
    real_capture: "Gerçek izlemede en az bir saat kayıpsız çalışma", failure_is_harmless: "Model hata verse de izleme sürüyor", labelled_as_research: "Ekranda hep “Alarm değildir” yazıyor",
    nothing_stands_in: "Sonuç yoksa örnek veri gösterilmiyor", no_address: "Ekranda adres, cihaz veya site adı yok",
  } as Record<CheckId, string>,
  why: {
    no_candidate: "Bu bilgisayar için hazırlanmış bir araştırma modeli yok.", checks_missing: "Koşulların hepsi kanıtlanmadan açılamaz.",
    check_failed: "Bir koşul sınırını geçemedi; bu model gösterilemez.", period_over: "Araştırma gösterimi için belirlenen dönem bitti (7 Ocak 2027).",
    other_computer: "Model başka bir bilgisayar için hazırlanmış.", record_invalid: "Koşulların kaydı okunamadı.",
  } as Record<string, string>,
  ended: {
    time_ended: "Süresi dolunca kendiliğinden kapandı.", switched_off: "Siz durdurdunuz.", sign_in_ended: "Yöneticinin oturumu bitince kapandı.", measured: "Ölçüm tamamlandı ve izin kapandı.", resource_pressure: "Bilgisayarda bellek azaldığı için kapandı.",
  } as Record<string, string>,
  duration: "Ne kadar açık kalsın?", minutes: "{n} dakika", hours: "{n} saat",
  agree: "Modelin kabul edilmediğini, puanın alarm veya saldırı olasılığı olmadığını anladım.", open: "Araştırma gösterimini aç",
  measureTitle: "Geriye tek koşul kaldı", measureWhat: "Model gerçek izlemede {n} saate kadar denenir; puanlar gösterilmez. İzlemeyi siz başlatırsınız. 30 dakikalık üç oturum yeter; elle durdurulan oturum sayılmaz.",
  measureAgree: "Puanların bu ölçümde gösterilmeyeceğini anladım.", measure: "Ölçüme izin ver",
  notStarted: "Açmak izlemeyi başlatmaz. Uygulama yeniden açılınca izin kapalı olur.", analyst: "Yalnız yönetici, bu bilgisayardan açabilir.",
  failed: "Açılamadı. Koşullar yeniden okundu.", forbidden: "Yalnız yönetici, bu bilgisayardan açabilir.", stopFailed: "Durdurulamadı. Deneme analizini aşağıdan da kapatabilirsiniz.",
};
const en: typeof tr = {
  title: "Research display", mode: "Research mode", notAlarm: "Not an alarm",
  what: "Shows the live score of one model that is not accepted, for a limited time. It approves no model and changes neither the alerts nor the eight rules.",
  tally: "{n} of {all} conditions met", conditions: "What is needed to open it",
  left: "{n} min left", lessThanAMinute: "Less than a minute left", ends: "closes itself at {time}",
  waiting: "The model starts with the next monitoring session.", stop: "Stop",
  measuring: "Only time, loss and load are measured. Scores are neither shown nor kept.", soFar: "{n} min counted, 60 min needed",
  states: { met: "Met", failed: "Over its limit", missing: "No evidence" },
  checks: {
    alarms_unchanged: "The alerts are the same with and without the model", no_way_to_an_alert: "The model cannot create an alert, incident or notification", third_day: "The single test on a day the model had not seen",
    model_file: "The model file is right and still valid", same_score: "The live score equals the one calculated later", explanation: "The explanation names what raised the score",
    real_capture: "At least one hour of real monitoring without loss", failure_is_harmless: "Monitoring goes on when the model fails", labelled_as_research: "The screen always says “Not an alarm”",
    nothing_stands_in: "Without a result no sample data is shown", no_address: "No address, device or site name on the screen",
  },
  why: {
    no_candidate: "No research model has been prepared for this computer.", checks_missing: "It cannot be opened before every condition is shown to be met.",
    check_failed: "One condition was over its limit; this model cannot be shown.", period_over: "The period set for the research display is over (7 January 2027).",
    other_computer: "The model was prepared for another computer.", record_invalid: "The record of the conditions could not be read.",
  },
  ended: { time_ended: "It closed itself when its time was over.", switched_off: "You stopped it.", sign_in_ended: "It closed when the administrator's sign-in ended.", measured: "The measurement is complete and the permission has closed.", resource_pressure: "It closed because the computer was short of memory." },
  duration: "How long should it stay open?", minutes: "{n} minutes", hours: "{n} hours",
  agree: "I understand that the model is not accepted and that the score is neither an alarm nor the chance of an attack.", open: "Open the research display",
  measureTitle: "One condition is left", measureWhat: "The model is tried in real monitoring for up to {n} hours; its scores are not shown. You start the monitoring. Three sessions of 30 minutes are enough; a session stopped by hand does not count.",
  measureAgree: "I understand that no scores are shown in this measurement.", measure: "Allow the measurement",
  notStarted: "Opening it does not start monitoring. When the application starts again, the permission is closed.", analyst: "Only an administrator at this computer can open it.",
  failed: "It could not be opened. The conditions were read again.", forbidden: "Only an administrator at this computer can open it.", stopFailed: "It could not be stopped. You can also turn trial analysis off below.",
};
export const permitTexts: Record<Locale, typeof tr> = { tr, en };
