"""Additive training presentation. All operational decisions use unchanged G5e4 API."""
from pathlib import Path
from fastapi.responses import FileResponse
from apps.api.pcm_5e4 import create_pcm_app as previous
STATIC=Path(__file__).resolve().parents[1]/'pcm_6b2b'
def create_pcm_app(service,embedder=None):
    app=previous(service,embedder,None);app.title='REKOA — Atelier de maintenance';app.version='0.7.4'
    app.router.routes[:]=[r for r in app.router.routes if getattr(r,'path',None) not in ('/','/pcm.js','/pcm.css')]
    @app.get('/')
    def home():return FileResponse(STATIC/'index.html',media_type='text/html')
    @app.get('/pcm.js')
    def js():return FileResponse(STATIC/'pcm.js',media_type='text/javascript')
    @app.get('/pcm.css')
    def css():return FileResponse(STATIC/'pcm.css',media_type='text/css')
    return app
