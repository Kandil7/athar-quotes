"""Optional HTTP API (requires the `api` extra)."""


from typing import Any

from athar_quotes.application.service import QuoteVerificationService
from athar_quotes.interfaces.presenters import verification_to_dict


def create_app(service: QuoteVerificationService) -> Any:
    from fastapi import FastAPI
    from pydantic import BaseModel

    class CheckRequest(BaseModel):
        text: str
        scan_untagged: bool = True

    app = FastAPI(title="athar-quotes", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/v1/check")
    def check(request: CheckRequest) -> dict[str, Any]:
        found = service.check_text(request.text, scan_untagged=request.scan_untagged)
        return {"results": [verification_to_dict(item) for item in found]}

    return app
