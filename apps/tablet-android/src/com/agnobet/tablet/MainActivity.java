package com.agnobet.tablet;

import android.app.Activity;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.CookieManager;
import android.webkit.SslErrorHandler;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.security.MessageDigest;
import java.security.cert.X509Certificate;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * AgNobet tablet viewer.
 *
 * Shows the PC's SOC interface through the read-only tablet bridge on the owner's private Wi-Fi. The bridge uses a
 * self-signed certificate; this app accepts it only if its SHA-256 fingerprint starts with the certificate code the
 * admin typed from the PC screen (16 hex digits). Anything else is refused, and navigation never leaves the bridge.
 */
public class MainActivity extends Activity {
    private static final String PREFS = "agnobet";
    private static final int DEFAULT_PORT = 47643;
    private static final String HOME = "/command-center";
    private static final Pattern ADDRESS = Pattern.compile("^(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})\\.(\\d{1,3})(?::(\\d{1,5}))?$");
    private static final int BG = Color.rgb(7, 12, 20);
    private static final int FG = Color.rgb(238, 243, 248);
    private static final int MUTED = Color.rgb(169, 196, 207);
    private static final int ACCENT = Color.rgb(55, 198, 223);

    private WebView web;
    private String host;   // a.b.c.d:port
    private String pin;    // 16 lowercase hex digits

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        host = prefs.getString("host", null);
        pin = prefs.getString("pin", null);
        if (host == null || pin == null) {
            showSetup(null);
        } else {
            showWeb();
        }
    }

    // ------------------------------------------------------------------ setup
    private void showSetup(String problem) {
        destroyWeb();
        LinearLayout box = column();
        box.addView(text("AğNöbet tablet kurulumu", 26, FG, true));
        box.addView(text("Bilgisayarda Ayarlar → Tablet ile takip sayfasında köprüyü açın. Orada görünen adresi ve "
                + "sertifika kodunu buraya girin. Tablet ve bilgisayar aynı Wi-Fi ağında olmalıdır.", 15, MUTED, false));
        if (problem != null) {
            box.addView(text(problem, 15, Color.rgb(255, 138, 138), false));
        }
        final EditText address = field("Adres, örn. 192.168.1.20:47643", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_URI);
        final EditText code = field("Sertifika kodu, örn. A1B2-C3D4-E5F6-0718", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS);
        if (host != null) {
            address.setText(host);
        }
        box.addView(label("Bilgisayardaki adres"));
        box.addView(address);
        box.addView(label("Sertifika kodu"));
        box.addView(code);
        Button connect = button("Bağlan");
        connect.setOnClickListener(v -> {
            String h = normaliseAddress(address.getText().toString());
            String p = code.getText().toString().replaceAll("[^0-9A-Fa-f]", "").toLowerCase(Locale.ROOT);
            if (h == null) {
                showSetup("Adres geçersiz: yalnız özel ağ adresi kabul edilir (10.x, 172.16–31.x, 192.168.x).");
                return;
            }
            if (p.length() != 16) {
                showSetup("Sertifika kodu 16 karakter olmalıdır (ör. A1B2-C3D4-E5F6-0718).");
                return;
            }
            getSharedPreferences(PREFS, MODE_PRIVATE).edit().putString("host", h).putString("pin", p).apply();
            host = h;
            pin = p;
            showWeb();
        });
        box.addView(connect);
        ScrollView scroll = new ScrollView(this);
        scroll.setBackgroundColor(BG);
        scroll.addView(box);
        setContentView(scroll);
    }

    /** Private IPv4 (RFC 1918) with an optional port; returns "a.b.c.d:port" or null. */
    static String normaliseAddress(String raw) {
        String value = raw.trim().replaceFirst("^https?://", "").replaceAll("/.*$", "");
        Matcher m = ADDRESS.matcher(value);
        if (!m.matches()) {
            return null;
        }
        int[] o = new int[4];
        for (int i = 0; i < 4; i++) {
            o[i] = Integer.parseInt(m.group(i + 1));
            if (o[i] > 255) {
                return null;
            }
        }
        boolean lan = o[0] == 10 || (o[0] == 172 && o[1] >= 16 && o[1] <= 31) || (o[0] == 192 && o[1] == 168);
        int port = m.group(5) == null ? DEFAULT_PORT : Integer.parseInt(m.group(5));
        if (!lan || port < 1 || port > 65535) {
            return null;
        }
        return o[0] + "." + o[1] + "." + o[2] + "." + o[3] + ":" + port;
    }

    // ------------------------------------------------------------------ viewer
    private void showWeb() {
        destroyWeb();
        web = new WebView(this);
        web.setBackgroundColor(BG);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        s.setSupportMultipleWindows(false);
        s.setJavaScriptCanOpenWindowsAutomatically(false);
        s.setUseWideViewPort(true);
        s.setLoadWithOverviewMode(true);
        CookieManager.getInstance().setAcceptCookie(true);
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.setWebViewClient(new Pinned());
        setContentView(web);
        hideSystemBars();
        web.loadUrl("https://" + host + HOME);
    }

    private final class Pinned extends WebViewClient {
        @Override
        public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
            try {
                Uri url = Uri.parse(error.getUrl());
                X509Certificate cert = error.getCertificate().getX509Certificate();
                if (cert != null && host.equals(url.getHost() + ":" + url.getPort())) {
                    String fp = hex(MessageDigest.getInstance("SHA-256").digest(cert.getEncoded()));
                    if (fp.startsWith(pin)) {
                        handler.proceed();
                        return;
                    }
                }
            } catch (Exception ignored) {
                // fall through to refuse
            }
            handler.cancel();
            showProblem("Sertifika eşleşmedi. Bilgisayardaki sertifika kodunu kontrol edin; başka bir cihaz araya "
                    + "girmiş olabilir. Bağlantı kurulmadı.");
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri url = request.getUrl();
            boolean same = "https".equals(url.getScheme()) && host.equals(url.getHost() + ":" + url.getPort());
            return !same;  // never leave the bridge
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) {
                showProblem("Bilgisayara ulaşılamadı. AğNöbet açık mı, köprü açık mı ve tablet aynı Wi-Fi ağında mı?");
            }
        }
    }

    private void showProblem(String message) {
        destroyWeb();
        LinearLayout box = column();
        box.addView(text("Bağlantı yok", 24, FG, true));
        box.addView(text(message, 16, MUTED, false));
        Button retry = button("Tekrar dene");
        retry.setOnClickListener(v -> showWeb());
        Button change = button("Adresi / sertifika kodunu değiştir");
        change.setOnClickListener(v -> showSetup(null));
        box.addView(retry);
        box.addView(change);
        box.setBackgroundColor(BG);
        setContentView(box);
    }

    // ------------------------------------------------------------------ helpers
    static String hex(byte[] bytes) {
        StringBuilder sb = new StringBuilder();
        for (byte b : bytes) {
            sb.append(String.format(Locale.ROOT, "%02x", b));
        }
        return sb.toString();
    }

    private void destroyWeb() {
        if (web != null) {
            ViewGroup parent = (ViewGroup) web.getParent();
            if (parent != null) {
                parent.removeView(web);
            }
            web.destroy();
            web = null;
        }
    }

    @SuppressWarnings("deprecation")
    private void hideSystemBars() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_LAYOUT_STABLE);
    }

    private LinearLayout column() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = dp(32);
        box.setPadding(pad, pad, pad, pad);
        box.setGravity(Gravity.CENTER_HORIZONTAL);
        box.setBackgroundColor(BG);
        return box;
    }

    private TextView text(String value, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setPadding(0, dp(8), 0, dp(8));
        if (bold) {
            t.setTypeface(Typeface.DEFAULT_BOLD);
        }
        t.setMaxWidth(dp(560));
        return t;
    }

    private TextView label(String value) {
        TextView t = text(value, 13, MUTED, false);
        t.setPadding(0, dp(16), 0, dp(4));
        return t;
    }

    private EditText field(String hint, int type) {
        EditText e = new EditText(this);
        e.setHint(hint);
        e.setHintTextColor(Color.rgb(124, 150, 162));
        e.setTextColor(FG);
        e.setTextSize(20);
        e.setInputType(type);
        e.setSingleLine(true);
        e.setMinWidth(dp(420));
        return e;
    }

    private Button button(String value) {
        Button b = new Button(this);
        b.setText(value);
        b.setAllCaps(false);
        b.setTextColor(Color.rgb(6, 20, 27));
        b.setBackgroundColor(ACCENT);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(420), ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(20);
        b.setLayoutParams(lp);
        return b;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus && web != null) {
            hideSystemBars();
        }
    }

    @Override
    protected void onPause() {
        super.onPause();
        CookieManager.getInstance().flush();
    }

    @Override
    @SuppressWarnings("deprecation")
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }

    @Override
    protected void onDestroy() {
        destroyWeb();
        super.onDestroy();
    }
}
