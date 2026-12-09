import sys, msilib
db = msilib.OpenDatabase(sys.argv[1], msilib.MSIDBOPEN_READONLY)
def q(sql):
    v = db.OpenView(sql); v.Execute(None); out = []
    while True:
        try: r = v.Fetch()
        except msilib.MSIError: break
        if r is None: break
        out.append(" | ".join((r.GetString(i) or "") for i in range(1, r.GetFieldCount() + 1)))
    return out
print("Registry:", q("SELECT `Root`, `Key`, `Name`, `Value` FROM `Registry`"))
print("ExecSeq:", [r for r in q("SELECT `Action`, `Condition`, `Sequence` FROM `InstallExecuteSequence`")])
print("Features:", q("SELECT `Feature`, `Title`, `Level` FROM `Feature`"))
print("Shortcut targets:", q("SELECT `Shortcut`, `Target` FROM `Shortcut`"))
print("Files:", [r.split("|")[-1] for r in q("SELECT `FileName` FROM `File`")])
print("Component of windivert:", q("SELECT `File`, `Component_` FROM `File`"))
