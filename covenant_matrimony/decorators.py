from functools import wraps
from django.shortcuts import redirect
from django.http import HttpResponseForbidden
from .models import ActivityLog


def get_user_role(user):
    """Get the role of a user from their StaffProfile."""
    if not user.is_authenticated:
        return None
    if user.is_superuser:
        return 'super_admin'
    try:
        return user.staff_profile.role
    except Exception:
        return 'user'


def role_required(allowed_roles, login_url='login'):
    def decorator(view_func):
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect(login_url)

            # Use the role attached by middleware if available, otherwise fetch it
            role = getattr(request, 'role', get_user_role(request.user))

            if role not in allowed_roles:
                log_action(request, 'unauthorized_access', 'Security', 
                           description=f"User {request.user.username} (role: {role}) tried to access {request.path}")
                return redirect('unauthorized')

            return view_func(request, *args, **kwargs)

        return wrapper
    return decorator



def super_admin_required(view_func):
    """Shortcut decorator: only Super Admins."""
    return role_required(['super_admin'], login_url='super_admin_login')(view_func) 


def branch_admin_required(view_func):
    """Shortcut decorator: only Branch Admins (and Super Admin as override)."""
    return role_required(['super_admin', 'branch_admin'])(view_func)


def church_admin_required(view_func):
    return role_required(['super_admin', 'church_admin'])(view_func)


def log_action(request, action, target_type, target_id=None, description=None):
    return ActivityLog.log(
        request=request,
        action=action,
        target_type=target_type,
        target_id=target_id,
        description=description,
    )

def onboarding_required(view_func):
    """Decorator to enforce the linear onboarding flow for regular users."""
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return redirect('login')
        
        # Only apply to regular matrimony members
        role = getattr(request, 'role', get_user_role(request.user))
        if role == 'user':
            profile = getattr(request.user, 'matrimony_profile', None)
            if profile:
                # 1. Verification Check
                if profile.status != 'verified':
                    return redirect('account_verification')
                
                # 2. Subscription Check
                subscription = profile.subscriptions.filter(is_active=True).first()
                if not subscription or subscription.payment_status != 'verified':
                    return redirect('subscription_page')
                    
        return view_func(request, *args, **kwargs)
    return wrapper
