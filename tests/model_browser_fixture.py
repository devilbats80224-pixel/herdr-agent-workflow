"""Isolated browser-only fixture. This module is excluded from packaged images."""
from api_fastapi import app
import local_catalog
import local_models

loaded = False

@app.post('/fixture/model-loaded')
def change():
    global loaded
    loaded = True
    return {'fixture': True}

def catalog():
    return [dict(id='ollama:fixture-chat:latest',label='fixture-chat:latest',provider='Ollama',
                 kinds=['chat'],state='available' if loaded else 'installed',size_bytes=123)]

def response(url, data=None, **_):
    assert url == 'http://127.0.0.1:11434/api/chat'
    return {'model':data['model'],'message':{'content':'收到：'+data['messages'][-1]['content']}}

local_catalog.discover = catalog
local_catalog._json = response
local_models.available = lambda _: False
