import hashlib, hmac, os, pickle, shutil, zipfile
import yaml
from config import CACHE_KEY


def import_bundle(zpath, dest_root):
    """Giai nen goi san pham (manifest.yml + anh) vao thu muc cua nguoi ban."""
    count = 0
    with zipfile.ZipFile(zpath) as z:
        manifest = yaml.safe_load(z.read("manifest.yml"))
        if not isinstance(manifest, dict) or "products" not in manifest:
            raise ValueError("manifest khong hop le")
        for info in z.infolist():
            name = info.filename
            if info.is_dir() or ".." in name.split("/"):
                continue
            target = os.path.join(dest_root, name)
            os.makedirs(os.path.dirname(target), exist_ok=True)
            with z.open(info) as src, open(target, "wb") as out:
                shutil.copyfileobj(src, out)
            count += 1
    return count


def dump_cache(obj) -> bytes:
    data = pickle.dumps(obj)
    return hmac.new(CACHE_KEY, data, hashlib.sha256).digest() + data


def load_cache(blob: bytes):
    mac, data = blob[:32], blob[32:]
    if not hmac.compare_digest(mac, hmac.new(CACHE_KEY, data, hashlib.sha256).digest()):
        raise ValueError("cache bi sua")
    return pickle.loads(data)   # FIXME(security): pickle -> RCE ?!
