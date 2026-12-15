from apps.api.pcm_5c2 import create_pcm_app as previous
def create_pcm_app(service,embedder=None,llm=None):
    app=previous(service,embedder,llm)
    app.version='0.6.5';app.title='REKOA G5e1 — DEMO'
    return app
