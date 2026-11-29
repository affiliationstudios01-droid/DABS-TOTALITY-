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
from fastapi.responses import HTMLResponse
from fastapi.openapi.docs import get_swagger_ui_html

import models
from auth import require_admin_token
from commands import router as commands_router
from database import engine
from sins import router as sins_router
from webhooks import router as webhooks_router

models.Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="Seven Deadly Sins — Ops Engine",
    docs_url=None,  # Disable default docs to add Speed Insights
    redoc_url="/redoc"  # Keep ReDoc at default location
)

# Operator surfaces require the ADMIN_API_TOKEN bearer token (fail closed).
# Webhooks keep their own provider-signature auth; / stays public.
app.include_router(sins_router, prefix="/api", dependencies=[Depends(require_admin_token)])
app.include_router(commands_router, prefix="/cmd", dependencies=[Depends(require_admin_token)])
app.include_router(webhooks_router, prefix="/webhooks")


@app.get("/", response_class=HTMLResponse)
def root():
    """Root endpoint with Speed Insights integration."""
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8">
        <meta name="viewport" content="width=device-width, initial-scale=1.0">
        <title>Seven Deadly Sins — Ops Engine</title>
        <script>
            window.si = window.si || function () { (window.siq = window.siq || []).push(arguments); };
        </script>
        <script defer src="/_vercel/speed-insights/script.js"></script>
        <style>
            body {
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
                max-width: 800px;
                margin: 50px auto;
                padding: 20px;
                line-height: 1.6;
                color: #333;
            }
            h1 { color: #c41e3a; }
            h2 { color: #555; border-bottom: 2px solid #c41e3a; padding-bottom: 5px; }
            .endpoint { background: #f4f4f4; padding: 10px; margin: 5px 0; border-radius: 4px; }
            .endpoint code { color: #c41e3a; }
            a { color: #c41e3a; text-decoration: none; }
            a:hover { text-decoration: underline; }
            .docs-link { display: inline-block; margin-top: 20px; padding: 10px 20px; background: #c41e3a; color: white; border-radius: 4px; }
        </style>
    </head>
    <body>
        <h1>⚔️ Seven Deadly Sins — Ops Engine</h1>
        <p>A modular FastAPI revenue + automation system. Each sin = a business function.</p>
        
        <h2>📡 API Modules</h2>
        <div class="endpoint"><code>GET /api/wrath</code> - Sales execution + triggers</div>
        <div class="endpoint"><code>GET /api/greed</code> - Revenue + profit metrics</div>
        <div class="endpoint"><code>GET /api/pride</code> - Brand authority signals</div>
        <div class="endpoint"><code>GET /api/envy</code> - Competitor intelligence</div>
        <div class="endpoint"><code>GET /api/lust</code> - Lead capture + conversion</div>
        <div class="endpoint"><code>GET /api/gluttony</code> - Data ingestion health</div>
        <div class="endpoint"><code>GET /api/sloth</code> - Automation + passive ops</div>
        
        <h2>⚙️ Command Layer</h2>
        <div class="endpoint"><code>POST /cmd/run</code> - Execute system commands</div>
        
        <h2>🔗 Webhooks</h2>
        <div class="endpoint"><code>POST /webhooks/stripe</code> - Stripe webhook handler</div>
        <div class="endpoint"><code>POST /webhooks/shopify</code> - Shopify webhook handler</div>
        
        <a href="/docs" class="docs-link">📖 View Interactive API Documentation</a>
    </body>
    </html>
    """


@app.get("/health")
def health():
    return {"ok": True}


@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    """Custom Swagger UI with Speed Insights integration."""
    swagger_ui = get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=app.title + " - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui-bundle.js",
        swagger_css_url="https://cdn.jsdelivr.net/npm/swagger-ui-dist@5/swagger-ui.css",
        swagger_ui_parameters={"defaultModelsExpandDepth": -1},
    )
    
    # Inject Speed Insights into the Swagger UI HTML
    html_content = swagger_ui.body.decode()
    html_with_insights = html_content.replace(
        "</head>",
        """<script>
            window.si = window.si || function () { (window.siq = window.siq || []).push(arguments); };
        </script>
        <script defer src="/_vercel/speed-insights/script.js"></script>
        </head>"""
    )
    
    return HTMLResponse(content=html_with_insights)
