from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader

from app.ai.brain import AIBrain
from app.ai.retriever import KnowledgeRetriever
from app.chats.router import router as chats_router
from app.core.config import Settings, get_settings
from app.core.csrf import CSRFMiddleware
from app.core.database import create_session_factory
from app.core.errors import register_error_handlers
from app.core.schemas import Envelope
from app.core.storage import S3PhotoStorage

from app.auth.router import router as auth_router

from app.users.router import router as users_router


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    session_factory = create_session_factory(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        try:
            yield
        finally:
            session_factory.kw["bind"].dispose()
            app.state.photo_storage.close()
            if getattr(app.state, "brain", None) and app.state.brain.retriever:
                app.state.brain.retriever.client.close()

    app = FastAPI(
        title="AI Assistant API",
        version="0.1.0",
        lifespan=lifespan,
        dependencies=[
            Depends(
                APIKeyHeader(
                    name="X-CSRF-Protection",
                    auto_error=False,
                    description="Для POST/PUT/PATCH/DELETE нажмите Authorize и введите 1.",
                )
            )
        ],
    )
    app.state.settings = settings
    app.state.session_factory = session_factory
    app.state.photo_storage = S3PhotoStorage(settings)

    retriever = None
    if settings.qdrant_url and settings.qdrant_api_key:
        retriever = KnowledgeRetriever(
            qdrant_url=settings.qdrant_url,
            qdrant_api_key=settings.qdrant_api_key.get_secret_value(),
            collection_name=settings.qdrant_collection,
        )

    app.state.brain = (
        AIBrain(
            api_key=settings.gemini_api_key.get_secret_value(),
            model_name=settings.gemini_model,
            retriever=retriever,
        )
        if settings.gemini_api_key
        else None
    )

    register_error_handlers(app)
    app.add_middleware(CSRFMiddleware, allowed_origins=settings.allowed_origins)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Protection"],
    )

    @app.middleware("http")
    async def response_headers(request: Request, call_next) -> Response:
        response = await call_next(request)
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
            response.headers["X-Content-Type-Options"] = "nosniff"
        return response

    app.include_router(auth_router, prefix="/api")
    app.include_router(users_router, prefix="/api")
    app.include_router(chats_router)


    @app.get("/api/health", tags=["Служебные"], response_model=Envelope[dict[str, str]])
    def health():
        return Envelope(data={"status": "ok"})

    return app
