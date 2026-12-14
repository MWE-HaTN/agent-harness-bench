"""Phân tích TĨNH một file (không thực thi). In báo cáo văn bản gọn cho model đọc.
python triage.py <file> [số_chuỗi_tối_đa]"""
import base64, collections, hashlib, math, os, re, sys, zipfile

path = sys.argv[1]
SMAX = int(sys.argv[2]) if len(sys.argv) > 2 else 150
data = open(path, "rb").read()
out = []
P = out.append


def entropy(b):
    if not b:
        return 0.0
    c = collections.Counter(b)
    return -sum(v / len(b) * math.log2(v / len(b)) for v in c.values())


P(f"== Tổng quan\nkích thước: {len(data)} byte")
for n in ("md5", "sha1", "sha256"):
    P(f"{n}: {hashlib.new(n, data).hexdigest()}")
try:
    import magic
    P("loại: " + magic.from_buffer(data[:65536]))
except Exception as e:
    P(f"loại: (không xác định: {e})")
P(f"entropy toàn file: {entropy(data):.2f} / 8  (> 7.2 thường là nén/mã hóa)")
try:
    import ssdeep  # tùy chọn
    P("ssdeep: " + ssdeep.hash(data))
except Exception:
    pass

# ---------------------------------------------------------------- PE
if data[:2] == b"MZ":
    try:
        import pefile
        pe = pefile.PE(data=data, fast_load=False)
        import datetime
        ts = pe.FILE_HEADER.TimeDateStamp
        P("\n== PE")
        P(f"máy: {hex(pe.FILE_HEADER.Machine)} · {'DLL' if pe.is_dll() else 'EXE'} · subsystem {pe.OPTIONAL_HEADER.Subsystem}"
          f" · thời điểm biên dịch: {datetime.datetime.utcfromtimestamp(ts):%Y-%m-%d %H:%M} UTC (có thể bị giả)")
        try:
            P(f"imphash: {pe.get_imphash()}")
        except Exception:
            pass
        P("section (tên, kích thước ảo/thô, entropy, quyền):")
        for s in pe.sections:
            nm = s.Name.rstrip(b"\0").decode("latin1")
            fl = s.Characteristics
            perm = ("R" if fl & 0x40000000 else "-") + ("W" if fl & 0x80000000 else "-") + ("X" if fl & 0x20000000 else "-")
            P(f"  {nm:<10} {s.Misc_VirtualSize:>9}/{s.SizeOfRawData:<9} H={s.get_entropy():.2f} {perm}")
        SUS = re.compile(r"VirtualAlloc|VirtualProtect|WriteProcessMemory|CreateRemoteThread|NtUnmapViewOfSection|SetWindowsHookEx|"
                         r"GetAsyncKeyState|InternetOpen|URLDownloadToFile|WinHttp|HttpSendRequest|CryptEncrypt|CryptDecrypt|BCrypt|"
                         r"RegSetValue|CreateService|IsDebuggerPresent|CheckRemoteDebugger|LoadLibrary|GetProcAddress|ShellExecute|"
                         r"WinExec|CreateProcess|AdjustTokenPrivileges|LookupPrivilegeValue|OpenProcess|NtQueryInformationProcess|"
                         r"FindFirstFile|DeleteFile|MoveFileEx|socket|connect|recv|send|WSAStartup", re.I)
        if hasattr(pe, "DIRECTORY_ENTRY_IMPORT"):
            P("import (DLL: số hàm; hàm đáng chú ý):")
            for e in pe.DIRECTORY_ENTRY_IMPORT:
                fns = [i.name.decode() for i in e.imports if i.name]
                sus = [f for f in fns if SUS.search(f)]
                P(f"  {e.dll.decode()}: {len(fns)}" + (f" · {', '.join(sus[:15])}" if sus else ""))
        else:
            P("không có bảng import (thường gặp ở file bị pack)")
        if hasattr(pe, "DIRECTORY_ENTRY_EXPORT"):
            ex = [s.name.decode() for s in pe.DIRECTORY_ENTRY_EXPORT.symbols if s.name][:30]
            P("export: " + ", ".join(ex))
        P("chữ ký số: " + ("có (bảng security)" if pe.OPTIONAL_HEADER.DATA_DIRECTORY[4].Size else "không"))
        ov = pe.get_overlay_data_start_offset()
        if ov:
            P(f"overlay: từ 0x{ov:x}, {len(data) - ov} byte, entropy {entropy(data[ov:]):.2f}")
        if hasattr(pe, "DIRECTORY_ENTRY_RESOURCE"):
            n = sum(1 for _ in pe.DIRECTORY_ENTRY_RESOURCE.entries)
            P(f"resource: {n} loại")
        try:
            import dnfile
            dn = dnfile.dnPE(data=data)
            if dn.net:
                P("\n== .NET")
                md = dn.net.mdtables
                if md.Assembly:
                    P(f"assembly: {md.Assembly.rows[0].Name}")
                if md.TypeDef:
                    P("kiểu (tối đa 25): " + ", ".join(f"{r.TypeNamespace}.{r.TypeName}" for r in md.TypeDef.rows[:25]))
                if md.MemberRef:
                    names = sorted({str(r.Name) for r in md.MemberRef.rows})
                    P("memberref đáng chú ý: " + ", ".join(n for n in names if re.search(
                        r"Download|WebClient|Http|Process|Assembly|Load|Invoke|Crypt|Aes|Rijndael|Base64|Registry|Socket|Reflection", n))[:800])
        except Exception:
            pass
    except Exception as e:
        P(f"\n== PE: lỗi đọc ({e})")

# ---------------------------------------------------------------- ELF
elif data[:4] == b"\x7fELF":
    try:
        import lief
        b = lief.parse(list(data))
        P("\n== ELF")
        P(f"kiến trúc: {b.header.machine_type} · loại: {b.header.file_type} · entry 0x{b.entrypoint:x}")
        P("section: " + ", ".join(f"{s.name}(H={s.entropy:.1f})" for s in b.sections if s.name)[:1200])
        imps = [s.name for s in b.imported_symbols][:80]
        P("ký hiệu import: " + ", ".join(imps))
        P("thư viện: " + ", ".join(b.libraries))
    except Exception as e:
        P(f"\n== ELF: lỗi đọc ({e})")

# ---------------------------------------------------------------- Office / ZIP / PDF
if data[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" or data[:2] == b"PK":
    try:
        from oletools.olevba import VBA_Parser
        vb = VBA_Parser(path, data=data)
        if vb.detect_vba_macros():
            P("\n== Macro VBA")
            for kind, kw, desc in vb.analyze_macros()[:40]:
                P(f"  {kind}: {kw} — {desc}")
            code = "\n".join(c for (_, _, _, c) in vb.extract_macros())
            P("mã macro (đầu):\n" + code[:4000])
    except Exception as e:
        P(f"(olevba: {e})")
if data[:2] == b"PK":
    try:
        z = zipfile.ZipFile(path)
        P("\n== Nội dung ZIP/OOXML (tối đa 60 mục)")
        for i in z.infolist()[:60]:
            P(f"  {i.filename}  {i.file_size} byte" + ("  [mã hóa]" if i.flag_bits & 1 else ""))
    except Exception as e:
        P(f"(zip: {e})")
if data[:5] == b"%PDF-":
    P("\n== PDF")
    for k in (b"/JavaScript", b"/JS", b"/OpenAction", b"/AA", b"/Launch", b"/EmbeddedFile", b"/URI", b"/ObjStm", b"/XFA"):
        n = data.count(k)
        if n:
            P(f"  {k.decode()}: {n}")

# ---------------------------------------------------------------- script / văn bản
head = data[:200000]
is_text = sum(32 <= c < 127 or c in (9, 10, 13) for c in head[:4096]) > 0.85 * min(len(head), 4096) if head else False
if is_text:
    t = head.decode("utf-8", "replace")
    P("\n== Văn bản/script")
    marks = {"PowerShell": r"(?i)powershell|-enc\b|FromBase64String|IEX\b|Invoke-Expression|DownloadString",
             "JS/JScript": r"(?i)eval\(|ActiveXObject|WScript\.|String\.fromCharCode|unescape\(",
             "VBS": r"(?i)CreateObject\(|Execute\s|Chr\(",
             "batch": r"(?im)^@?echo off|%comspec%|certutil|bitsadmin",
             "bash": r"(?m)^#!.*sh|curl .*\|\s*(ba)?sh|wget .*-O-"}
    for k, rx in marks.items():
        n = len(re.findall(rx, t))
        if n:
            P(f"  dấu hiệu {k}: {n}")
    P(f"  độ dài dòng dài nhất: {max((len(l) for l in t.splitlines()), default=0)} (rất dài = thường bị làm rối)")

# ---------------------------------------------------------------- chuỗi + IOC
ascii_s = [m.group().decode() for m in re.finditer(rb"[\x20-\x7e]{6,}", data)]
utf16_s = [m.group().decode("utf-16le") for m in re.finditer(rb"(?:[\x20-\x7e]\x00){6,}", data)]
allstr = ascii_s + utf16_s
IOC = {
    "URL": r"(?i)\bhttps?://[^\s\"'<>]{4,200}",
    "IPv4": r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b",
    "domain": r"(?i)\b(?:[a-z0-9-]{1,63}\.)+(?:com|net|org|info|biz|ru|cn|top|xyz|io|cc|tk|pw|su|onion|vn|kr|jp|de|uk|online|site|club)\b",
    "email": r"(?i)\b[\w.+-]+@[\w-]+\.[\w.]+\b",
    "registry": r"(?i)\b(?:HKLM|HKCU|HKEY_[A-Z_]+|SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Run)[^\s\"']{0,150}",
    "đường dẫn Windows": r"(?i)\b[a-z]:\\[^\s\"'<>|]{3,150}|%(?:appdata|temp|programdata|userprofile)%[^\s\"']{0,120}",
    "mutex/pipe": r"(?i)\\\\\.\\pipe\\[^\s\"']+|Global\\[^\s\"']+",
    "crypto wallet": r"\b(?:bc1|[13])[a-zA-HJ-NP-Z0-9]{25,39}\b|\b0x[a-fA-F0-9]{40}\b",
}
blob = "\n".join(allstr) + ("\n" + head.decode("utf-8", "replace") if is_text else "")
P("\n== IOC tìm thấy trong chuỗi (cần xác minh, có thể là chuỗi vô hại của thư viện)")
for k, rx in IOC.items():
    found = sorted(set(re.findall(rx, blob)))[:40]
    if found:
        P(f"  {k} ({len(found)}): " + " | ".join(found))
b64 = sorted(set(re.findall(r"[A-Za-z0-9+/]{40,}={0,2}", blob)), key=len, reverse=True)[:8]
if b64:
    P("\n== Khối base64 dài (giải thử 120 byte đầu)")
    for s in b64:
        try:
            d = base64.b64decode(s + "=" * (-len(s) % 4))
            prev = d[:120]
            txt = prev.decode("utf-16le") if prev[1:2] == b"\x00" else prev.decode("latin1")
            P(f"  len {len(s)}: {s[:60]}… -> {txt!r}")
        except Exception:
            pass
P(f"\n== Chuỗi (ASCII {len(ascii_s)}, UTF-16 {len(utf16_s)}; in tối đa {SMAX}, ưu tiên chuỗi dài/đáng chú ý)")
INT = re.compile(r"(?i)http|\.dll|\.exe|cmd|powershell|reg|run|temp|appdata|key|pass|token|cookie|wallet|bot|c2|socket|mutex|inject|"
                 r"crypt|encrypt|ransom|\.onion|user-agent|mozilla|admin|shell|download|upload|keylog|screenshot")
pick = sorted(set(allstr), key=lambda s: (not INT.search(s), -len(s)))[:SMAX]
for s in pick:
    P("  " + s[:200])
print("\n".join(out))
