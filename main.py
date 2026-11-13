"""App entrypoint — added by Lux to complete the uploaded file set.

The upload contained the routers (sins, commands, webhooks) and models but
no entrypoint. This file creates the FastAPI app, creates the tables, and
mounts the routers at the prefixes the README documents:
  POST /webhooks/stripe, POST /webhooks/shopify
  GET  /api/wrath ... /api/sloth   (the seven modules)
  POST /cmd/run
Run with:  uvicorn main:app --reload
"""
from fastapi import Depends, FastAPI

import models
from auth import require_admin_token
from commands import router as commands_router
from database import engine
from sins import router as sins_router
from webhooks import router as webhooks_router

models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="Seven Deadly Sins — Ops Engine")

# Operator surfaces require the ADMIN_API_TOKEN bearer token (fail closed).
# Webhooks keep their own provider-signature auth; / stays public.
app.include_router(sins_router, prefix="/api", dependencies=[Depends(require_admin_token)])
app.include_router(commands_router, prefix="/cmd", dependencies=[Depends(require_admin_token)])
app.include_router(webhooks_router, prefix="/webhooks")


@app.get("/")
def root():
    return {
        "system": "Seven Deadly Sins — Ops Engine",
        "docs": "/docs",
        "endpoints": {
            "modules": ["/api/wrath", "/api/greed", "/api/pride", "/api/envy",
                        "/api/lust", "/api/gluttony", "/api/sloth"],
            "commands": "/cmd/run",
            "webhooks": ["/webhooks/stripe", "/webhooks/shopify"],
        },
    }
