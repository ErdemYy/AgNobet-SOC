import type { Locale } from "./config";

/** What the page says while memory is short. The code of the reason stays out of the sentence. */
export const resourceText: Record<Locale, { saving: string; critical: string; reasons: Record<string, string>; other: string }> = {
  tr: {
    saving: "Kaynak tasarrufu açık: grafikler daha seyrek yenilenir, süsleme animasyonları durur. İzleme ve uyarılar bundan etkilenmez.",
    critical: "Kaynaklar kritik düzeyde: deneysel modeller kapalı, yeni ağır analiz başlatılmıyor. İzleme, sekiz kural ve uyarılar bundan etkilenmez.",
    reasons: {
      memory: "Bilgisayarda boş bellek azaldı. Kullanmadığınız programları kapatmanız yeterli.",
      commit: "Windows'un ayırabileceği bellek azaldı. Kullanmadığınız programları kapatmanız yeterli.",
      own_limit: "AğNöbet kendi bellek sınırına yaklaştı.", allocation: "AğNöbet bir işlem için bellek alamadı.", cpu: "İşlemci uzun süredir tam dolu.",
    },
    other: "Bilgisayarın kaynakları azaldı.",
  },
  en: {
    saving: "Resource saving is on: charts refresh less often and decorative animation rests. Monitoring and alerts are not affected.",
    critical: "Resources are critically low: experimental models are off and no new heavy analysis starts. Monitoring, the eight rules and the alerts are not affected.",
    reasons: {
      memory: "The computer is short of free memory. Closing programs you do not use is enough.",
      commit: "Windows has little memory left to give. Closing programs you do not use is enough.",
      own_limit: "AğNöbet is near its own memory limit.", allocation: "AğNöbet could not get memory for an operation.", cpu: "The processor has been full for a while.",
    },
    other: "The computer's resources are low.",
  },
};
