"""DNS giả cho Python trong container phân tích không có mạng.

FakeNet-NG và INetSim trả IP cấu hình sẵn và ghi lại tên được hỏi.
Ở đây chỉ có Python, nên chặn ngay API phân giải như Speakeasy/Qiling.
Cách này giữ được tên truy vấn mà không cần máy chủ DNS hay mở socket.
IP tài liệu được tính theo tên để có thể đối chiếu giữa các lần chạy.
"""
import atexit
import hashlib
import ipaddress
import os
import socket
import sys
import threading


_queries = {}  # Tên theo thứ tự hỏi -> IP đầu tiên trả về
_overflow = set()  # Chỉ giữ dấu vân tay để không đếm trùng sau tên thứ 500.
_reverse = {ipaddress.ip_address(ip): "localhost" for ip in ("127.0.0.1", "::1")}
_lock = threading.Lock()
_installed = False


def _noname():
    raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")


def _resolve(host, family=socket.AF_UNSPEC, flags=0):
    v4, v6 = socket.AF_INET, socket.AF_INET6
    if family not in (socket.AF_UNSPEC, v4, v6):
        raise socket.gaierror(socket.EAI_FAMILY, "Unsupported address family")
    if host is None:
        ips = ("0.0.0.0", "::") if flags & socket.AI_PASSIVE else ("127.0.0.1", "::1")
        return "", [(af, ip) for af, ip in zip((v4, v6), ips) if family in (socket.AF_UNSPEC, af)]

    if isinstance(host, bytes):
        host = host.decode("utf-8")
    if not isinstance(host, str):
        raise TypeError("host must be str, bytes or None")
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    mapped = family == v6 and flags & socket.AI_V4MAPPED
    if literal is not None:
        af = v4 if literal.version == 4 else v6
        if mapped and af == v4:
            return host, [(v6, "::ffff:" + host)]
        if family not in (socket.AF_UNSPEC, af):
            _noname()
        return host, [(af, host)]

    name = host.removesuffix(".").lower()
    if (flags & socket.AI_NUMERICHOST or len(name) > 253 or not name.isprintable()
            or any(not label or len(label) > 63 for label in name.split("."))):
        _noname()
    digest = hashlib.sha256(name.encode("utf-8")).digest()
    if name == "localhost":
        ip4, ip6 = "127.0.0.1", "::1"
    else:
        ip4 = f"192.0.2.{1 + int.from_bytes(digest, 'big') % 254}"
        ip6 = str(ipaddress.IPv6Address(b"\x20\x01\x0d\xb8" + digest[:12]))
    addresses = []
    if family != v6:
        addresses.append((v4, ip4))
    if family != v4:
        addresses.append((v6, ip6))
        if mapped and flags & socket.AI_ALL:
            addresses.append((v6, "::ffff:" + ip4))
    with _lock:
        if name in _queries or len(_queries) < 500:
            _queries.setdefault(name, addresses[0][1])
            # Chỉ có 254 địa chỉ IPv4, khi trùng ưu tiên tên hỏi trước.
            for _, ip in addresses:
                _reverse.setdefault(ipaddress.ip_address(ip), name)
        else:
            _overflow.add(digest)
    return name, addresses


# Không tra cơ sở dữ liệu dịch vụ của máy (NSS). Mô phỏng TCP/UDP phổ biến.
_TCP = (socket.SOCK_STREAM, socket.IPPROTO_TCP)
_UDP = (socket.SOCK_DGRAM, socket.IPPROTO_UDP)
_SERVICES = {
    _TCP: {"ssh": 22, "smtp": 25, "domain": 53, "http": 80, "https": 443},
    _UDP: {"domain": 53, "ntp": 123, "https": 443},
}


def _transports(port, kind, proto, flags):
    if isinstance(port, bytes):
        port = port.decode("ascii")
    if port is None:
        port = 0
    if not isinstance(port, (int, str)):
        raise TypeError("port must be int, str, bytes or None")
    if isinstance(port, str) and port.isdecimal():
        port = int(port)
    if isinstance(port, str) and flags & socket.AI_NUMERICSERV:
        _noname()
    if kind not in (0, socket.SOCK_STREAM, socket.SOCK_DGRAM, socket.SOCK_RAW):
        raise socket.gaierror(socket.EAI_SOCKTYPE, "Unsupported socket type")
    choices = [_TCP, _UDP]
    if kind == socket.SOCK_RAW or proto not in (socket.IPPROTO_TCP, socket.IPPROTO_UDP):
        choices.append((socket.SOCK_RAW, proto))
    result = []
    for pair in choices:
        if (kind and kind != pair[0]) or (proto and proto != pair[1]):
            continue
        number = _SERVICES.get(pair, {}).get(port.lower()) if isinstance(port, str) else port
        if number is not None:
            result.append((*pair, number))
    if not result:
        raise socket.gaierror(socket.EAI_SERVICE, "Service not available for socket type")
    return result


def getaddrinfo(host, port, family=0, type=0, proto=0, flags=0):
    # Với AI_ADDRCONFIG, coi cả hai họ IP đều có sẵn, không dò mạng của máy.
    supported = (socket.AI_PASSIVE | socket.AI_CANONNAME | socket.AI_NUMERICHOST
                 | socket.AI_NUMERICSERV | socket.AI_ADDRCONFIG | socket.AI_V4MAPPED | socket.AI_ALL)
    if int(flags) & ~int(supported):
        raise socket.gaierror(socket.EAI_BADFLAGS, "Invalid flags")
    if host is None and (port is None or flags & socket.AI_CANONNAME):
        _noname()
    transports = _transports(port, type, proto, flags)
    name, addresses = _resolve(host, family, flags)
    canon = name if flags & socket.AI_CANONNAME else ""
    result = []
    for af, ip in addresses:
        for kind, protocol, number in transports:
            addr = (ip, number) if af == socket.AF_INET else (ip, number, 0, 0)
            result.append((af, kind, protocol, canon, addr))
            canon = ""
    return result


def gethostbyname(host):
    _, addresses = _resolve(host)
    return addresses[0][1]


def gethostbyname_ex(host):
    name, addresses = _resolve(host)
    return name, [], [addresses[0][1]]


def gethostbyaddr(host):
    name, addresses = _resolve(host)
    ip = addresses[0][1]
    if name == ip:
        name = _reverse.get(ipaddress.ip_address(ip), ip)
    return name, [], [ip]


def getnameinfo(sockaddr, flags):
    ip, port = sockaddr[:2]
    try:
        key = ipaddress.ip_address(ip)
    except ValueError:
        _noname()
    name = ip
    if not flags & socket.NI_NUMERICHOST:
        if key not in _reverse and flags & socket.NI_NAMEREQD:
            _noname()
        name = _reverse.get(key, ip)
        if flags & socket.NI_NOFQDN and key in _reverse:
            name = name.partition(".")[0]
    service = str(port)
    if not flags & socket.NI_NUMERICSERV:
        services = _SERVICES[_UDP if flags & socket.NI_DGRAM else _TCP]
        service = next((s for s, p in services.items() if p == port), service)
    return name, service


def _report():
    if not _queries:
        return
    total = len(_queries) + len(_overflow)
    entries = [f"{name} → {ip}" for name, ip in list(_queries.items())[:50]]
    if total > 50:
        entries.append(f"... và {total - 50} tên khác")
    line = (f"⟦DNS giả⟧ {total} tên được hỏi (IP tài liệu, không có mạng thật): "
            + ", ".join(entries))
    # Trên Windows, stderr qua pipe có thể dùng bảng mã ANSI kể cả với -I.
    if hasattr(sys.stderr, "buffer") and sys.stderr.encoding != "utf-8":
        sys.stderr.flush()
        sys.stderr.buffer.write((line + "\n").encode("utf-8"))
    else:
        print(line, file=sys.stderr)


def install():
    """Cài một lần trong tiến trình hiện tại, trừ khi AGENT_FAKEDNS=0."""
    global _installed
    if _installed or os.environ.get("AGENT_FAKEDNS") == "0":
        return
    socket.getaddrinfo = getaddrinfo
    socket.gethostbyname = gethostbyname
    socket.gethostbyname_ex = gethostbyname_ex
    socket.gethostbyaddr = gethostbyaddr
    socket.getnameinfo = getnameinfo
    atexit.register(_report)
    _installed = True
