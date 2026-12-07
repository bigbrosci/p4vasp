"""Global p4vasp settings (personal overrides in ~/.p4vasp/resources/general.json)."""
import json

DEFAULT_SPHERE_SIZE = 2.
_cache = None


def load(store=None, *, refresh=False):
    """Effective settings; falls back to built-in defaults if the file is unreadable."""
    global _cache
    if _cache is not None and store is None and not refresh:
        return dict(_cache)
    try:
        from p4vasp.resource_data import ResourceStore
        data = json.loads((store or ResourceStore()).read('general')[0])
    except Exception:
        data = dict(version=1, sphere_size=DEFAULT_SPHERE_SIZE)
    if store is None: _cache = dict(data)
    return data


def sphere_size():
    """Default Sphere multiplier for structure views (radius factor = 0.5 × size)."""
    return float(load().get('sphere_size', DEFAULT_SPHERE_SIZE))


def save(store, values):
    """Merge values into the general settings, validate, save; returns the backup path."""
    global _cache
    text, original = store.read('general')
    data = json.loads(text)
    data.update(values)
    result = store.save('general', json.dumps(data, ensure_ascii=False, indent=2)+'\n', original)
    _cache = None
    return result[1]
