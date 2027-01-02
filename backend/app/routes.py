"""Public FastAPI route definitions."""

import asyncio
import os
import uuid

import psycopg
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.responses import HTMLResponse
from starlette.concurrency import run_in_threadpool

from . import (account_settings, api_keys, benchmark_jobs, billing, events, feedback, identity, owner, pricing, result_store, saved_runs,
               services, shared_savings, teams, usage, weekly_email)
from .api_models import (AccountSettingsRequest, ApiKeyRequest, CheckoutRequest, CompressRequest, EventRequest, FeedbackRequest, LintRequest, RunRequest,
                         SavedRunRequest, SharedComputerRequest, SharedConnectRequest, SharedSavingsRequest, TeamJoinRequest,
                         TokenizeRequest)
from .auth import get_current_user, verify_access_token
from .origins import require_trusted_browser_origin


router = APIRouter()


@router.get("/health")
def health():
    """Process liveness: the API process can receive and answer requests."""
    return {"status": "ok"}


@router.get("/ready")
def ready():
    """Core readiness: anonymous prompt analysis dependencies can initialize."""
    try:
        catalog = services.tokenizer_catalog()
    except Exception as exc:
        raise HTTPException(status_code=503, detail="Core prompt services are unavailable.") from exc
    if not catalog["tokenizers"]:
        raise HTTPException(status_code=503, detail="No tokenizers are configured.")
    return {"status": "ready", "checks": {"api": "ok", "tokenizers": "ok"}}


def _compress_timeout() -> float:
    try:
        return max(1.0, float(os.getenv("TOKSNIP_COMPRESS_TIMEOUT_SECONDS", "25")))
    except ValueError:
        return 25.0


async def _run_compress(req: CompressRequest) -> dict:
    try:
        return await asyncio.wait_for(
            run_in_threadpool(
                services.compress_prompt,
                text=req.text,
                protected_spans=[span.model_dump() for span in req.protected_spans],
                tokenizer_ids=req.tokenizers,
                method=req.method,
                level=req.level,
                keep_risky=req.keep_risky,
                query=req.query,
                stable_prefix_chars=req.stable_prefix_chars,
            ),
            timeout=_compress_timeout(),
        )
    except asyncio.TimeoutError as exc:
        raise HTTPException(
            status_code=504,
            detail="This took too long. Try a shorter text, or the Rule-based method.",
        ) from exc
    except services.ServiceInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except services.ServiceDependencyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


def _signed_in_user(authorization: str | None) -> str | None:
    """The account behind an optional website session, or None. Never fails the request."""
    if not authorization or not authorization.lower().startswith("bearer "):
        return None
    try:
        return verify_access_token(authorization[7:].strip())["sub"]
    except Exception:
        return None


@router.post("/compress")
async def compress(req: CompressRequest, authorization: str | None = Header(default=None)):
    result = await _run_compress(req)
    user_id = _signed_in_user(authorization)
    if user_id:
        # Counts and hashes only, for the savings dashboard and audit log; losing one beats failing.
        receipt = usage.receipt(req.text, result, req.method)
        try:
            await run_in_threadpool(usage.record, user_id, "web", result, req.method, None, receipt)
            result = {**result, "receipt": receipt}
        except Exception:
            pass
    return result


@router.post("/v1/compress")
async def compress_with_key(req: CompressRequest, key: dict = Depends(api_keys.require_api_key)):
    """The same as /compress, for programs: needs an API key, counts towards the monthly allowance."""
    await run_in_threadpool(usage.check_allowance, key["user_id"])
    result = await _run_compress(req)
    receipt = usage.receipt(req.text, result, req.method)
    await run_in_threadpool(usage.record, key["user_id"], "api", result, req.method, key["id"], receipt)
    return {**result, "receipt": receipt}


@router.get("/v1/usage")
def usage_with_key(days: int = Query(30, ge=1, le=90),
                   timezone: str = Query("UTC", pattern=r"^[A-Za-z0-9_+/-]{1,64}$"),
                   key: dict = Depends(api_keys.require_api_key)):
    """This account's token counts per local day, place and kind of text. Used by the Mac app."""
    return {"days": days, "timezone": timezone, "rows": usage.breakdown(key["user_id"], days, timezone)}


@router.get("/v1/plan")
def plan_with_key(response: Response, key: dict = Depends(api_keys.require_api_key),
                  x_vercel_ip_country: str | None = Header(None, include_in_schema=False)):
    """This account's plan, its use this month and the plans on sale. Used by the Mac app. Read only:
    buying and managing a plan need a sign-in on the website."""
    mine = billing.current(key["user_id"])
    shown = ("plan", "own_plan", "status", "current_period_end", "can_manage")
    return {**billing_plans(response, x_vercel_ip_country),
            "mine": {**{name: mine[name] for name in shown}, "team_member": bool(mine["team_owner"]),
                     **usage.allowance(key["user_id"])}}


@router.delete("/v1/key", status_code=204)
def revoke_own_key(key: dict = Depends(api_keys.require_api_key)):
    """End the key that was sent. Used when a Mac signs out."""
    api_keys.revoke_presented(key["id"])


@router.post("/lint")
def lint_prompt(req: LintRequest):
    return services.lint_prompt(req.text)


@router.post("/events", status_code=204, include_in_schema=False,
             dependencies=[Depends(require_trusted_browser_origin)])
def record_event(req: EventRequest):
    """Count one use of a feature (see app/events.py). Always 204: analytics never breaks the page."""
    cleaned = events.clean(req.name, req.props)
    if cleaned and events.enabled():
        try:
            events.record(*cleaned)
        except Exception:  # a missing table or a database hiccup must not surface to visitors
            pass


@router.post("/feedback", status_code=201, include_in_schema=False,
             dependencies=[Depends(require_trusted_browser_origin)])
def send_feedback(req: FeedbackRequest, authorization: str | None = Header(None)):
    """Store one message from the feedback box (see app/feedback.py)."""
    try:
        item = feedback.clean(req.kind, req.page, req.message, req.contact)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not events.enabled():
        raise HTTPException(status_code=503, detail="Feedback is not configured here. Email us instead.")
    user_id = None
    if authorization:
        try:
            user_id = verify_access_token(authorization.removeprefix("Bearer ").strip()).get("sub")
        except Exception:  # an expired sign-in must not lose the message
            user_id = None
    feedback.record(item, user_id)
    return {"ok": True}


@router.get("/feedback", include_in_schema=False)
def list_feedback(limit: int = Query(100, ge=1, le=500), authorization: str | None = Header(None)):
    events.check_admin(authorization)
    if not events.enabled():
        raise HTTPException(status_code=503, detail="Feedback storage is not configured.")
    return {"items": feedback.recent(limit)}


@router.get("/events/summary", include_in_schema=False)
def event_summary(days: int = Query(30, ge=1, le=365), authorization: str | None = Header(None)):
    events.check_admin(authorization)
    if not events.enabled():
        raise HTTPException(status_code=503, detail="Analytics storage is not configured.")
    return events.summary(days)


@router.get("/owner/savings", include_in_schema=False)
def owner_savings(response: Response, days: int = Query(30, ge=1, le=90), user: dict = Depends(owner.require_owner)):
    """Totals for the owner page. Everyone else gets the same 404 as for a page that does not exist."""
    response.headers["Cache-Control"] = "private, no-store"
    return owner.summary(days)


@router.post("/shared-savings", status_code=204, include_in_schema=False,
             dependencies=[Depends(require_trusted_browser_origin)])
def share_savings(req: SharedSavingsRequest):
    """Daily totals from a computer whose owner switched sharing on (see app/share.py)."""
    shared_savings.record(str(req.id), req.days)


@router.post("/shared-savings/connect", status_code=204, include_in_schema=False,
             dependencies=[Depends(require_trusted_browser_origin)])
def connect_shared_computer(req: SharedConnectRequest):
    shared_savings.connect(str(req.id), req.code)


@router.post("/shared-savings/delete", status_code=204, include_in_schema=False,
             dependencies=[Depends(require_trusted_browser_origin)])
def delete_shared_computer(req: SharedComputerRequest):
    """Whoever holds the random id can delete what was sent under it."""
    shared_savings.delete_computer(str(req.id))


@router.get("/account/shared-savings")
def account_shared_savings(days: int = Query(30, ge=1, le=365), user: dict = Depends(get_current_user)):
    """Savings shared by the computers this account connected. Self-reported, so never part of /account/usage."""
    return shared_savings.for_account(user["sub"], days)


@router.post("/account/shared-savings/code", status_code=201, dependencies=[Depends(require_trusted_browser_origin)])
def create_shared_code(user: dict = Depends(get_current_user)):
    return shared_savings.create_code(user["sub"])


@router.delete("/account/shared-savings", status_code=204, dependencies=[Depends(require_trusted_browser_origin)])
def disconnect_shared_computers(user: dict = Depends(get_current_user)):
    shared_savings.disconnect(user["sub"])


@router.get("/tokenizers")
def list_tokenizers():
    return services.tokenizer_catalog()


@router.post("/tokenize")
def tokenize(req: TokenizeRequest):
    try:
        return services.tokenize_prompt(req.text, req.tokenizers)
    except services.ServiceInputError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except services.ServiceDependencyError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


# These files only change with a deployment, which also empties Vercel's cache.
PUBLISHED = {"Cache-Control": "public, max-age=0, s-maxage=86400, must-revalidate"}


@router.get("/benchmark/results")
def list_results(response: Response):
    response.headers.update(PUBLISHED)
    return {"results": result_store.list_results()}


@router.get("/benchmark/results/{name}")
def get_result(name: str, response: Response):
    result = result_store.get_result(name)
    if result is None:
        raise HTTPException(status_code=404, detail="result not found")
    response.headers.update(PUBLISHED)
    return result


@router.get("/account")
def account(user: dict = Depends(get_current_user)):
    return {"id": user["sub"], "email": user.get("email"), "owner": owner.is_owner(user["sub"])}


@router.get("/account/dashboard")
def account_dashboard(
    response: Response,
    tz: str = Query("UTC", max_length=64, pattern=r"^[A-Za-z0-9_+/-]+$"),
    user: dict = Depends(get_current_user),
    x_vercel_ip_country: str | None = Header(None),
):
    """Everything the account page shows when it opens, in one answer on one database connection.

    Asking for each part separately woke a server per part. `parts` maps the address of each part to what
    that address would have answered, so one part that fails leaves the others alone.
    """
    response.headers["Cache-Control"] = "private, no-store"
    parts = {
        "/account": lambda: account(user),
        "/account/usage/week": lambda: account_usage_week(tz, user),
        "/account/usage": lambda: account_usage(30, user),
        "/account/settings": lambda: get_account_settings(user),
        "/account/shared-savings": lambda: account_shared_savings(30, user),
        "/account/api-keys": lambda: list_api_keys(user),
        "/account/billing": lambda: account_billing(user),
        "/billing/plans": lambda: billing_plans(response, x_vercel_ip_country),
        "/account/team": lambda: team_overview(user),
        "/account/audit": lambda: account_audit(100, None, user),
        "/account/runs": lambda: account_runs(20, None, user),
    }
    answers = {}
    with saved_runs.one_connection():
        for path, read in parts.items():
            try:
                answers[path] = {"status": 200, "body": read()}
            except HTTPException as exc:
                answers[path] = {"status": exc.status_code, "body": {"detail": exc.detail}}
    return {"parts": answers}


@router.delete(
    "/account",
    status_code=204,
    dependencies=[Depends(require_trusted_browser_origin)],
)
def delete_account_data(user: dict = Depends(get_current_user)):
    """Delete everything stored for the account, then the sign-in itself.

    The sign-in goes last and only when the rest succeeded: without it nobody could retry.
    """
    if billing.has_paid_plan(user["sub"]):
        # Deleting the account would leave a subscription charging a card nobody can manage.
        raise HTTPException(status_code=409, detail="Cancel your paid plan under Manage billing first, "
                                                    "then delete the account.")
    saved_runs.delete_all_runs(user["sub"])
    usage.delete_all(user["sub"])
    api_keys.delete_all(user["sub"])
    for remove in (billing.delete, account_settings.delete, teams.delete_all, shared_savings.delete_all):
        try:
            remove(user["sub"])
        except HTTPException as exc:
            if not isinstance(exc.__cause__, psycopg.errors.UndefinedTable):  # table not set up yet
                raise
    identity.delete(user["sub"])


@router.get("/billing/plans")
def billing_plans(response: Response, x_vercel_ip_country: str | None = Header(None)):
    """Plans and prices, plus the visitor's country (set by Vercel) so the site can pick a currency."""
    response.headers["Cache-Control"] = "private, no-store"  # one country's answer must not reach another
    return {**billing.public_plans(), "country": x_vercel_ip_country}


@router.get("/account/billing")
def account_billing(user: dict = Depends(get_current_user)):
    return {**billing.current(user["sub"]), "billing_enabled": billing.public_plans()["billing_enabled"]}


@router.post("/account/billing/checkout", dependencies=[Depends(require_trusted_browser_origin)])
def start_checkout(req: CheckoutRequest, user: dict = Depends(get_current_user),
                   x_vercel_ip_country: str | None = Header(None, include_in_schema=False)):
    return {"url": billing.checkout_url(user["sub"], user.get("email"), req.plan, req.currency, x_vercel_ip_country)}


@router.post("/account/billing/portal", dependencies=[Depends(require_trusted_browser_origin)])
def open_billing_portal(user: dict = Depends(get_current_user)):
    return {"url": billing.portal_url(user["sub"])}


@router.post("/account/billing/cancel", dependencies=[Depends(require_trusted_browser_origin)])
def cancel_billing(user: dict = Depends(get_current_user)):
    """Cancel at the end of the paid period, for providers without a customer portal (Razorpay)."""
    return {**billing.cancel_subscription(user["sub"]), "billing_enabled": True}


@router.get("/account/team")
def team_overview(user: dict = Depends(get_current_user)):
    return teams.overview(user["sub"])


@router.post("/account/team/invites", status_code=201, dependencies=[Depends(require_trusted_browser_origin)])
def team_invite(user: dict = Depends(get_current_user)):
    return teams.create_invite(user["sub"])


@router.post("/account/team/join", dependencies=[Depends(require_trusted_browser_origin)])
def team_join(req: TeamJoinRequest, user: dict = Depends(get_current_user)):
    return teams.join(user["sub"], user.get("email"), req.code)


@router.delete("/account/team/members/{member_id}", status_code=204,
               dependencies=[Depends(require_trusted_browser_origin)])
def team_remove(member_id: str, user: dict = Depends(get_current_user)):
    teams.remove(user["sub"], member_id)


@router.post("/account/team/leave", status_code=204, dependencies=[Depends(require_trusted_browser_origin)])
def team_leave(user: dict = Depends(get_current_user)):
    teams.leave(user["sub"])


@router.post("/billing/webhook/{provider_name}", include_in_schema=False)
async def billing_webhook(provider_name: str, request: Request):
    body = await request.body()
    return await run_in_threadpool(billing.handle_webhook, provider_name, body, request.headers)


@router.get("/account/usage")
def account_usage(days: int = Query(30, ge=1, le=365), user: dict = Depends(get_current_user)):
    summary = usage.summary(user["sub"], days)
    try:
        settings = account_settings.get(user["sub"])
    except HTTPException:
        settings = account_settings.public(None)  # settings table not set up yet: default price
    per_million = settings["price_per_million"]
    summary["money"] = {"price_model": settings["price_model"], "price_per_million": per_million,
                        "dollars_saved": round(summary["tokens_saved"] * per_million / 1_000_000, 4),
                        "prices_as_of": pricing.AS_OF}
    return summary


@router.get("/account/usage/week")
def account_usage_week(tz: str = Query("UTC", max_length=64, pattern=r"^[A-Za-z0-9_+/-]+$"),
                       user: dict = Depends(get_current_user)):
    """Tokens saved since Monday in the given IANA time zone, day by day, next to last week's total."""
    return usage.week(user["sub"], tz)


@router.get("/account/audit")
def account_audit(limit: int = Query(100, ge=1, le=500), before: str | None = Query(None, max_length=40),
                  user: dict = Depends(get_current_user)):
    """Receipts for this account's counted compressions: hashes and counts, never text."""
    if before:
        try:
            from datetime import datetime

            datetime.fromisoformat(before)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="before must be an ISO timestamp.") from exc
    return {"receipts": usage.audit(user["sub"], limit, before)}


@router.get("/account/settings")
def get_account_settings(user: dict = Depends(get_current_user)):
    return {**account_settings.get(user["sub"]), "price_presets": pricing.presets(),
            "prices_as_of": pricing.AS_OF, "email_on_account": bool(user.get("email")),
            "weekly_email_available": weekly_email.configured()}


@router.put("/account/settings", dependencies=[Depends(require_trusted_browser_origin)])
def put_account_settings(req: AccountSettingsRequest, user: dict = Depends(get_current_user)):
    if req.weekly_email and not weekly_email.configured():
        raise HTTPException(status_code=503, detail="The weekly email is not switched on yet.")
    return account_settings.update(user["sub"], user.get("email"), price_model=req.price_model,
                                   price_per_million=req.price_per_million, weekly_email=req.weekly_email)


@router.get("/cron/weekly-email", include_in_schema=False)
def cron_weekly_email(authorization: str | None = Header(default=None)):
    weekly_email.check_cron(authorization)
    return weekly_email.run()


_UNSUBSCRIBED = ("<!doctype html><meta charset=utf-8><title>Unsubscribed</title>"
                 "<body style='font-family:system-ui;max-width:32rem;margin:4rem auto'>"
                 "<h1>{title}</h1><p>{body}</p><p><a href='/account'>Your account</a></p>")


@router.get("/email/unsubscribe", include_in_schema=False, response_class=HTMLResponse)
def unsubscribe_page(token: str = Query("", max_length=100)):
    done = account_settings.unsubscribe(token)
    return HTMLResponse(_UNSUBSCRIBED.format(
        title="You are unsubscribed" if done else "Link not recognised",
        body="You will not get the weekly savings email any more. Switch it back on from your account."
        if done else "This unsubscribe link is not valid. Switch the email off from your account instead."),
        status_code=200 if done else 404)


@router.post("/email/unsubscribe", include_in_schema=False)
def unsubscribe_one_click(token: str = Query("", max_length=100)):
    """RFC 8058 one-click unsubscribe from the mail client's button."""
    return {"unsubscribed": account_settings.unsubscribe(token)}


@router.get("/account/api-keys")
def list_api_keys(user: dict = Depends(get_current_user)):
    return {"keys": api_keys.list_keys(user["sub"])}


@router.post(
    "/account/api-keys",
    status_code=201,
    dependencies=[Depends(require_trusted_browser_origin)],
)
def create_api_key(req: ApiKeyRequest, user: dict = Depends(get_current_user)):
    return api_keys.create_key(user["sub"], req.name)


@router.delete(
    "/account/api-keys/{key_id}",
    status_code=204,
    dependencies=[Depends(require_trusted_browser_origin)],
)
def revoke_api_key(key_id: uuid.UUID, user: dict = Depends(get_current_user)):
    if not api_keys.revoke_key(user["sub"], str(key_id)):
        raise HTTPException(status_code=404, detail="API key not found.")


@router.get("/account/runs")
def account_runs(
    limit: int = Query(20, ge=1, le=100),
    cursor: uuid.UUID | None = None,
    user: dict = Depends(get_current_user),
):
    runs, next_cursor = saved_runs.list_runs(
        user["sub"], limit=limit, cursor=str(cursor) if cursor else None
    )
    return {"runs": runs, "next_cursor": next_cursor}


@router.get("/account/runs/{run_id}")
def get_account_run(run_id: uuid.UUID, user: dict = Depends(get_current_user)):
    run = saved_runs.get_run(user["sub"], str(run_id))
    if run is None:
        raise HTTPException(status_code=404, detail="Saved item not found.")
    return run


@router.post(
    "/account/runs",
    status_code=201,
    dependencies=[Depends(require_trusted_browser_origin)],
)
def save_account_run(req: SavedRunRequest, user: dict = Depends(get_current_user)):
    return saved_runs.create_run(
        user["sub"], req.kind, req.title, req.original_text, req.result
    )


@router.delete(
    "/account/runs/{run_id}",
    status_code=204,
    dependencies=[Depends(require_trusted_browser_origin)],
)
def delete_account_run(run_id: uuid.UUID, user: dict = Depends(get_current_user)):
    if not saved_runs.delete_run(user["sub"], str(run_id)):
        raise HTTPException(status_code=404, detail="Saved item not found.")


@router.post("/benchmark")
def start_run(req: RunRequest):
    try:
        return {"id": benchmark_jobs.start(req)}
    except benchmark_jobs.JobRejected as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc


@router.get("/benchmark/runs/{job_id}")
def get_run(job_id: str):
    job = benchmark_jobs.get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="run not found")
    return job
