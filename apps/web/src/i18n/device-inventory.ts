/** MASTER-12 texts of the device screen: the summary, the map's controls, the device memory and the notice about a new device. */
const tr = {
  asOf: "Bilgi {t} saatinden", staleTitle: "Bilgi güncellenemiyor.", stale: "Aşağıdakiler {t} saatinden kalma; şu anki durumu göstermeyebilir.",
  unknown: "Bilinmiyor",
  counts: { label: "Cihaz sayıları", confirmed: "Bağlı, doğrulandı", present: "Şu sıralar görülen", before: "Daha önce görülen", fresh: "Yeni", unclear: "Durumu belirsiz" },
  countNote: {
    confirmed: "Güncel modem listesine göre", confirmedNone: "Güncel modem listesi yok", present: "Son bir dakikada, bu bilgisayardan", before: "Hafızada var, şu anda görülmüyor",
    beforeOff: "Cihaz hafızası kapalı", noNetwork: "Hangi ağ olduğu anlaşılamadı", learning: "Ağ öğreniliyor", fresh: "Henüz bakmadığınız", unclear: "Kayıtta var; bağlı olup olmadığı bilinmiyor", admin: "Yalnız yönetici görür", failed: "Hafıza okunamadı",
  },
  own: "Bu bilgisayar", ownNote: "Sizin cihazınız. Adresleri: {a}", ownNoAddress: "Sizin cihazınız. Adresi henüz görülmedi.", ownListed: "Modem listesinde de var.",
  review: {
    label: "Bakmanız gereken bir şey var mı?", none: "Şu an bakmanız gereken bir cihaz yok. Bu, ağın güvenli olduğunu göstermez.",
    fresh: "{n} yeni cihaz", unclear: "{n} çelişkili kayıt", alerts: "uyarısı olan {n} cihaz", show: "Göster",
  },
  fresh: {
    title: "Ağınızda daha önce görülmeyen bir cihaz gözlemlendi.", titleMany: "Ağınızda daha önce görülmeyen {n} cihaz gözlemlendi.",
    note: "Yeni olması saldırı olduğunu göstermez; yeni bir telefon veya misafir cihazı olabilir. Hiçbir şey engellenmedi.", noteRandom: "Gizli adres kullanan bir cihaz, tanıdığınız bir cihaz da olabilir.",
    look: "Cihazı incele", seen: "Gördüm", tag: "Yeni", first: "İlk görülme: {t}", bell: "Yeni cihazlar",
  },
  filter: { label: "Göster", all: "Tümü", state: "Duruma göre", kind: "Türe göre", new: "Yeni olanlar", known: "Tanıdıklarım", unfamiliar: "Tanımadıklarım", check: "Bakılması gerekenler", traffic: "Trafiği görülenler", noKind: "Türü bilinmeyenler" },
  noFilter: "Bu seçime uyan cihaz yok.", clear: "Hepsini göster",
  kind: { phone: "Telefon", computer: "Bilgisayar", tablet: "Tablet", tv: "Akıllı televizyon", printer: "Yazıcı", router: "Ağ geçidi", smart_home: "Akıllı ev cihazı", other: "Diğer", unknown: "Bilinmeyen" },
  kindNone: "Yeterli kanıt yok",
  map: {
    label: "Ağ haritası", tools: "Harita denetimleri", keys: "Cihazlar arasında ok tuşlarıyla gezin. Artı ve eksi yakınlaştırır, sıfır bütün haritayı gösterir.", zoomIn: "Yakınlaştır", zoomOut: "Uzaklaştır", centre: "Düzeni sıfırla", full: "Tam ekran", small: "Tam ekrandan çık",
    group: "{name}: {n} cihaz", groupTraffic: "{n} cihazla trafik", groups: "Cihaz grupları", open: "Grubu aç", shut: "Grubu kapat", internet: "İnternet", addresses: "{n} adres", closer: "Adları görmek için yakınlaştırın",
    lightIn: "Işık: şu anda gelen trafik", lightOut: "Işık: şu anda giden trafik",
  },
  sort: { label: "Sıra", state: "Son duruma göre", name: "Ada göre", traffic: "Trafiğe göre", seen: "Son görülmeye göre" },
  groupBy: { label: "Grup", kind: "Türe göre", state: "Duruma göre" },
  way: { in: "Cihazdan gelen", out: "Cihaza giden", inShort: "gelen", outShort: "giden" },
  detail: {
    tag: "Kısa kimlik", kind: "Tür", first: "İlk görülme", firstOff: "Cihaz hafızası kapalı", source: "Bilginin kaynağı", reliability: "Kimlik ne kadar güvenilir?",
    changed: "Bu cihazın adresi izleme sırasında değişti; aynı cihaz olarak izleniyor.", connections: "Bu bilgisayarla bağlantıları", noConnections: "Şu anda açık bağlantı görülmüyor.", port: "Kapı {p}",
    knownNote: "Tanıdığınız bir cihazın uyarıları susturulmaz. Tanımak, güvenli demek değildir.", known: "Tanıdığım cihaz",
  },
  reliability: {
    hardware: "İyi: sabit donanım adresi var", changing: "Zayıf: gizli adres kullanıyor, sonra başka görünebilir", unclear: "Belirsiz: kaynaklar uyuşmuyor", address: "Zayıf: yalnız ağ adresi biliniyor",
  },
  edit: {
    title: "Ad, tür ve not", name: "Ad", kind: "Tür", known: "Bu cihazı tanıyorum", note: "Not", save: "Kaydet", saved: "Kaydedildi.", left: "En çok {n} karakter",
    off: "Ad ve not yazmak için önce cihaz hafızasını açın.", none: "Bu kayıt henüz hafızada değil. Donanım kimliği görülünce ad verebilirsiniz.",
  },
  memory: {
    title: "Cihaz hafızası", lead: "Açarsanız AğNöbet cihazların ilk ve son görülme zamanını, verdiğiniz ad ve notları bu bilgisayarda saklar. Böylece yeni bir cihazı fark edebilir.",
    on: "Açık", off: "Kapalı", damaged: "Eski hafıza dosyası okunamadı ve kenara ayrıldı. Yeni bir hafıza başlatıldı.",
    failed: "Cihaz hafızası okunamadı. Bu, yeni cihaz olmadığı anlamına gelmez.",
    needs: "Yeni cihazları fark etmek için aşağıdaki ek kaynaklardan en az biri açık olmalıdır. Yalnız trafikten cihaz kimliği çıkmaz.",
    learning: "Bu ağ öğreniliyor. İlk dakikalarda görülen cihazlar yeni sayılmaz.",
    acks: { householdInformed: "Ağı kullanan kişileri bilgilendirdim.", storedOnThisComputer: "Kayıtların bu bilgisayarda saklanacağını biliyorum." },
    enable: "Hafızayı aç", pause: "Hafızayı durdur", paused: "Hafıza durduruldu. Eski kayıtlar siz silene veya süresi dolana kadar kalır.", enabled: "Cihaz hafızası açıldı.",
    notify: "Yeni cihaz görülünce haber ver", notifyOn: "Yeni cihazlar haber verilecek.", notifyOff: "Yeni cihazlar artık haber verilmeyecek.",
    keep: "Saklama süresi: adı olmayan cihazlar son görülmeden {a} gün, gizli adres kullananlar {b} gün, ad veya not verdikleriniz {c} gün sonra kendiliğinden silinir. Ham adres saklanmaz.",
    private: "Kayıtlar yalnız sizin hesabınıza aittir; başka bir kullanıcı göremez.",
    past: "Hatırlanan cihazlar", pastNone: "Henüz hatırlanan cihaz yok.", here: "Bu ağ", elsewhere: "Başka bir ağ", present: "şu anda görülüyor", last: "Son görülme: {t}", until: "Silinme: {t}", more: "{n} kayıt daha göster",
    open: "Düzenle", forget: "Unut", forgetAsk: "Bu cihazın kaydı silinsin mi? Yeniden görülürse yeni cihaz sayılır.", forgetAll: "Bütün kayıtları sil", forgetAllAsk: "Bütün cihaz kayıtları, adlar ve notlar silinsin mi? Bu işlem geri alınamaz.", yes: "Sil", no: "Vazgeç", forgotten: "Kayıt silindi.", forgottenAll: "Bütün kayıtlar silindi.",
    computer: "Hafızayı açmak, durdurmak ve silmek yalnız bilgisayardan yapılır.",
  },
  nameless: "Adsız cihaz",
  errors: {
    acknowledgement_required: "İki ifadeyi de onaylamanız gerekir.", invalid_input: "Bilgi kabul edilmedi. Alanları kontrol edin.", device_name_invalid: "Ad çok uzun veya kullanılamayan bir karakter içeriyor.",
    device_note_invalid: "Not çok uzun veya kullanılamayan bir karakter içeriyor.", device_not_found: "Bu kayıt artık yok.", local_evidence_unavailable: "Kayıt diske yazılamadı. Değişiklik saklanmadı.",
  } as Record<string, string>,
};

const en: typeof tr = {
  asOf: "Information from {t}", staleTitle: "The information cannot be updated.", stale: "What follows is from {t} and may not show how things are now.",
  unknown: "Not known",
  counts: { label: "Numbers of devices", confirmed: "Connected, confirmed", present: "Seen just now", before: "Seen before", fresh: "New", unclear: "State not clear" },
  countNote: {
    confirmed: "According to a current modem list", confirmedNone: "No current modem list", present: "In the last minute, from this computer", before: "Remembered, not seen right now",
    beforeOff: "The device memory is off", noNetwork: "It is not clear which network this is", learning: "Learning the network", fresh: "Not looked at yet", unclear: "On record; whether connected is not known", admin: "Only an administrator can see this", failed: "The memory could not be read",
  },
  own: "This computer", ownNote: "Your own device. Its addresses: {a}", ownNoAddress: "Your own device. Its address was not seen yet.", ownListed: "It is on the modem's list too.",
  review: {
    label: "Is there anything to look at?", none: "No device needs your attention right now. This does not show that the network is safe.",
    fresh: "new devices: {n}", unclear: "contradicting records: {n}", alerts: "devices with an alert: {n}", show: "Show",
  },
  fresh: {
    title: "A device that was not seen before was observed on your network.", titleMany: "{n} devices that were not seen before were observed on your network.",
    note: "Being new does not make it an attack; it may be a new phone or a guest's device. Nothing was blocked.", noteRandom: "A device with a private address may also be one that you know.",
    look: "Look at the device", seen: "I have seen it", tag: "New", first: "First seen: {t}", bell: "New devices",
  },
  filter: { label: "Show", all: "All", state: "By state", kind: "By kind", new: "New ones", known: "Ones I know", unfamiliar: "Ones I do not know", check: "To look at", traffic: "With traffic", noKind: "Kind not known" },
  noFilter: "No device matches this choice.", clear: "Show all",
  kind: { phone: "Phone", computer: "Computer", tablet: "Tablet", tv: "Smart television", printer: "Printer", router: "Gateway", smart_home: "Smart home device", other: "Other", unknown: "Not known" },
  kindNone: "Not enough evidence",
  map: {
    label: "Network map", tools: "Map controls", keys: "Move between devices with the arrow keys. Plus and minus zoom, zero shows the whole map.", zoomIn: "Zoom in", zoomOut: "Zoom out", centre: "Reset the layout", full: "Full screen", small: "Leave full screen",
    group: "{name}: {n} devices", groupTraffic: "traffic with {n} devices", groups: "Device groups", open: "Open the group", shut: "Close the group", internet: "Internet", addresses: "{n} addresses", closer: "Zoom in to read the names",
    lightIn: "Light: traffic arriving now", lightOut: "Light: traffic leaving now",
  },
  sort: { label: "Order", state: "By latest state", name: "By name", traffic: "By traffic", seen: "By last seen" },
  groupBy: { label: "Group", kind: "By kind", state: "By state" },
  way: { in: "From the device", out: "To the device", inShort: "in", outShort: "out" },
  detail: {
    tag: "Short identity", kind: "Kind", first: "First seen", firstOff: "The device memory is off", source: "Where it comes from", reliability: "How reliable is the identity?",
    changed: "The address of this device changed during monitoring; it is followed as the same device.", connections: "Connections with this computer", noConnections: "No open connection is seen right now.", port: "Port {p}",
    knownNote: "Alerts about a device you know are not silenced. Knowing it does not mean that it is safe.", known: "A device I know",
  },
  reliability: {
    hardware: "Good: it has a fixed hardware address", changing: "Weak: it uses a private address and may look different later", unclear: "Not clear: the sources disagree", address: "Weak: only a network address is known",
  },
  edit: {
    title: "Name, kind and note", name: "Name", kind: "Kind", known: "I know this device", note: "Note", save: "Save", saved: "Saved.", left: "At most {n} characters",
    off: "Turn the device memory on first to give names and notes.", none: "This record is not in the memory yet. You can name it once its hardware identity is seen.",
  },
  memory: {
    title: "Device memory", lead: "If you turn it on, AğNöbet keeps on this computer when each device was first and last seen, and the names and notes that you give. That is how it can notice a new device.",
    on: "On", off: "Off", damaged: "The old memory file could not be read and was set aside. A new memory was started.",
    failed: "The device memory could not be read. This does not mean that there is no new device.",
    needs: "To notice new devices, at least one of the further sources below must be on. Traffic alone does not identify a device.",
    learning: "This network is being learned. Devices seen in the first minutes do not count as new.",
    acks: { householdInformed: "I have told the people who use the network.", storedOnThisComputer: "I know that the records are kept on this computer." },
    enable: "Turn the memory on", pause: "Pause the memory", paused: "The memory is paused. Earlier records stay until you delete them or their time is up.", enabled: "The device memory is on.",
    notify: "Tell me when a new device is seen", notifyOn: "You will be told about new devices.", notifyOff: "You will no longer be told about new devices.",
    keep: "How long: devices without a name are deleted by themselves {a} days after they were last seen, those with a private address after {b} days, those you named or noted after {c} days. No raw address is kept.",
    private: "The records belong to your account only; no other user can see them.",
    past: "Remembered devices", pastNone: "No device is remembered yet.", here: "This network", elsewhere: "Another network", present: "seen right now", last: "Last seen: {t}", until: "Deleted: {t}", more: "Show {n} more records",
    open: "Edit", forget: "Forget", forgetAsk: "Delete the record of this device? If it is seen again it counts as new.", forgetAll: "Delete all records", forgetAllAsk: "Delete all device records, names and notes? This cannot be undone.", yes: "Delete", no: "Cancel", forgotten: "The record was deleted.", forgottenAll: "All records were deleted.",
    computer: "The memory can be turned on, paused and deleted only on the computer.",
  },
  nameless: "Device without a name",
  errors: {
    acknowledgement_required: "You need to confirm both statements.", invalid_input: "The information was not accepted. Check the fields.", device_name_invalid: "The name is too long or contains a character that cannot be used.",
    device_note_invalid: "The note is too long or contains a character that cannot be used.", device_not_found: "This record no longer exists.", local_evidence_unavailable: "The record could not be written to the disk. The change was not kept.",
  },
};

export const deviceLabels = { tr, en };
export type DeviceLabels = typeof tr;
