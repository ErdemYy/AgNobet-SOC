package com.agnobet.tablet;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.Proxy;
import java.net.URL;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SSLContext;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;

/**
 * The tablet's side of deploy/professional-live/tablet_link.py. Nothing of Android is used here, so that the same class
 * is tested on the PC against the real link (deploy/professional-live/test_tablet_app.py).
 */
final class Link {
    static final int PORT = 47643;
    static final int CODE_LENGTH = 16;
    private static final String DEVICE_COOKIE = "__Host-agnobet_tablet=";
    private static final int TAILNET = 0x64400000;       // 100.64.0.0/10
    private static final int TAILNET_SIZE = 1 << 22;
    private static final int LONGEST_REPLY = 16 * 1024;

    /** What the PC says. WAIT: it is off, starting, or not reachable at the moment; asking again is all that is needed. */
    enum Reply { READY, WAIT, NOT_PAIRED, CODE_WRONG, OTHER_ACCOUNT, OTHER_COMPUTER }

    /** The code of the PC: where it is, and the one-time number that is sent there. */
    static final class Code {
        final String address;
        final String secret;

        private Code(String address, String secret) {
            this.address = address;
            this.secret = secret;
        }
    }

    // ------------------------------------------------------------------ the code
    static String digits(CharSequence typed) {
        return typed.toString().replaceAll("[^0-9]", "");
    }

    /** "2384 9961 2345 6783": the way the PC shows it. */
    static String grouped(String digits) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < digits.length(); i++) {
            if (i > 0 && i % 4 == 0) {
                out.append(' ');
            }
            out.append(digits.charAt(i));
        }
        return out.toString();
    }

    /** Null when a digit is missing or wrong (Luhn check digit), before anything is sent. */
    static Code decode(CharSequence typed) {
        String all = digits(typed);
        if (all.length() != CODE_LENGTH) {
            return null;
        }
        int sum = 0;
        for (int i = 0; i < CODE_LENGTH; i++) {
            int n = all.charAt(CODE_LENGTH - 1 - i) - '0';
            if (i % 2 == 1) {
                n *= 2;
            }
            sum += n > 9 ? n - 9 : n;
        }
        int place = Integer.parseInt(all.substring(0, 7));
        if (sum % 10 != 0 || place >= TAILNET_SIZE) {
            return null;
        }
        int a = TAILNET + place;
        String address = (a >>> 24) + "." + (a >>> 16 & 255) + "." + (a >>> 8 & 255) + "." + (a & 255);
        return new Code(address, all.substring(7, 15));
    }

    // ------------------------------------------------------------------ the connection
    final String origin;
    /** SHA-256 of the PC's certificate; null only while the code is sent for the first time. */
    private final String pin;
    /** After {@link #pair}: the certificate and the cookie to keep. */
    String certificate;
    String cookie;
    private volatile boolean stranger;

    Link(String address, int port, String pin) {
        this.origin = "https://" + address + ":" + port;
        this.pin = pin;
    }

    /** Sends the one-time number. READY: {@link #certificate} and {@link #cookie} are set. */
    Reply pair(String secret) {
        try {
            HttpsURLConnection c = open("/__tablet/pair");
            try {
                byte[] body = ("code=" + secret).getBytes(StandardCharsets.US_ASCII);
                c.setRequestMethod("POST");
                c.setDoOutput(true);
                c.setRequestProperty("Content-Type", "application/x-www-form-urlencoded");
                c.getOutputStream().write(body);
                int status = c.getResponseCode();
                if (status != 303) {
                    return refusal(status, text(c));
                }
                for (Map.Entry<String, List<String>> header : c.getHeaderFields().entrySet()) {
                    if ("Set-Cookie".equalsIgnoreCase(header.getKey())) {
                        for (String value : header.getValue()) {
                            if (value.startsWith(DEVICE_COOKIE)) {
                                cookie = value;
                            }
                        }
                    }
                }
                return cookie == null ? Reply.WAIT : Reply.READY;
            } finally {
                c.disconnect();
            }
        } catch (IOException | GeneralSecurityException e) {
            return stranger ? Reply.OTHER_COMPUTER : Reply.WAIT;
        }
    }

    /** Whether the pages can be opened now. `cookies` as the browser would send them, or null. */
    Reply look(String cookies) {
        try {
            HttpsURLConnection c = open("/api/v1/auth/session");
            try {
                if (cookies != null) {
                    c.setRequestProperty("Cookie", cookies);
                }
                int status = c.getResponseCode();
                return status == 200 ? Reply.READY : refusal(status, text(c));
            } finally {
                c.disconnect();
            }
        } catch (IOException | GeneralSecurityException e) {
            return stranger ? Reply.OTHER_COMPUTER : Reply.WAIT;
        }
    }

    private static Reply refusal(int status, String text) {
        if (status == 401 && text.contains("\"tablet_not_paired\"")) {
            return Reply.NOT_PAIRED;
        }
        if (status == 401 && text.contains("\"code_invalid\"")) {
            return Reply.CODE_WRONG;
        }
        return status == 403 && text.contains("\"not_your_device\"") ? Reply.OTHER_ACCOUNT : Reply.WAIT;
    }

    private HttpsURLConnection open(String path) throws IOException, GeneralSecurityException {
        stranger = false;
        SSLContext context = SSLContext.getInstance("TLS");
        context.init(null, new TrustManager[] {new Pinned()}, null);
        HttpsURLConnection c = (HttpsURLConnection) new URL(origin + path).openConnection(Proxy.NO_PROXY);
        c.setSSLSocketFactory(context.getSocketFactory());
        // The PC is known by its certificate, not by a name that somebody else vouches for.
        c.setHostnameVerifier((name, session) -> true);
        c.setConnectTimeout(6000);
        c.setReadTimeout(15000);
        c.setInstanceFollowRedirects(false);
        c.setUseCaches(false);
        c.setRequestProperty("Connection", "close");
        return c;
    }

    private static String text(HttpsURLConnection c) throws IOException {
        InputStream in = c.getErrorStream();
        if (in == null) {
            return "";
        }
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] part = new byte[2048];
        for (int n; out.size() < LONGEST_REPLY && (n = in.read(part)) > 0; ) {
            out.write(part, 0, n);
        }
        return out.toString("UTF-8");
    }

    static String fingerprint(X509Certificate certificate) throws CertificateException {
        try {
            StringBuilder out = new StringBuilder();
            for (byte b : MessageDigest.getInstance("SHA-256").digest(certificate.getEncoded())) {
                out.append(String.format(Locale.ROOT, "%02x", b));
            }
            return out.toString();
        } catch (GeneralSecurityException e) {
            throw new CertificateException(e);
        }
    }

    /**
     * Accepts one certificate only. The first time there is none to compare with; the caller then makes sure that the
     * tablet is on Tailscale, which itself proves which device answers at the address.
     */
    private final class Pinned implements X509TrustManager {
        @Override
        public void checkServerTrusted(X509Certificate[] chain, String type) throws CertificateException {
            String shown = fingerprint(chain[0]);
            if (pin != null && !pin.equals(shown)) {
                stranger = true;
                throw new CertificateException("not the paired computer");
            }
            certificate = shown;
        }

        @Override
        public void checkClientTrusted(X509Certificate[] chain, String type) throws CertificateException {
            throw new CertificateException("not used");
        }

        @Override
        public X509Certificate[] getAcceptedIssuers() {
            return new X509Certificate[0];
        }
    }
}
