from fastapi import Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse

from app.dependencies.auth import LandlordDep
from app.dependencies.session import SessionDep
from app.services import listings
from app.utilities.flash import flash

from . import router, templates

# Which landlord actions the state machine allows from each status.
# This only decides which buttons to show; the service still enforces the rules.
LANDLORD_ACTIONS = {
    "pending": ["withdraw"],
    "provisional": ["resubmit", "withdraw"],
    "approved": ["activate", "withdraw"],
    "rejected": ["resubmit"],
    "active": ["deactivate", "withdraw"],
    "inactive": ["activate", "withdraw"],
    "admin_deactivated": [],
    "withdrawn": [],
}

SUCCESS_MESSAGES = {
    "activate": "Listing is now live for students.",
    "deactivate": "Listing hidden from students.",
    "withdraw": "Listing withdrawn.",
    "resubmit": "Listing resubmitted for review.",
}


@router.get("/landlord", response_class=HTMLResponse)
async def landlord_home_view(request: Request, user: LandlordDep, db: SessionDep):
    result = listings.list_for_landlord(user.id)
    rows = []
    for item in result.get("listings", []) if result.get("ok") else []:
        status_value = getattr(item["status"], "value", item["status"])
        rows.append({**item, "status": status_value,
                     "actions": LANDLORD_ACTIONS.get(status_value, [])})
    return templates.TemplateResponse(
        request=request,
        name="landlord.html",
        context={"user": user, "listings": rows},
    )


@router.post("/landlord/listings", name="landlord_create_listing")
async def landlord_create_listing(
    request: Request,
    user: LandlordDep,
    title: str = Form(...),
    area: str = Form(...),
    price: int = Form(...),
    amenities: str = Form(""),
    contact_phone: str = Form(...),
    contact_email: str = Form(...),
):
    result = listings.submit_listing(
        user.id,
        title=title, area=area, price=price, amenities=amenities,
        contact_phone=contact_phone, contact_email=contact_email,
    )
    if result.get("ok"):
        flash(request, "Listing submitted. It stays hidden until an admin approves it.")
    else:
        flash(request, result.get("error", "Could not submit listing."), "danger")
    return RedirectResponse(
        url=request.url_for("landlord_home_view"),
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post("/landlord/listings/{listing_id}/action", name="landlord_listing_action")
async def landlord_listing_action(
    request: Request,
    listing_id: int,
    user: LandlordDep,
    action: str = Form(...),
):
    result = listings.transition(user.id, listing_id, action)
    if result.get("ok"):
        flash(request, SUCCESS_MESSAGES.get(action, "Listing updated."))
    else:
        flash(request, result.get("error", "Could not update listing."), "danger")
    return RedirectResponse(
        url=request.url_for("landlord_home_view"),
        status_code=status.HTTP_303_SEE_OTHER,
    )