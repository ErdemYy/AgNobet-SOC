import type { Locale } from "./config";

/** Texts of the pages that replace a whole screen. */
export const entryStates = {
  tr: {
    notFound: { title: "Bu sayfa bulunamadı", body: "Adres değişmiş ya da bu kurulumda bulunmuyor olabilir." },
    error: { title: "Bu ekran açılamadı", body: "Beklenmeyen bir hata oluştu. Kayıtlarınız bu hatadan etkilenmez.", code: "Hata kodu",
      note: "Çalışan bir izleme varsa sürüyor olabilir. Durumunu Komuta Merkezi'nden denetleyin." },
    retry: "Yeniden dene", center: "Komuta Merkezi", home: "Ana sayfa",
  },
  en: {
    notFound: { title: "This page was not found", body: "The address may have changed, or this installation does not have the page." },
    error: { title: "This screen could not be opened", body: "An unexpected error occurred. It does not affect your records.", code: "Error code",
      note: "Monitoring that was running may still be running. Check it in the Command Center." },
    retry: "Try again", center: "Command Center", home: "Home",
  },
} satisfies Record<Locale, unknown>;
