"""Discover supported on-device runtimes. No URL supplied by the browser or model."""
import json
from pathlib import Path
import os
import re

OLLAMA = 'http://127.0.0.1:11434'
LMSTUDIO = 'http://127.0.0.1:1234'
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.:/@+-]{0,199}\Z')

def valid(kind, value):
    return isinstance(value, str) and (
        value in ({'off', 'qwen'} if kind == 'chat' else {'character', 'qwen'})
        or (value.startswith(('ollama:', 'lmstudio:')) and NAME.fullmatch(value.split(':', 1)[1]) is not None)
    )

def _json(url, data=None, *, timeout=0.65):
    # Lazy import to share the same direct-only, no-redirect transport as the built-in models.
    from local_models import ProxyHandler, NoRedirect, Request, build_opener
    from urllib.error import URLError
    try:
        wire = json.dumps(data).encode() if data is not None else None
        req = Request(url, wire, headers={'Content-Type': 'application/json'})
        with build_opener(ProxyHandler({}), NoRedirect()).open(req, timeout=timeout) as reply:
            body = reply.read(2_000_001)
        result = json.loads(body) if len(body) <= 2_000_000 else None
        return result if isinstance(result, dict) else {}
    except (OSError, URLError, ValueError):
        return {}

def _ollama_disk():
    # Only when the local operator explicitly configures a model inventory on this instance.
    base = os.getenv('LITEON_OLLAMA_MODELS_DIR')
    if not base:
        return {}
    root = Path(base)
    catalog = {}
    for entry in sorted((root / 'manifests' / 'registry.ollama.ai' / 'library').glob('*/*'))[:128]:
        try:
            if entry.is_symlink() or not entry.resolve().is_relative_to(root.resolve()) or entry.stat().st_size > 2_000_000:
                continue
            ident = entry.parent.name + ':' + entry.name
            if not NAME.fullmatch(ident):
                continue
            manifest = json.loads(entry.read_text())
            layers = [item for item in manifest.get('layers', []) if item.get('mediaType') in ('application/vnd.ollama.image.model','application/vnd.ollama.image.tensor')]
            local = bool(layers) and all(
                re.fullmatch(r'sha256:[0-9a-f]{64}', item.get('digest', ''))
                and (root / 'blobs' / item['digest'].replace(':', '-')).is_file()
                for item in layers
            )
            if local:
                catalog[ident] = sum(int(x['size']) for x in layers if type(x.get('size')) is int and x['size'] >= 0)
        except (OSError, ValueError, AttributeError, TypeError):
            continue
    return catalog

def _rows(obj, key):
    value = obj.get(key)
    return [item for item in value[:128] if isinstance(item, dict)] if isinstance(value, list) else []

def discover():
    """Unknown capabilities, unverified weights, and unloaded models are displayed but not invoked."""
    tags = _json(OLLAMA + '/api/tags')
    installed = _ollama_disk()
    running = {item.get('model') or item.get('name') for item in _rows(_json(OLLAMA + '/api/ps'), 'models')
               if isinstance(item.get('model') or item.get('name'), str)} if 'models' in tags else set()
    entries = {}
    for item in _rows(tags, 'models'):
        name = item.get('model') or item.get('name')
        if not isinstance(name, str) or not NAME.fullmatch(name):
            continue
        # A name in /tags alone is insufficient: cloud or missing local blobs must never see user data.
        if name not in installed or item.get('remote_model') or item.get('remote_host') or name.endswith((':cloud','-cloud')):
            continue
        caps = item.get('capabilities', [])
        caps = caps if isinstance(caps, list) else []
        kinds = [kind for cap,kind in [('completion','chat'),('embedding','embedding')] if cap in caps]
        state = 'available' if kinds and name in running else 'installed' if kinds else 'unverified'
        entries[name] = dict(id='ollama:' + name,label=name,provider='Ollama',kinds=kinds,state=state,
                             size_bytes=installed[name])
    for name,size in installed.items():
        if name not in entries:
            entries[name] = dict(id='ollama:' + name,label=name,provider='Ollama',kinds=[],
                                 state='offline' if 'models' not in tags else 'unverified',size_bytes=size)
    models = list(entries.values())
    for item in _rows(_json(LMSTUDIO + '/api/v1/models'), 'models'):
        kind = {'llm':'chat','embedding':'embedding'}.get(str(item.get('type')))
        key = item.get('key')
        if kind is None or item.get('format') not in ('gguf','mlx') or not isinstance(key,str) or not NAME.fullmatch(key):
            continue
        loaded = [i['id'] for i in _rows(item, 'loaded_instances') if isinstance(i.get('id'),str) and NAME.fullmatch(i['id'])]
        for instance in loaded or [key]:
            models.append(dict(id='lmstudio:'+instance,label=instance,provider='LM Studio',kinds=[kind],
                               state='available' if loaded else 'installed',size_bytes=None))
    return models

def option(kind, ident):
    return next((row for row in discover() if row['id']==ident and kind in row['kinds'] and row['state']=='available'),None)

def call(kind, ident, payload, *, timeout=25):
    row = option(kind, ident)
    if row is None:
        raise ValueError('local_model_unavailable')
    runtime, name = ident.split(':',1)
    if runtime == 'ollama':
        if kind=='chat':
            result = _json(OLLAMA+'/api/chat', {'model':name,'messages':payload['messages'],
                'stream':False,'options':{'temperature':0,'num_predict':payload.get('max_tokens',160)}},timeout=timeout)
            if result.get('model') != name:
                raise ValueError('local_model_identity_mismatch')
            return {'choices':[{'message':result.get('message')}]}
        result = _json(OLLAMA+'/api/embed', {'model':name,'input':payload['input']},timeout=timeout)
        if result.get('model') != name or not isinstance(result.get('embeddings'),list):
            raise ValueError('local_model_identity_mismatch')
        return {'data':[{'index':i,'embedding':values} for i,values in enumerate(result['embeddings'])]}
    route = '/v1/chat/completions' if kind == 'chat' else '/v1/embeddings'
    result = _json(LMSTUDIO+route, {**payload,'model':name},timeout=timeout)
    if result.get('model') != name:
        raise ValueError('local_model_identity_mismatch')
    return result
