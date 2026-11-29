from fastapi import APIRouter, HTTPException, Depends, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi import status
from app.dependencies.session import SessionDep
from app.dependencies.auth import AuthDep, IsUserLoggedIn, get_current_user, is_admin
from app.utilities.query_params import OptionalIntQuery
from . import router, templates
from app.services import listings


@router.get("/app", response_class=HTMLResponse)
async def user_home_view(
    request: Request,
    user: AuthDep,
    db: SessionDep,
    area: str | None = None,
    max_price: OptionalIntQuery = None,
    amenity: str | None = None,
):
    browse_result = listings.browse_for_students(
        user.id,
        area=area,
        max_price=max_price,
        amenity=amenity,
    )
    return templates.TemplateResponse(
        request=request, 
        name="app.html",
        context={
            "user": user,
            "listings": browse_result.get("listings", []) if browse_result.get("ok") else [],
            "area": area or "",
            "max_price": max_price if max_price is not None else "",
            "amenity": amenity or "",
        }
    )