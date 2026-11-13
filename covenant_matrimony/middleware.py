from .decorators import get_user_role
from .models import StaffProfile

class RoleContextMiddleware:
    """
    Middleware to attach user role and assigned branch/church to the request object.
    This simplifies access control and data scoping in views and templates.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            # Attach role to request
            request.role = get_user_role(request.user)
            
            # Attach branch and church if they are a staff member
            request.branch = None
            request.church = None
            
            try:
                profile = request.user.staff_profile
                request.branch = profile.branch
                request.church = profile.church
            except StaffProfile.DoesNotExist:
                pass
        else:
            request.role = None
            request.branch = None
            request.church = None

        response = self.get_response(request)
        return response
