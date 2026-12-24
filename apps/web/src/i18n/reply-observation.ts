import type { ReplyObservation, ReplyReason } from "@/lib/live-ids";

import type { Locale } from "./config";

export interface ReplyLabels {
  title: string; replied: string; attempts: string; repeated: string; accepted: string; refused: string; completed: string; peerData: string;
  unknown: string; missing: string; of: (n: string, d: string, percent: string) => string; note: string;
  direction: Record<ReplyObservation["direction"], string>; why: Record<ReplyReason, string>;
}

/** DETECT-03B texts. An answered attempt is never called harmless, and an unknown share is never written as zero. */
export const replyLabels: Record<Locale, ReplyLabels> = {
  tr: {
    title: "Bağlantı denemelerine gelen yanıt", replied: "Yanıt görülen deneme", attempts: "Farklı deneme", repeated: "Tekrar gönderilen SYN",
    accepted: "Bağlantı kabulü (SYN-ACK)", refused: "Ret (RST)", completed: "El sıkışması tamamlanan", peerData: "Hedeften veri dönen",
    unknown: "Bilinmiyor", missing: "Bu kayıtta bağlantı denemelerine gelen yanıt ölçülmemiş. Denemelerin yanıt alıp almadığı bu kayıttan anlaşılamaz.", of: (n, d, p) => `${n} / ${d} (%${p})`,
    note: "Yalnız gözlemdir; alarm kararına girmez. Yanıt görülmesi trafiğin zararsız olduğunu göstermez. Pencere kapandıktan sonra geç gelen veya yakalanmayan yanıt sayılmaz; yanıt görülmemesi hizmetin yanıt vermediğini kanıtlamaz.",
    direction: { outbound: "Bu bilgisayardan dışarı", inbound: "Bu bilgisayara doğru", internal: "Yerel adresler arasında", unknown: "Yön bilinmiyor" },
    why: {
      window_incomplete: "Gözlem penceresi eksik olduğu için oran verilmiyor.",
      capacity: "Deneme tablosu doldu; sayım eksik olduğu için oran verilmiyor.",
      no_attempt: "Bu pencerede bağlantı denemesi görülmedi.",
      reverse_direction_not_seen: "Hedeften hiç paket görülmedi. Hedef yanıt vermemiş ya da dönüş yönü yakalamada görünmemiş olabilir.",
      no_evaluable_attempt: "Bütün denemeler pencerenin son saniyesinde başladı; yanıt için yeterli süre yoktu.",
    },
  },
  en: {
    title: "Replies to connection attempts", replied: "Attempts with a visible reply", attempts: "Distinct attempts", repeated: "Repeated SYN packets",
    accepted: "Accepted (SYN-ACK)", refused: "Refused (RST)", completed: "Handshake completed", peerData: "Target sent data",
    unknown: "Unknown", missing: "Replies to connection attempts were not measured for this record. It cannot tell whether the attempts were answered.", of: (n, d, p) => `${n} / ${d} (${p}%)`,
    note: "Observation only; it plays no part in the alert decision. A reply does not show that the traffic is harmless. A reply that came after the window closed or was not captured is not counted, so an unseen reply does not prove that the service stayed silent.",
    direction: { outbound: "Out of this computer", inbound: "Into this computer", internal: "Between local addresses", unknown: "Direction unknown" },
    why: {
      window_incomplete: "No share is given because the observation window is incomplete.",
      capacity: "The attempt table was full; no share is given because the count is incomplete.",
      no_attempt: "No connection attempt was seen in this window.",
      reverse_direction_not_seen: "No packet from the target was seen. The target may have stayed silent, or its direction may not be visible to the capture.",
      no_evaluable_attempt: "Every attempt began in the last second of the window, too late for a reply to be expected.",
    },
  },
};
