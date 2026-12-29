import type { Locale } from "./config";

const tr = {
  protocols: "Protokol dağılımı", other: "Diğer", under: "%1’den az", percent: ["%", ""] as [string, string], places: "Yerel ağ ve internet", place: { near: "Yerel ağdaki adresler", far: "İnternet adresleri", rest: "Diğer (çoklu yayın vb.)" },
  top: "En çok konuşulan adresler", packets: "paket", admin: "Adres ayrıntısını yalnız yönetici görebilir.", nothing: "Henüz karşı adres görülmedi.",
  note: "Paylar bu oturumda sayılan paketlere göredir. Adresler maskelidir.", capped: "Adres tablosu doldu; paylar yalnız tablodaki adresleri kapsar.",
};
const en: typeof tr = {
  protocols: "Protocols", other: "Other", under: "under 1%", percent: ["", "%"], places: "Local network and internet", place: { near: "Addresses on the local network", far: "Internet addresses", rest: "Other (multicast etc.)" },
  top: "Addresses with the most traffic", packets: "packets", admin: "Only the administrator can see details of addresses.", nothing: "No other address seen yet.",
  note: "The shares are of the packets counted in this session. Addresses are masked.", capped: "The address table is full; the shares cover only the addresses it holds.",
};
export const mixLabels: Record<Locale, typeof tr> = { tr, en };
