import sys, msilib
db = msilib.OpenDatabase(sys.argv[1], msilib.MSIDBOPEN_READONLY)
def q(sql):
    try:
        v = db.OpenView(sql); v.Execute(None); out = []
        while True:
            try: r = v.Fetch()
            except msilib.MSIError: break
            if r is None: break
            out.append(" | ".join((r.GetString(i) or "") for i in range(1, r.GetFieldCount() + 1)))
        v.Close(); return out
    except msilib.MSIError as e:
        return [f"<{e}>"]
print("tables:", ", ".join(sorted(q("SELECT Name FROM _Tables"))))
for row in q("SELECT Property, Value FROM Property"):
    if row.split(" | ")[0] in ("ProductName","ProductVersion","Manufacturer","ALLUSERS","ProductCode","UpgradeCode","MSIINSTALLPERUSER","ARPNOMODIFY","WIXUI_INSTALLDIR","INSTALLFOLDER","INSTALLDIR"):
        print("prop", row)
for t, sql in [("ServiceInstall","SELECT * FROM ServiceInstall"),("ServiceControl","SELECT * FROM ServiceControl"),
               ("CustomAction","SELECT * FROM CustomAction"),("Environment","SELECT * FROM Environment"),
               ("Shortcut","SELECT Shortcut, Directory_, Name FROM Shortcut"),("Directory","SELECT Directory, Directory_Parent, DefaultDir FROM Directory"),
               ("Registry","SELECT Root, Key, Name, Value FROM Registry")]:
    rows = q(sql); print(f"== {t} ({len(rows)})"); [print("  ", r) for r in rows[:40]]
files = q("SELECT FileName FROM File"); print("== File count", len(files))
print("== driver/capture-ish:", [f for f in files if any(k in f.lower() for k in (".sys", ".inf", ".cat", "npcap", "windivert", "wpcap", "packet.dll"))])
print("== exe:", [f for f in files if f.lower().endswith(".exe") or "|suricata" in f.lower()][:20])
