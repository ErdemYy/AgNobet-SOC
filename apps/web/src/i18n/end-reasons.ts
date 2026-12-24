/**
 * Why a capture ended, in words (UI-02B.2). The keys are the server's codes. A code that is not listed here is shown as
 * "other", never as the raw code; the code itself stays available in the element's `data-code`.
 */
export type EndCategory = "completed" | "user" | "application" | "session" | "limit" | "error" | "security" | "unspecified" | "other";

const reasons: Record<string, [EndCategory, string, string]> = {
  attack_lab_completed: ["completed", "Başarıyla tamamlandı", "Completed"],
  // Written by versions before 2.0.0-rc.1 for every end of a lab run, and today when the record does not prove a reason.
  attack_lab_done: ["unspecified", "Laboratuvar koşusu bitti; nedeni kaydedilmemiş", "The lab run ended; the reason was not recorded"],
  capture_limit: ["limit", "Süre veya paket sınırına ulaşıldı", "Duration or packet limit reached"],
  user_stopped: ["user", "Kullanıcı durdurdu", "Stopped by user"],
  admin_stopped: ["user", "Yönetici durdurdu", "Stopped by an administrator"],
  server_shutdown: ["application", "Uygulama kapatıldı", "The application was closed"],
  application_shutdown: ["application", "Uygulama kapatıldı", "The application was closed"],
  recovered_after_restart: ["application", "Uygulama yeniden başlatıldı", "The application was restarted"],
  session_ended: ["session", "Yetkili oturum sona erdi", "The authorized session ended"],
  authorization_expired: ["session", "Ağ yetkisinin süresi doldu", "The network authorization expired"],
  packet_rate_limit: ["limit", "Paket hızı sınırı aşıldı", "Packet rate limit exceeded"],
  resource_pressure: ["limit", "Bilgisayarın kaynak sınırına ulaşıldı", "The computer's resource limit was reached"],
  capture_failed: ["error", "Yakalama hatası", "Capture error"],
  capture_worker_failed: ["error", "Yakalama hatası: işleme durdu", "Capture error: processing stopped"],
  capture_cleanup_failed: ["error", "Yakalama hatası: kapanış tamamlanamadı", "Capture error: shutdown was not completed"],
  capture_flush_failed: ["error", "Yakalama hatası: son kayıtlar işlenemedi", "Capture error: the last records were not processed"],
  capture_start_failed: ["error", "Yakalama başlatılamadı", "The capture could not start"],
  capture_job_unavailable: ["error", "Yakalama başlatılamadı", "The capture could not start"],
  capture_worker_unavailable: ["error", "Yakalama başlatılamadı", "The capture could not start"],
  watchdog_timeout: ["error", "Yakalama yanıt vermedi", "The capture did not respond"],
  attack_lab_failed: ["error", "Laboratuvar koşusu hatayla bitti", "The lab run ended with an error"],
  guard_unavailable: ["security", "Güvenlik denetimi yapılamadığı için durduruldu", "Stopped because the safety check could not run"],
  network_changed: ["security", "Ağ değiştiği için durduruldu", "Stopped because the network changed"],
  network_category_not_private: ["security", "Ağ profili okunamadığı için durduruldu", "Stopped because the network profile could not be read"],
  adapter_unavailable: ["security", "Bağdaştırıcı bağlantısı kesildi", "The adapter was disconnected"],
  npcap_unavailable: ["security", "Npcap hazır değil; yakalama durduruldu", "Npcap is not ready; capture stopped"],
  administrator_required: ["security", "Yönetici yetkisi koşulu sağlanmadı", "The administrator condition was not met"],
  physical_live_not_accepted: ["security", "Fiziksel izleme ayarı kapatıldı", "Physical monitoring was switched off"],
  authorization_revoked: ["security", "Ağ yetkisi geri alındı", "The network authorization was revoked"],
  consent_revoked: ["security", "Yakalama onayı geri alındı", "The capture consent was revoked"],
};

export function endReason(code: string, locale: string): { category: EndCategory; text: string } {
  const known = Object.hasOwn(reasons, code) ? reasons[code] : undefined;
  const en = locale === "en";
  return known ? { category: known[0], text: known[en ? 2 : 1] } : { category: "other", text: en ? "Another reason" : "Diğer neden" };
}
