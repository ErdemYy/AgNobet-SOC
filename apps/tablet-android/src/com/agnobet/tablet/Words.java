package com.agnobet.tablet;

/**
 * The sentences of the tablet application, in Turkish and English. It follows the language of the tablet: the pages of
 * the PC, which have a language switch of their own, are not there yet when these are needed. Uses nothing of Android.
 */
final class Words {
    final String connectTitle;
    final String connectHelp;
    final String connect;
    final String connecting;
    final String openTailscale;
    final String cancel;
    final String newCode;
    final String codeLabel;
    final String codeShort;
    final String codeSlip;
    final String codeUsed;
    final String vpnFirst;
    final String otherAccount;
    final String unreachable;
    final String waitTitle;
    final String checking;
    final String accountTitle;
    final String accountText;
    final String vpnTitle;
    final String vpnText;
    final String offTitle;
    final String offText;
    final String removed;
    final String changed;
    final String noTailscale;
    final String filesOnPc;

    private Words(boolean tr) {
        connectTitle = tr ? "Bilgisayarınıza bağlanın"
                : "Connect to your computer";
        connectHelp = tr ? "Bilgisayarda AğNöbet'i açın. Yönetim → Tablet bağlantısı sayfasında Tablet ekle'ye basın ve çıkan 16 rakamı buraya yazın."
                : "Open AğNöbet on the computer. On the page Administration → Tablet connection press Add tablet and type the 16 digits here.";
        connect = tr ? "Bağlan"
                : "Connect";
        connecting = tr ? "Bağlanıyor…"
                : "Connecting…";
        openTailscale = tr ? "Tailscale'i aç"
                : "Open Tailscale";
        cancel = tr ? "Vazgeç"
                : "Cancel";
        newCode = tr ? "Yeni kod gir"
                : "Enter a new code";
        codeLabel = tr ? "16 rakamlık kod"
                : "Code of 16 digits";
        codeShort = tr ? "Kod 16 rakam olmalı."
                : "The code must have 16 digits.";
        codeSlip = tr ? "Kodda bir rakam yanlış. Bilgisayardaki kodla karşılaştırın."
                : "One digit of the code is wrong. Compare it with the code on the computer.";
        codeUsed = tr ? "Kodun süresi dolmuş veya kod kullanılmış. Bilgisayardan yeni kod alın."
                : "The code has expired or was used already. Get a new code from the computer.";
        vpnFirst = tr ? "Bu tablette Tailscale kapalı. Önce onu açın, sonra yeniden Bağlan'a basın."
                : "Tailscale is off on this tablet. Turn it on first, then press Connect again.";
        otherAccount = tr ? "Bu tablet, bilgisayardakinden farklı bir Tailscale hesabında. İkisinde de aynı hesapla girin."
                : "This tablet uses another Tailscale account than the computer. Sign in with the same account on both.";
        unreachable = tr ? "Bilgisayara ulaşılamadı. AğNöbet'in ve Tailscale'in bilgisayarda açık olduğuna bakın."
                : "The computer could not be reached. Check that AğNöbet and Tailscale are open on the computer.";
        waitTitle = tr ? "Bilgisayara bağlanılıyor"
                : "Connecting to the computer";
        checking = tr ? "Bağlantı denetleniyor"
                : "Checking the connection";
        accountTitle = tr ? "Tailscale hesabı farklı"
                : "Another Tailscale account";
        accountText = tr ? "Tablette ve bilgisayarda aynı Tailscale hesabıyla girin. Bu ekran sonra kendiliğinden devam eder."
                : "Sign in with the same Tailscale account on the tablet and the computer. This screen then goes on by itself.";
        vpnTitle = tr ? "Tailscale kapalı"
                : "Tailscale is off";
        vpnText = tr ? "Bu tablette Tailscale'i açın. Bu ekran sonra kendiliğinden devam eder."
                : "Turn Tailscale on on this tablet. This screen then goes on by itself.";
        offTitle = tr ? "Bilgisayar bekleniyor"
                : "Waiting for the computer";
        offText = tr ? "Bilgisayarda AğNöbet'i açın. Bu ekran sonra kendiliğinden devam eder."
                : "Open AğNöbet on the computer. This screen then goes on by itself.";
        removed = tr ? "Bu tabletin bağlantısı kaldırılmış. Bilgisayardan yeni kod alın."
                : "This tablet was removed. Get a new code from the computer.";
        changed = tr ? "Bilgisayarın kimliği değişmiş, bu yüzden bağlanılmadı. AğNöbet'i yeniden kurduysanız yeni kod alın."
                : "The computer's identity has changed, so no connection was made. If you installed AğNöbet again, get a new code.";
        noTailscale = tr ? "Tailscale bulunamadı. Uygulama mağazasından kurun."
                : "Tailscale was not found. Install it from the app store.";
        filesOnPc = tr ? "Dosyalar bilgisayarda indirilir."
                : "Files are downloaded on the computer.";
    }

    /** Turkish on a Turkish tablet, English on any other. */
    static Words of(String language) {
        return new Words("tr".equals(language));
    }
}
