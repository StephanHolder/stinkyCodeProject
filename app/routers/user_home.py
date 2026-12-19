from fastapi import Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.exc import IntegrityError

from app.dependencies.auth import AuthDep
from app.dependencies.session import SessionDep
from app.repositories.user import UserRepository
from app.services import listings
from app.services.auth_service import AuthService
from app.utilities.flash import flash
from app.utilities.query_params import OptionalIntQuery

from . import router, templates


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


@router.post("/app/student-id")
async def authenticate_student_account(
    request: Request,
    user: AuthDep,
    db: SessionDep,
    student_id: str = Form(),
):
    auth_service = AuthService(UserRepository(db))
    try:
        auth_service.authenticate_student_account(user.id, student_id)
        flash(request, "Student ID added. You can now sign in with your student ID.")
    except ValueError as exc:
        flash(request, str(exc), "danger")
    except IntegrityError:
        flash(request, "That student ID is already linked to an account", "danger")
    return RedirectResponse(
        url=request.url_for("user_home_view"),
        status_code=status.HTTP_303_SEE_OTHER,
    )