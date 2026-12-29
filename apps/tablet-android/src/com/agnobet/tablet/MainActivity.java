package com.agnobet.tablet;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Insets;
import android.graphics.Typeface;
import android.net.ConnectivityManager;
import android.net.NetworkCapabilities;
import android.net.Uri;
import android.net.http.SslError;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.text.method.DigitsKeyListener;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.view.inputmethod.EditorInfo;
import android.webkit.CookieManager;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.SslErrorHandler;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.security.cert.X509Certificate;
import java.util.Locale;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * AgNobet on the owner's tablet: the pages of the PC, full screen, over the owner's own Tailscale network.
 *
 * Added once with the 16 digits that the PC shows. After that a tap on the icon is enough: the application waits for the
 * PC, opens by itself and comes back by itself. Only the certificate seen while adding is accepted, and navigation never
 * leaves the PC's pages.
 */
public class MainActivity extends Activity {
    private static final String PREFS = "agnobet";
    private static final String TAILSCALE = "com.tailscale.ipn";
    private static final String HOME = "/live";
    private static final int ASK_AGAIN = 4000;
    private static final int CHECK_OPEN = 10000;
    private static final int LOST_AFTER = 2;
    private static final int BG = Color.rgb(9, 14, 26);
    private static final int FG = Color.rgb(238, 243, 251);
    private static final int MUTED = Color.rgb(173, 187, 209);
    private static final int ACCENT = Color.rgb(79, 232, 216);
    private static final int WARN = Color.rgb(255, 196, 115);

    private static final int AWAY = 60000;     // after this long the link is asked before old pages are shown again
    private static final String PAGE = "page";

    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService background = Executors.newSingleThreadExecutor();
    private final Runnable ask = this::look;
    private FrameLayout root;
    private WebView web;
    private Link link;       // null until the tablet was added
    private String pin;
    private String page;     // where to go on after a break
    private int turn;        // an answer of an earlier turn is dropped
    private int pairing;     // the same for adding, which goes on while another application is in front
    private long left;       // when the application went to the background; 0 while it is in front
    private View cover;      // hides pages that may be out of date until the PC has answered
    private Words words;
    private int misses;
    private boolean visible;
    private boolean adding;  // the code is being typed: nothing may replace that screen
    private TextView waitTitle;
    private TextView waitText;
    private Button waitButton;

    @Override
    @SuppressWarnings("deprecation")
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        words = Words.of(Locale.getDefault().getLanguage());
        String last = state == null ? null : state.getString(PAGE);
        page = last != null && last.startsWith("/") ? last : null;
        root = new FrameLayout(this);
        root.setBackgroundColor(BG);
        root.setOnApplyWindowInsetsListener((view, insets) -> {
            pad(insets);
            return insets.consumeSystemWindowInsets();
        });
        setContentView(root);
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        // Up to 2.0.0-rc.5 "host" and "pin" belonged to the Wi-Fi bridge, which no longer exists.
        String address = prefs.getString("computer", null);
        pin = prefs.getString("certificate", null);
        if (address == null || pin == null) {
            showSetup(null);
        } else {
            link = new Link(address, Link.PORT, pin);
            showWaiting();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        visible = true;
        misses = 0;
        if (web != null) {
            web.onResume();
            if (left != 0 && SystemClock.elapsedRealtime() - left > AWAY) {
                cover();
            }
        }
        left = 0;
        look();
    }

    @Override
    protected void onPause() {
        super.onPause();
        visible = false;
        left = SystemClock.elapsedRealtime();
        if (web != null) {
            web.onPause();
        }
        turn++;
        main.removeCallbacks(ask);
        CookieManager.getInstance().flush();
    }

    /** The place in the pages survives when Android ends the application in the background; nothing else is kept. */
    @Override
    protected void onSaveInstanceState(Bundle state) {
        super.onSaveInstanceState(state);
        keepPlace();
        state.putString(PAGE, page);
    }

    @Override
    protected void onDestroy() {
        turn++;
        pairing++;
        background.shutdownNow();
        destroyWeb();
        super.onDestroy();
    }

    // ------------------------------------------------------------------ adding the tablet
    private void showSetup(String problem) {
        turn++;
        pairing++;
        adding = true;
        main.removeCallbacks(ask);
        destroyWeb();
        LinearLayout box = column();
        box.addView(text(words.connectTitle, 26, FG, true));
        box.addView(text(words.connectHelp, 16, MUTED, false));
        TextView note = text(problem == null ? "" : problem, 16, WARN, false);
        note.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        note.setVisibility(problem == null ? View.GONE : View.VISIBLE);
        EditText code = codeField();
        Button connect = button(words.connect);
        connect.setOnClickListener(v -> pair(code, connect, note));
        code.setOnEditorActionListener((v, action, event) -> {
            connect.performClick();
            return true;
        });
        box.addView(code);
        box.addView(note);
        box.addView(connect);
        Button tailscale = quietButton(words.openTailscale);
        tailscale.setOnClickListener(v -> openTailscale());
        box.addView(tailscale);
        if (link != null && problem == null) {
            Button back = quietButton(words.cancel);
            back.setOnClickListener(v -> {
                showWaiting();
                look();
            });
            box.addView(back);
        }
        show(box);
        code.requestFocus();
    }

    private void pair(EditText field, Button connect, TextView note) {
        Link.Code code = Link.decode(field.getText());
        if (code == null) {
            say(note, Link.digits(field.getText()).length() < Link.CODE_LENGTH
                    ? words.codeShort : words.codeSlip);
            return;
        }
        // The PC's certificate is not known yet. On Tailscale the address alone proves which device answers.
        if (!onVpn()) {
            say(note, words.vpnFirst);
            return;
        }
        connect.setEnabled(false);
        connect.setText(words.connecting);
        note.setVisibility(View.GONE);
        final int mine = ++pairing;
        background.execute(() -> {
            Link first = new Link(code.address, Link.PORT, null);
            Link.Reply reply = first.pair(code.secret);
            main.post(() -> {
                if (mine != pairing) {
                    return;
                }
                if (reply == Link.Reply.READY) {
                    remember(code.address, first);
                    return;
                }
                connect.setEnabled(true);
                connect.setText(words.connect);
                say(note, reply == Link.Reply.CODE_WRONG
                        ? words.codeUsed
                        : reply == Link.Reply.OTHER_ACCOUNT
                        ? words.otherAccount
                        : words.unreachable);
            });
        });
    }

    private void remember(String address, Link first) {
        pin = first.certificate;
        link = new Link(address, Link.PORT, pin);
        page = null;
        getSharedPreferences(PREFS, MODE_PRIVATE).edit().clear()
                .putString("computer", address).putString("certificate", pin).apply();
        CookieManager cookies = CookieManager.getInstance();
        cookies.setAcceptCookie(true);
        cookies.setCookie(link.origin, first.cookie, done -> {
            cookies.flush();
            showWaiting();
            look();
        });
    }

    // ------------------------------------------------------------------ waiting for the PC
    private void showWaiting() {
        adding = false;
        pairing++;
        destroyWeb();
        LinearLayout box = column();
        box.setGravity(Gravity.CENTER);
        ProgressBar bar = new ProgressBar(this);
        bar.getIndeterminateDrawable().setTint(ACCENT);
        box.addView(bar, new LinearLayout.LayoutParams(dp(48), dp(48)));
        waitTitle = text(words.waitTitle, 24, FG, true);
        waitTitle.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        waitText = text("", 16, MUTED, false);
        waitButton = button(words.openTailscale);
        waitButton.setOnClickListener(v -> openTailscale());
        waitButton.setVisibility(View.GONE);
        Button again = quietButton(words.newCode);
        again.setOnClickListener(v -> showSetup(null));
        for (TextView t : new TextView[] {waitTitle, waitText}) {
            t.setGravity(Gravity.CENTER);
        }
        box.addView(waitTitle);
        box.addView(waitText);
        box.addView(waitButton);
        box.addView(again);
        show(box);
    }

    private void explain(Link.Reply reply) {
        if (waitTitle == null || misses < 2 && reply == Link.Reply.WAIT) {
            return;     // the first moments need no explanation
        }
        boolean vpn = onVpn();
        waitButton.setVisibility(vpn ? View.GONE : View.VISIBLE);
        if (reply == Link.Reply.OTHER_ACCOUNT) {
            waitTitle.setText(words.accountTitle);
            waitText.setText(words.accountText);
        } else if (!vpn) {
            waitTitle.setText(words.vpnTitle);
            waitText.setText(words.vpnText);
        } else {
            waitTitle.setText(words.offTitle);
            waitText.setText(words.offText);
        }
    }

    /** Asks the PC while the application is on the screen: often while waiting, now and then while the pages are open. */
    private void look() {
        main.removeCallbacks(ask);
        if (link == null || adding || !visible) {
            return;
        }
        final int mine = ++turn;
        final Link asked = link;
        final String cookies = CookieManager.getInstance().getCookie(asked.origin);
        background.execute(() -> {
            Link.Reply reply = asked.look(cookies);
            main.post(() -> {
                if (mine == turn && visible) {
                    answer(reply);
                }
            });
        });
    }

    private void answer(Link.Reply reply) {
        switch (reply) {
            case READY:
                misses = 0;
                if (web == null) {
                    showWeb();
                }
                uncover();
                break;
            case NOT_PAIRED:
                showSetup(words.removed);
                return;
            case OTHER_COMPUTER:
                showSetup(words.changed);
                return;
            default:
                misses++;
                if (web != null && (cover != null || misses >= LOST_AFTER)) {
                    showWaiting();
                }
                explain(reply);
        }
        main.postDelayed(ask, web == null || misses > 0 ? ASK_AGAIN : CHECK_OPEN);
    }

    /** The pages stay as they were left, what was typed included, but are not seen before the PC has answered. */
    private void cover() {
        uncover();
        FrameLayout over = new FrameLayout(this);
        over.setBackgroundColor(BG);
        over.setClickable(true);
        over.setContentDescription(words.checking);
        over.setAccessibilityLiveRegion(View.ACCESSIBILITY_LIVE_REGION_POLITE);
        ProgressBar bar = new ProgressBar(this);
        bar.getIndeterminateDrawable().setTint(ACCENT);
        over.addView(bar, new FrameLayout.LayoutParams(dp(48), dp(48), Gravity.CENTER));
        web.setVisibility(View.INVISIBLE);
        root.addView(over, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        cover = over;
    }

    private void uncover() {
        if (cover != null) {
            root.removeView(cover);
            cover = null;
        }
        if (web != null) {
            web.setVisibility(View.VISIBLE);
        }
    }

    /** Whether the tablet's traffic goes through a VPN, which Tailscale is for Android. */
    private boolean onVpn() {
        ConnectivityManager manager = getSystemService(ConnectivityManager.class);
        NetworkCapabilities can = manager.getNetworkCapabilities(manager.getActiveNetwork());
        return can != null && can.hasTransport(NetworkCapabilities.TRANSPORT_VPN);
    }

    private void openTailscale() {
        Intent open = getPackageManager().getLaunchIntentForPackage(TAILSCALE);
        try {
            startActivity(open != null ? open
                    : new Intent(Intent.ACTION_VIEW, Uri.parse("market://details?id=" + TAILSCALE)));
        } catch (ActivityNotFoundException e) {
            Toast.makeText(this, words.noTailscale, Toast.LENGTH_LONG).show();
        }
    }

    // ------------------------------------------------------------------ the pages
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
        CookieManager.getInstance().setAcceptThirdPartyCookies(web, false);
        web.setWebViewClient(new Pages());
        web.setDownloadListener((url, agent, disposition, type, length) ->
                Toast.makeText(this, words.filesOnPc, Toast.LENGTH_LONG).show());
        show(web);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        systemBars(false);
        web.loadUrl(link.origin + (page == null ? HOME : page));
    }

    private boolean ours(Uri url) {
        return link != null && link.origin.equals(url.getScheme() + "://" + url.getHost() + ":" + url.getPort());
    }

    private final class Pages extends WebViewClient {
        @Override
        public void onReceivedSslError(WebView view, SslErrorHandler handler, SslError error) {
            try {
                X509Certificate shown = error.getCertificate().getX509Certificate();
                if (shown != null && ours(Uri.parse(error.getUrl())) && Link.fingerprint(shown).equals(pin)) {
                    handler.proceed();
                    return;
                }
            } catch (java.security.cert.CertificateException e) {
                // refused below
            }
            handler.cancel();
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            return !ours(request.getUrl());
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            Uri at = Uri.parse(url);
            if (view == web && ours(at) && at.getPath() != null) {
                page = at.getPath();
            }
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) {
                interrupted(view);
            }
        }

        @Override
        public void onReceivedHttpError(WebView view, WebResourceRequest request, WebResourceResponse reply) {
            int status = reply.getStatusCode();
            if (request.isForMainFrame() && (status == 401 || status == 403 || status >= 500)) {
                interrupted(view);
            }
        }

        /** Android may end the browser's process to free memory. Without this answer the whole application would crash. */
        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            interrupted(view);
            return true;
        }

        private void interrupted(WebView view) {
            // Not from inside the browser's own call: the view is about to go away.
            main.post(() -> {
                if (view == web) {
                    showWaiting();
                    main.removeCallbacks(ask);
                    main.postDelayed(ask, ASK_AGAIN);
                }
            });
        }
    }

    // ------------------------------------------------------------------ the window
    private void show(View content) {
        root.removeAllViews();
        root.addView(content, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
    }

    /** With the keyboard open or in a small window the column can be taller than the screen. */
    private void show(LinearLayout column) {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.addView(column, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER_HORIZONTAL));
        show((View) scroll);
    }

    /** The pages change their address without loading, so the browser is asked and not only the last finished load. */
    private void keepPlace() {
        String url = web == null ? null : web.getUrl();
        if (url != null && ours(Uri.parse(url))) {
            page = Uri.parse(url).getPath();
        }
    }

    private void destroyWeb() {
        waitTitle = null;
        uncover();
        if (web == null) {
            return;
        }
        keepPlace();
        WebView old = web;
        web = null;
        root.removeView(old);
        old.destroy();
        getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        systemBars(true);
    }

    @SuppressWarnings("deprecation")
    private void systemBars(boolean shown) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController bars = getWindow().getInsetsController();
            if (bars != null && shown) {
                bars.show(WindowInsets.Type.systemBars());
            } else if (bars != null) {
                bars.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                bars.hide(WindowInsets.Type.systemBars());
            }
        } else {
            getWindow().getDecorView().setSystemUiVisibility(shown ? View.SYSTEM_UI_FLAG_VISIBLE
                    : View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION);
        }
    }

    /** Keeps the content clear of bars, of a camera cut-out and of the keyboard. */
    @SuppressWarnings("deprecation")
    private void pad(WindowInsets insets) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            Insets in = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
            root.setPadding(in.left, in.top, in.right, in.bottom);
        } else {
            root.setPadding(insets.getSystemWindowInsetLeft(), insets.getSystemWindowInsetTop(),
                    insets.getSystemWindowInsetRight(), insets.getSystemWindowInsetBottom());
        }
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus && web != null) {
            systemBars(false);
        }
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

    // ------------------------------------------------------------------ parts
    /** A column that stays readable: never wider than 616 dp, also after the tablet was turned. */
    private LinearLayout column() {
        LinearLayout box = new LinearLayout(this) {
            @Override
            protected void onMeasure(int width, int height) {
                int widest = Math.min(MeasureSpec.getSize(width), dp(616));
                super.onMeasure(MeasureSpec.makeMeasureSpec(widest, MeasureSpec.EXACTLY), height);
            }
        };
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(dp(28), dp(48), dp(28), dp(32));
        return box;
    }

    private void say(TextView note, String words) {
        note.setText(words);
        note.setVisibility(View.VISIBLE);
    }

    private TextView text(String value, int sp, int color, boolean bold) {
        TextView t = new TextView(this);
        t.setText(value);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setLineSpacing(dp(3), 1f);
        t.setPadding(0, dp(8), 0, dp(8));
        if (bold) {
            t.setTypeface(Typeface.DEFAULT_BOLD);
        }
        return t;
    }

    /** Shows the digits in groups of four, as on the PC, wherever the cursor is. */
    private EditText codeField() {
        EditText e = new EditText(this);
        e.setHint("0000 0000 0000 0000");
        e.setContentDescription(words.codeLabel);
        e.setHintTextColor(Color.rgb(105, 124, 152));
        e.setTextColor(FG);
        e.setTextSize(28);
        e.setTypeface(Typeface.MONOSPACE);
        e.setInputType(InputType.TYPE_CLASS_NUMBER);
        e.setKeyListener(DigitsKeyListener.getInstance("0123456789 "));
        e.setImeOptions(EditorInfo.IME_ACTION_GO | EditorInfo.IME_FLAG_NO_EXTRACT_UI);
        e.setSingleLine(true);
        e.addTextChangedListener(new TextWatcher() {
            private boolean busy;

            @Override
            public void beforeTextChanged(CharSequence s, int start, int count, int after) {
            }

            @Override
            public void onTextChanged(CharSequence s, int start, int before, int count) {
            }

            @Override
            public void afterTextChanged(Editable s) {
                if (busy) {
                    return;
                }
                String all = Link.digits(s);
                String shown = Link.grouped(all.length() > Link.CODE_LENGTH ? all.substring(0, Link.CODE_LENGTH) : all);
                if (shown.contentEquals(s)) {
                    return;
                }
                int before = Link.digits(s.subSequence(0, Math.max(0, e.getSelectionStart()))).length();
                busy = true;
                s.replace(0, s.length(), shown);
                busy = false;
                e.setSelection(Math.min(shown.length(), before + Math.max(0, before - 1) / 4));
            }
        });
        return e;
    }

    private Button button(String value) {
        Button b = new Button(this);
        b.setText(value);
        b.setTextSize(17);
        b.setAllCaps(false);
        b.setTextColor(Color.rgb(3, 21, 24));
        b.setBackgroundColor(ACCENT);
        LinearLayout.LayoutParams place = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, dp(56));
        place.topMargin = dp(20);
        b.setLayoutParams(place);
        return b;
    }

    private Button quietButton(String value) {
        Button b = button(value);
        b.setTextColor(MUTED);
        b.setBackgroundColor(Color.TRANSPARENT);
        return b;
    }

    private int dp(int v) {
        return Math.round(v * getResources().getDisplayMetrics().density);
    }
}
