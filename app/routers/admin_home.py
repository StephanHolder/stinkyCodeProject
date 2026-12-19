from fastapi import Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.dependencies.auth import AdminDep
from app.dependencies.session import SessionDep
from app.services import listings
from app.utilities.flash import flash
from . import router, templates


@router.get("/admin", response_class=HTMLResponse)
async def admin_home_view(
    request: Request,
    user: AdminDep,
    db: SessionDep,
    page: int = 1,
):
    if page < 1:
        raise HTTPException(status_code=400, detail="page must be positive")
    queue = listings.moderation_queue(page=page)
    manageable_listings = listings.list_all(status="approved") + listings.list_all(
        status="active"
    )
    return templates.TemplateResponse(
        request=request,
        name="admin.html",
        context={
            "user": user,
            "manageable_listings": manageable_listings,
            **queue,
        },
    )


@router.post("/admin/listings/{listing_id}/moderate", name="admin_moderate_listing")
async def admin_moderate_listing(
    request: Request,
    listing_id: int,
    user: AdminDep,
    action: str = Form(...),
    rejection_reason: str = Form(""),
    deactivation_reason: str = Form(""),
):
    result = listings.transition(
        user.id,
        listing_id,
        action,
        rejection_reason=rejection_reason,
        deactivation_reason=deactivation_reason,
    )
    if result.get("ok"):
        messages = {
            "approve": "Listing approved; it remains hidden until the landlord activates it.",
            "provisionally_accept": "Listing provisionally accepted; it remains hidden.",
            "reject": "Listing rejected; the landlord can see the reason.",
            "force_deactivate": "Listing force-deactivated.",
        }
        flash(request, messages.get(action, "Listing updated."))
    else:
        flash(request, result.get("error", "Could not update listing."), "danger")

    return RedirectResponse(
        url=request.url_for("admin_home_view"),
        status_code=status.HTTP_303_SEE_OTHER,
    )
