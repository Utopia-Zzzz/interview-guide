"""FastAPI application entry point for the AI Interview Platform."""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


@asynccontextmanager
async def lifespan(application: FastAPI):
    """Startup and shutdown lifecycle."""
    import logging
    from app.config import settings
    await settings.initialize()
    try:
        from app.modules.llm_provider.service import register_all_on_startup
        await register_all_on_startup()
    except Exception as e:
        # 启动注册失败不阻塞应用启动；后续接口会抛 No chat client registered 便于排查
        logging.getLogger(__name__).error(
            f"Failed to register LLM providers on startup: {e}"
        )
    yield
    await settings.close()


app = FastAPI(
    title="AI Interview Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _register_middlewares():
    """Register rate limit middleware after app is created."""
    try:
        from app.common.rate_limit import RateLimitMiddleware
        app.add_middleware(RateLimitMiddleware)
    except ImportError:
        pass


def _register_exception_handlers():
    """Register global exception handlers."""
    try:
        from app.common.exception_handlers import register_exception_handlers
        register_exception_handlers(app)
    except ImportError:
        pass


def _register_routers():
    """Import and register all module routers."""
    try:
        from app.modules.llm_provider.router import router as llm_provider_router
        app.include_router(llm_provider_router)
    except ImportError:
        pass
    try:
        from app.modules.resume.router import router as resume_router
        app.include_router(resume_router)
    except ImportError:
        pass
    try:
        from app.modules.interview.router import router as interview_router
        app.include_router(interview_router)
    except ImportError:
        pass
    try:
        from app.modules.schedule.router import router as schedule_router
        app.include_router(schedule_router)
    except ImportError:
        pass
    try:
        from app.modules.knowledgebase.router import router as kb_router
        app.include_router(kb_router)
    except ImportError:
        pass
    try:
        from app.modules.voice_interview.router import router as voice_router
        app.include_router(voice_router)
    except ImportError:
        pass
    try:
        from app.modules.rag_chat.router import router as rag_chat_router
        app.include_router(rag_chat_router)
    except ImportError:
        pass
    try:
        from app.modules.skill.router import router as skill_router
        app.include_router(skill_router)
    except ImportError:
        pass


# Initialize components that depend on the app object
_register_exception_handlers()
_register_middlewares()
_register_routers()
