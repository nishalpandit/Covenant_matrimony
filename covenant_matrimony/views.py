from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils import timezone
from django.http import JsonResponse
from django.core.paginator import Paginator
from django.views.decorators.http import require_POST
from django.views.decorators.csrf import ensure_csrf_cookie
from datetime import timedelta
import random
from django.core.cache import cache
import logging
logger = logging.getLogger(__name__)

# ── Upload validation constants ──
ALLOWED_IMAGE_TYPES = {'image/jpeg', 'image/png', 'image/webp', 'image/gif'}
ALLOWED_DOC_TYPES = ALLOWED_IMAGE_TYPES | {'application/pdf'}
MAX_UPLOAD_SIZE_MB = 5
MAX_UPLOAD_SIZE_BYTES = MAX_UPLOAD_SIZE_MB * 1024 * 1024

from .models import (
    RegisterLead, Branch, Church, StaffProfile, MatrimonyProfile,
    Verification, Match, Meeting, ActivityLog, ChurchMember,
    Subscription, PrayerRequest, Document, MATCH_STATUS_CHOICES, SubscriptionPlan,
    ContactMessage, SuccessfulMarriage, PasswordResetOTP, Notification,
    DeletionRequest,
)
from .decorators import (
    get_user_role, role_required,
    super_admin_required, branch_admin_required, church_admin_required,
    log_action, onboarding_required
)
from .forms import LoginForm, UserRegistrationForm
import re


def normalize_phone(phone):
    """
    Normalize a phone number by stripping spaces, dashes, parentheses,
    and the Indian country code (+91 / 091 / 0 prefix).
    Returns a 10-digit string when possible, or the cleaned digits otherwise.
    """
    if not phone:
        return phone
    # Remove all non-digit characters except leading '+'
    cleaned = re.sub(r'[^\d+]', '', phone.strip())
    # Strip Indian country code variants
    if cleaned.startswith('+91') and len(cleaned) > 12:
        cleaned = cleaned[3:]
    elif cleaned.startswith('91') and len(cleaned) > 11:
        cleaned = cleaned[2:]
    elif cleaned.startswith('091'):
        cleaned = cleaned[3:]
    elif cleaned.startswith('0') and len(cleaned) == 11:
        cleaned = cleaned[1:]
    # Remove any remaining '+' (shouldn't be there after above)
    cleaned = cleaned.replace('+', '')
    return cleaned


# ══════════════════════════════════════════════
# PUBLIC VIEWS
# ══════════════════════════════════════════════

def index(request):
    featured_profiles = cache.get('featured_profiles_v2')
    if not featured_profiles:
        profiles_qs = MatrimonyProfile.objects.filter(
            status='verified',
            profile_photo__isnull=False
        ).exclude(profile_photo='')
        
        # Filter out duplicates by full_name (common with test data)
        unique_profiles = []
        seen_names = set()
        for p in profiles_qs:
            if p.full_name not in seen_names:
                unique_profiles.append(p)
                seen_names.add(p.full_name)
        
        if len(unique_profiles) > 6:
            featured_profiles = random.sample(unique_profiles, 6)
        else:
            featured_profiles = unique_profiles
            
        cache.set('featured_profiles_v2', featured_profiles, 86400) # 24 hours
    plans = SubscriptionPlan.objects.filter(is_active=True).order_by('sort_order')
    return render(request, 'index.html', {'featured_profiles': featured_profiles, 'plans': plans})


def unauthorized(request):
    return render(request, 'unauthorized.html')


def terms_view(request):
    return render(request, 'terms.html')

def terms_church_view(request):
    return render(request, 'terms_church.html')

def terms_branch_view(request):
    return render(request, 'terms_branch.html')

def about_view(request):
    return render(request, 'about.html')

def resources_view(request):
    return render(request, 'resources.html')

def matching_process_view(request):
    return render(request, 'matching_process.html')


@ensure_csrf_cookie
def contact(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        email = request.POST.get('email')
        phone = request.POST.get('phone')
        subject = request.POST.get('subject')
        message = request.POST.get('message')
        
        if name and email and subject and message:
            ContactMessage.objects.create(
                name=name,
                email=email,
                phone=phone,
                subject=subject,
                message=message
            )
            messages.success(request, 'Your message has been sent successfully. We will get back to you soon!')
            return redirect('contact')
            
    return render(request, 'contact.html')


@ensure_csrf_cookie
def save_lead(request):
    if request.method == 'POST':
        name = request.POST.get('fname')
        phone = request.POST.get('phone')
        profile_for = request.POST.get('profile_for', 'myself')
        if name and phone:
            RegisterLead.objects.update_or_create(
                phone=phone,
                defaults={'name': name, 'profile_for': profile_for}
            )
            # Store lead data in session instead of URL params (security)
            request.session['lead_profile_for'] = profile_for
            request.session['lead_full_name'] = name
            request.session['lead_phone'] = phone
            return redirect('register')
    return redirect('register')


# ══════════════════════════════════════════════
# AUTHENTICATION
# ══════════════════════════════════════════════

@ensure_csrf_cookie
def super_admin_login(request):
    if request.user.is_authenticated:
        if get_user_role(request.user) == 'super_admin':
            return redirect('sa_dashboard')
        else:
            logout(request)

    next_url = request.GET.get('next') or request.POST.get('next')

    if request.method == 'POST' and request.POST.get('is_submitted') == 'true':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')

        user = authenticate(request, username=username, password=password)

        if user is not None:
            actual_role = get_user_role(user)

            if actual_role == 'super_admin':
                login(request, user)
                ActivityLog.log(request, 'login', 'User', 
                           description=f"Super Admin {user.username} logged in via dedicated portal")
                if next_url and next_url != 'None':
                    return redirect(next_url)
                return redirect('sa_dashboard')
            else:
                messages.error(request, 'This portal is restricted to Super Admins only.')
                return render(request, 'super_admin/login.html', {'next': next_url})
        else:
            messages.error(request, 'Invalid administrator credentials.')
            return render(request, 'super_admin/login.html', {'next': next_url})

    return render(request, 'super_admin/login.html', {'next': next_url})


@ensure_csrf_cookie
def login_view(request):
    if request.user.is_authenticated:
        return _redirect_by_role(request.user)

    initial_role = 'user'
    entered_username = ''

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if not form.is_valid():
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)
            return render(request, 'user_login.html', {'mode': 'login', 'initial_role': initial_role})

        username = form.cleaned_data['username']
        password = form.cleaned_data['password']
        role_tab = 'user'
        next_url = form.cleaned_data.get('next')
        entered_username = username  # Preserve for re-display on error

        # Allow login via CM-ID, Email, or Phone
        actual_username = username
        normalized = normalize_phone(username)
        
        if username.upper().startswith('CM-'):
            profile = MatrimonyProfile.objects.filter(cm_id__iexact=username).first()
            if profile and profile.user:
                actual_username = profile.user.username
        elif '@' in username:
            # Try MatrimonyProfile.email first
            profile = MatrimonyProfile.objects.filter(email__iexact=username).first()
            if profile and profile.user:
                actual_username = profile.user.username
            else:
                # Fallback: check User.email directly
                user_by_email = User.objects.filter(email__iexact=username).first()
                if user_by_email:
                    actual_username = user_by_email.username
        else:
            # Phone login — try normalized version against profile phone and username
            profile = MatrimonyProfile.objects.filter(phone=normalized).first()
            if not profile:
                profile = MatrimonyProfile.objects.filter(phone=username).first()
            if not profile:
                # Also try matching against the raw input without spaces
                clean_username = username.replace(' ', '')
                profile = MatrimonyProfile.objects.filter(phone=clean_username).first()
                
            if profile and profile.user:
                actual_username = profile.user.username
            else:
                # Fallback: try normalized phone as username directly
                if User.objects.filter(username=normalized).exists():
                    actual_username = normalized
                elif User.objects.filter(username=username.replace(' ', '')).exists():
                    actual_username = username.replace(' ', '')

        user = authenticate(request, username=actual_username, password=password)

        if user is not None:
            actual_role = get_user_role(user)

            if actual_role == 'super_admin':
                messages.error(request, 'Super Admins must log in using the dedicated administrator portal.')
                return render(request, 'user_login.html', {'mode': 'login', 'initial_role': role_tab, 'entered_username': entered_username})

            if actual_role != 'user':
                messages.error(request, 'This account is not authorized for this login type.')
                return render(request, 'user_login.html', {'mode': 'login', 'initial_role': role_tab, 'entered_username': entered_username})

            login(request, user)
            ActivityLog.log(request, 'login', 'User', 
                       description=f"User {user.username} logged in as {actual_role}")

            if next_url and next_url != 'None':
                return redirect(next_url)
                
            return _redirect_by_role(user)
        else:
            messages.error(request, 'Invalid username or password.')
            return render(request, 'user_login.html', {'mode': 'login', 'initial_role': role_tab, 'entered_username': entered_username})

    mode = request.GET.get('mode', 'login')
    return render(request, 'user_login.html', {'mode': mode, 'initial_role': initial_role})


# ══════════════════════════════════════════════
# FORGOT PASSWORD (OTP VIA EMAIL)
# ══════════════════════════════════════════════

@ensure_csrf_cookie
def forgot_password_view(request):
    """Step 1: User enters their registered email to receive an OTP."""
    if request.method == 'POST':
        email = request.POST.get('email', '').strip()

        if not email:
            messages.error(request, 'Please enter your email address.')
            return render(request, 'forgot_password.html')

        # Find user by email on MatrimonyProfile
        profile = MatrimonyProfile.objects.filter(email__iexact=email).first()
        if not profile or not profile.user:
            # Don't reveal if email exists (security)
            messages.success(request, 'If this email is registered, you will receive an OTP shortly.')
            return render(request, 'forgot_password.html')

        user = profile.user

        # Rate limiting: max 3 OTPs per email per hour
        from .models import PasswordResetOTP
        one_hour_ago = timezone.now() - timedelta(hours=1)
        recent_count = PasswordResetOTP.objects.filter(
            email__iexact=email, created_at__gte=one_hour_ago
        ).count()

        if recent_count >= 3:
            messages.error(request, 'Too many OTP requests. Please try again after some time.')
            return render(request, 'forgot_password.html')

        # Invalidate any previous unused OTPs for this user
        PasswordResetOTP.objects.filter(user=user, is_used=False).update(is_used=True)

        # Generate 6-digit OTP
        import random
        otp_code = f"{random.randint(100000, 999999)}"

        # Save OTP with 10-minute expiry
        otp_obj = PasswordResetOTP.objects.create(
            user=user,
            otp=otp_code,
            email=email,
            expires_at=timezone.now() + timedelta(minutes=10),
        )

        # Send email
        from django.core.mail import send_mail
        try:
            send_mail(
                subject='Your Password Reset OTP — Covenant Matrimony',
                message=(
                    f'Dear {profile.full_name},\n\n'
                    f'Your OTP for password reset is: {otp_code}\n\n'
                    f'This code is valid for 10 minutes. Do not share it with anyone.\n\n'
                    f'If you did not request this, please ignore this email.\n\n'
                    f'God Bless,\n'
                    f'Covenant Matrimony Team'
                ),
                from_email=None,  # Uses DEFAULT_FROM_EMAIL
                recipient_list=[email],
                fail_silently=False,
            )
            messages.success(request, 'OTP has been sent to your email address.')
        except Exception as e:
            logger.error(f"Failed to send OTP email to {email}: {e}")
            print(f"[OTP EMAIL FAILED] Recipient: {email} | Error: {e}", flush=True)
            messages.error(request, f'Failed to send OTP to {email}: {e}')
            return render(request, 'forgot_password.html')

        # Store email in session for the next steps
        request.session['reset_email'] = email
        return redirect('verify_otp')

    return render(request, 'forgot_password.html')


@ensure_csrf_cookie
def verify_otp_view(request):
    """Step 2: User enters the 6-digit OTP they received via email."""
    email = request.session.get('reset_email')
    if not email:
        messages.error(request, 'Session expired. Please start the process again.')
        return redirect('forgot_password')

    if request.method == 'POST':
        # Collect OTP from 6 individual digit fields
        otp_digits = [request.POST.get(f'otp{i}', '') for i in range(1, 7)]
        entered_otp = ''.join(otp_digits)

        if len(entered_otp) != 6 or not entered_otp.isdigit():
            messages.error(request, 'Please enter a valid 6-digit OTP.')
            return render(request, 'verify_otp.html', {'email': email})

        from .models import PasswordResetOTP
        otp_obj = PasswordResetOTP.objects.filter(
            email__iexact=email,
            otp=entered_otp,
            is_used=False,
        ).order_by('-created_at').first()

        if not otp_obj:
            messages.error(request, 'Invalid OTP. Please check and try again.')
            return render(request, 'verify_otp.html', {'email': email})

        if otp_obj.is_expired():
            messages.error(request, 'This OTP has expired. Please request a new one.')
            return render(request, 'verify_otp.html', {'email': email})

        # OTP is valid — store verification in session
        request.session['otp_verified'] = True
        request.session['reset_user_id'] = otp_obj.user.id
        request.session['otp_id'] = otp_obj.id
        return redirect('reset_password')

    return render(request, 'verify_otp.html', {'email': email})


@ensure_csrf_cookie
def reset_password_view(request):
    """Step 3: User sets a new password after successful OTP verification."""
    if not request.session.get('otp_verified'):
        messages.error(request, 'Please verify your OTP first.')
        return redirect('forgot_password')

    user_id = request.session.get('reset_user_id')
    otp_id = request.session.get('otp_id')

    if not user_id:
        messages.error(request, 'Session expired. Please start the process again.')
        return redirect('forgot_password')

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        messages.error(request, 'User not found. Please start the process again.')
        return redirect('forgot_password')

    if request.method == 'POST':
        new_password = request.POST.get('new_password', '')
        confirm_password = request.POST.get('confirm_password', '')

        if not new_password or not confirm_password:
            messages.error(request, 'Please fill in both password fields.')
            return render(request, 'reset_password.html')

        if new_password != confirm_password:
            messages.error(request, 'Passwords do not match.')
            return render(request, 'reset_password.html')

        if len(new_password) < 8:
            messages.error(request, 'Password must be at least 8 characters long.')
            return render(request, 'reset_password.html')

        # Update the password
        user.set_password(new_password)
        user.save()

        # Mark the OTP as used
        from .models import PasswordResetOTP
        if otp_id:
            PasswordResetOTP.objects.filter(id=otp_id).update(is_used=True)

        # Clean up session
        for key in ['reset_email', 'otp_verified', 'reset_user_id', 'otp_id']:
            request.session.pop(key, None)

        messages.success(request, 'Your password has been reset successfully! Please login with your new password.')
        return redirect('login')

    return render(request, 'reset_password.html')


@ensure_csrf_cookie
def partner_login_view(request):
    if request.user.is_authenticated:
        return _redirect_by_role(request.user)

    initial_role = request.GET.get('role', 'church')
    if initial_role not in ['church', 'branch']:
        initial_role = 'church'

    if request.method == 'POST':
        form = LoginForm(request.POST)
        if not form.is_valid():
            for field, errors in form.errors.items():
                for error in errors:
                    messages.error(request, error)
            return render(request, 'partner_login.html', {'mode': 'login', 'initial_role': initial_role})

        username = form.cleaned_data['username']
        password = form.cleaned_data['password']
        role_tab = form.cleaned_data['role_tab'] or 'church'
        if role_tab not in ['church', 'branch']:
            role_tab = 'church'
        next_url = form.cleaned_data.get('next')

        # Allow login via Email or Phone
        actual_username = username
        normalized = normalize_phone(username)
        
        if '@' in username:
            user_obj = User.objects.filter(email__iexact=username).first()
            if user_obj:
                actual_username = user_obj.username
        else:
            staff = StaffProfile.objects.filter(phone=normalized).first()
            if not staff:
                staff = StaffProfile.objects.filter(phone=username).first()
            if not staff:
                clean_username = username.replace(' ', '')
                staff = StaffProfile.objects.filter(phone=clean_username).first()
                
            if staff and staff.user:
                actual_username = staff.user.username
            else:
                if User.objects.filter(username=normalized).exists():
                    actual_username = normalized
                elif User.objects.filter(username=username.replace(' ', '')).exists():
                    actual_username = username.replace(' ', '')

        user = authenticate(request, username=actual_username, password=password)

        if user is not None:
            actual_role = get_user_role(user)

            if actual_role == 'super_admin':
                messages.error(request, 'Super Admins must log in using the dedicated administrator portal.')
                return render(request, 'partner_login.html', {'mode': 'login', 'initial_role': role_tab})

            role_map = {
                'church': 'church_admin',
                'branch': 'branch_admin',
            }
            expected_role = role_map.get(role_tab, 'church_admin')

            if actual_role != expected_role:
                messages.error(request, 'This account is not authorized for this login type.')
                return render(request, 'partner_login.html', {'mode': 'login', 'initial_role': role_tab})

            login(request, user)
            ActivityLog.log(request, 'login', 'User', 
                       description=f"User {user.username} logged in as {actual_role}")

            if next_url and next_url != 'None':
                return redirect(next_url)
                
            return _redirect_by_role(user)
        else:
            messages.error(request, 'Invalid username or password.')
            return render(request, 'partner_login.html', {'mode': 'login', 'initial_role': role_tab})

    mode = request.GET.get('mode', 'login')
    return render(request, 'partner_login.html', {'mode': mode, 'initial_role': initial_role})


from django.urls import reverse

@ensure_csrf_cookie
def register_view(request):
    if request.user.is_authenticated:
        return _redirect_by_role(request.user)

    if request.method == 'POST':
        form = UserRegistrationForm(request.POST)

        if not form.is_valid():
            # Show the first validation error to the user
            error_msg = "Please correct the errors below."
            for field, errors in form.errors.items():
                for error in errors:
                    error_msg = error
                    messages.error(request, error)
                    break # just get first error
                break
            
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': error_msg})
                
            return render(request, 'user_login.html', {'mode': 'register'})

        # All data is validated — use cleaned_data
        cd = form.cleaned_data
        # Attach form reference so the helper can call get_sibling_details()
        cd['_form_ref'] = form

        try:
            # Online users are not assigned to any branch or church.
            # They will be assigned later if a branch/church admin claims them.
            user, profile = _create_user_and_profile(
                request,
                phone=cd['phone'],
                full_name=cd['full_name'],
                email=cd['email'],
                password=cd['password'],
                branch=None,
                status='pending',
                user_type='online_user',
                use_form_data=cd,
            )

            messages.success(request, 'Registration successful! You can now login with your phone number and password.')
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
                return JsonResponse({'success': True, 'redirect_url': reverse('login')})
            return redirect('login')

        except Exception as e:
            # If user was partially created, clean up
            if 'user' in locals() and user.pk:
                user.delete()
            error_msg = 'An error occurred during registration. Please try again.'
            messages.error(request, error_msg)
            logger.exception('Registration error for phone=%s', cd.get('phone', 'unknown'))
            
            if request.headers.get('x-requested-with') == 'XMLHttpRequest' or request.META.get('HTTP_X_REQUESTED_WITH') == 'XMLHttpRequest':
                return JsonResponse({'success': False, 'error': error_msg})
                
            return render(request, 'user_login.html', {'mode': 'register'})

    # Pass lead data from session (stored by save_lead) and clear it
    lead_context = {
        'mode': 'register',
        'lead_profile_for': request.session.pop('lead_profile_for', ''),
        'lead_full_name': request.session.pop('lead_full_name', ''),
        'lead_phone': request.session.pop('lead_phone', ''),
    }
    return render(request, 'user_login.html', lead_context)


@ensure_csrf_cookie
def register_church_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        church_name = request.POST.get('church_name')
        denomination = request.POST.get('denomination')
        pastor_name = request.POST.get('pastor_name')
        phone = request.POST.get('phone')
        address = request.POST.get('address')
        state = request.POST.get('state')
        city = request.POST.get('city')
        member_count = request.POST.get('member_count', 0)
        pastor_photo = request.FILES.get('pastor_photo')
        
        if User.objects.filter(username=username).exists():
            messages.error(request, 'Username already exists.')
            return redirect('partner_login')
            
        try:
            # Create the user
            user = User.objects.create_user(username=username, password=password, email=username if '@' in username else '')
            # Create the staff profile
            staff = StaffProfile.objects.create(user=user, role='church_admin', phone=phone)
            # Create the Church
            church = Church.objects.create(
                name=church_name, denomination=denomination, pastor_name=pastor_name, phone=phone, email=username if '@' in username else '',
                address=address, state=state, city=city, member_count=member_count,
                pastor_photo=pastor_photo, admin_user=user, is_approved=False
            )
            staff.church = church
            staff.save()
            
            # Login and redirect
            login(request, user)
            messages.success(request, 'Church registered successfully! Awaiting admin approval.')
            return redirect('ca_dashboard')
        except Exception as e:
            logger.exception('Error registering church')
            messages.error(request, 'Error registering church.')
            return redirect('partner_login')
    return redirect('partner_login')


@ensure_csrf_cookie
def register_branch_view(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        contact_name = request.POST.get('branch_contact_name')
        mobile = request.POST.get('branch_mobile')
        church_name = request.POST.get('branch_church_name')
        denomination = request.POST.get('branch_denomination')
        state = request.POST.get('branch_state', '')
        city = request.POST.get('branch_city', '')
        
        if User.objects.filter(username=email).exists():
            messages.error(request, 'Email already exists.')
            return redirect('partner_login')
            
        try:
            user = User.objects.create_user(username=email, password=password, email=email)
            # Create Branch
            branch = Branch.objects.create(name=church_name, phone=mobile, city=city, state=state, is_active=False)
            # Create Staff Profile
            staff = StaffProfile.objects.create(user=user, role='branch_admin', phone=mobile, branch=branch)
            
            login(request, user)
            messages.success(request, 'Branch registered successfully! Awaiting admin approval.')
            return redirect('branch_admin_dashboard')
        except Exception as e:
            logger.exception('Error registering branch')
            messages.error(request, 'Error registering branch.')
            return redirect('partner_login')
    return redirect('partner_login')



def logout_view(request):
    if request.user.is_authenticated:
        ActivityLog.log(request, 'logout', 'User', 
                   description=f"User {request.user.username} logged out")
    logout(request)
    return redirect('index')


def _redirect_by_role(user):
    """Redirect user to the correct dashboard based on their role."""
    role = get_user_role(user)
    if role == 'super_admin':
        return redirect('sa_dashboard')
    elif role == 'branch_admin':
        return redirect('branch_admin_dashboard')
    elif role == 'church_admin':
        return redirect('ca_dashboard')
    else:
        return redirect('user_dashboard')  # Matrimony members go to their dashboard


# ══════════════════════════════════════════════
# BRANCH ADMIN VIEWS
# ══════════════════════════════════════════════

@login_required
@branch_admin_required
def branch_admin_dashboard(request):
    branch = _get_user_branch(request.user)
    profiles = MatrimonyProfile.objects.select_related('user', 'church').filter(branch=branch) if branch else MatrimonyProfile.objects.none()

    context = {
        'total_profiles': profiles.count(),
        'pending_verifications': profiles.filter(status__in=['pending', 'docs_review']).count(),
        'verified_profiles': profiles.filter(status='verified').count(),
        'active_matches': Match.objects.filter(
            Q(profile_groom__branch=branch) | Q(profile_bride__branch=branch), 
            status__in=['proposed', 'interest_sent', 'accepted']
        ).count() if branch else 0,
        'meetings_scheduled': Meeting.objects.filter(
            Q(match__profile_groom__branch=branch) | Q(match__profile_bride__branch=branch), 
            status='scheduled'
        ).count() if branch else 0,
        'recent_profiles': profiles.order_by('-created_at')[:5],
        'upcoming_meetings': Meeting.objects.filter(
            Q(match__profile_groom__branch=branch) | Q(match__profile_bride__branch=branch), 
            status='scheduled'
        ).order_by('date', 'time')[:5] if branch else [],
    }
    return render(request, 'branch_admin/index.html', context)


@login_required
@branch_admin_required
def branch_admin_profiles(request):
    branch = _get_user_branch(request.user)
    search_query = request.GET.get('search', '').strip()
    profiles = MatrimonyProfile.objects.select_related('user', 'church').filter(branch=branch) if branch else MatrimonyProfile.objects.none()
    
    if search_query:
        from django.db.models import Q
        profiles = profiles.filter(Q(full_name__icontains=search_query) | Q(cm_id__icontains=search_query))
        
    return render(request, 'branch_admin/ba-profiles.html', {'profiles': profiles, 'search_query': search_query})


@login_required
@branch_admin_required
def branch_admin_add_member(request):
    """Branch Admin adds a member (offline, verified directly)."""
    branch = _get_user_branch(request.user)
    if not branch:
        messages.error(request, "You are not assigned to a branch.")
        return redirect('branch_admin_profiles')

    if request.method == 'POST':
        # 1. Extract & Validate
        phone = request.POST.get('phone', '').strip()
        email = request.POST.get('email', '').strip()
        full_name = request.POST.get('full_name', '').strip()
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        church_id = request.POST.get('church_id')
        custom_church = request.POST.get('custom_church', '').strip()
        payment_status = request.POST.get('payment_status', 'pending')

        if not password or password != confirm_password:
            messages.error(request, 'Passwords do not match or are empty.')
            return redirect('branch_admin_add_member')

        if User.objects.filter(username=phone).exists() or MatrimonyProfile.objects.filter(phone=phone).exists():
            messages.error(request, 'An account with this phone number already exists.')
            return redirect('branch_admin_add_member')

        if email and MatrimonyProfile.objects.filter(email__iexact=email).exists():
            messages.error(request, 'An account with this email address already exists.')
            return redirect('branch_admin_add_member')

        # Age check
        dob_str = request.POST.get('date_of_birth')
        gender = request.POST.get('gender')
        if dob_str and gender:
            from datetime import datetime, date
            try:
                dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
                today = date.today()
                age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
                if gender.lower() == 'male' and age < 21:
                    messages.error(request, 'Men must be at least 21 years old.')
                    return redirect('branch_admin_add_member')
                elif gender.lower() == 'female' and age < 18:
                    messages.error(request, 'Women must be at least 18 years old.')
                    return redirect('branch_admin_add_member')
            except ValueError:
                pass

        try:
            # Resolve Church
            church = None
            church_name_str = custom_church
            if church_id and church_id != 'other':
                church = Church.objects.filter(id=church_id, branch=branch).first()
                if church:
                    church_name_str = church.name

            user, profile = _create_user_and_profile(
                request,
                phone=phone,
                full_name=full_name,
                email=email,
                password=password,
                branch=branch,
                church=church,
                church_name=church_name_str,
                status='verified',
                user_type='branch_member',
            )

            # Create a subscription based on selected payment status
            Subscription.objects.create(
                profile=profile,
                plan='basic',
                amount=0,
                payment_status=payment_status,
                is_active=(payment_status == 'verified'),
                verified_by=request.user if payment_status == 'verified' else None,
            )

            # Mark documents as approved (offline verification)
            profile.documents.update(
                status='approved',
                verified_by=request.user,
                verified_at=timezone.now(),
            )

            # Create Verification record (fully approved)
            Verification.objects.create(
                profile=profile,
                branch_admin=request.user,
                doc_status='approved',
                doc_reviewed_at=timezone.now(),
                doc_notes="Verified offline by Branch Admin.",
                spiritual_status='approved',
                baptism_confirmed=profile.is_baptized,
                membership_confirmed=True,
                character_confirmed=True,
                spiritual_reviewed_at=timezone.now(),
            )

            ActivityLog.log(
                request, 'added_member_offline', 'MatrimonyProfile', profile.cm_id,
                f"Branch Admin added offline member {full_name} and verified offline"
            )

            messages.success(request, f'Offline member {full_name} added and verified successfully! (CM-ID: {profile.cm_id})')
            return redirect('branch_admin_profiles')

        except Exception as e:
            messages.error(request, 'An error occurred while adding the member. Please try again.')
            logger.exception('Branch admin add member error for phone=%s', phone)
            return redirect('branch_admin_add_member')

    churches = Church.objects.filter(branch=branch, is_approved=True)
    return render(request, 'branch_admin/ba-add-member.html', {
        'branch': branch,
        'churches': churches
    })

@login_required
@branch_admin_required
def branch_admin_edit_member(request, profile_id):
    branch = _get_user_branch(request.user)
    profile = get_object_or_404(MatrimonyProfile, id=profile_id, branch=branch)
    
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        
        if email and MatrimonyProfile.objects.exclude(id=profile.id).filter(email__iexact=email).exists():
            messages.error(request, 'An account with this email address already exists.')
        else:
            profile.full_name = full_name
            profile.email = email
            profile.gender = request.POST.get('gender', profile.gender)
            profile.marital_status = request.POST.get('marital_status', profile.marital_status)
            profile.height = request.POST.get('height', profile.height)
            profile.complexion = request.POST.get('complexion', profile.complexion)
            profile.mother_tongue = request.POST.get('mother_tongue', profile.mother_tongue)
            
            # Spiritual Details
            profile.denomination = request.POST.get('denomination', profile.denomination)
            profile.church_name = request.POST.get('custom_church', profile.church_name)
            profile.is_baptized = request.POST.get('is_baptized') == 'True'
            profile.nationality = request.POST.get('nationality', profile.nationality)
            profile.languages_known = request.POST.get('languages_known', profile.languages_known)
            
            # Family Details
            profile.father_name = request.POST.get('father_name', profile.father_name)
            profile.father_occupation = request.POST.get('father_occupation', profile.father_occupation)
            profile.mother_name = request.POST.get('mother_name', profile.mother_name)
            profile.mother_occupation = request.POST.get('mother_occupation', profile.mother_occupation)
            profile.weight = request.POST.get('weight', profile.weight)
            
            profile.has_siblings = request.POST.get('has_siblings') == 'True'
            if profile.has_siblings:
                bm = request.POST.get('siblings_married', 0) or 0
                bu = request.POST.get('brothers_unmarried', 0) or 0
                sm = request.POST.get('sisters_married', 0) or 0
                su = request.POST.get('sisters_unmarried', 0) or 0
                total = request.POST.get('siblings_total', 0) or 0
                profile.sibling_details = f"Brothers Married: {bm}, Brothers Unmarried: {bu}, Sisters Married: {sm}, Sisters Unmarried: {su}"
            else:
                profile.sibling_details = ''
            
            # Education & Career
            profile.education = request.POST.get('education', profile.education)
            profile.additional_qualifications = request.POST.get('additional_qualifications', profile.additional_qualifications)
            profile.willingness_to_relocate = request.POST.get('willingness_to_relocate', profile.willingness_to_relocate)
            profile.profession = request.POST.get('profession', profile.profession)
            profile.job_title = request.POST.get('job_title', profile.job_title)
            profile.company = request.POST.get('company', profile.company)
            profile.monthly_income = request.POST.get('monthly_income', profile.monthly_income)
            profile.work_location = request.POST.get('work_location', profile.work_location)
            
            dob_str = request.POST.get('dob')
            if dob_str:
                from datetime import datetime
                try:
                    profile.date_of_birth = datetime.strptime(dob_str, '%Y-%m-%d').date()
                except ValueError:
                    pass
                    
            profile.save()
            
            if profile.user:
                profile.user.first_name = full_name.split()[0] if ' ' in full_name else full_name
                profile.user.last_name = full_name.split()[-1] if ' ' in full_name else ''
                profile.user.save()
            
            # Handle payment status update
            payment_status = request.POST.get('payment_status')
            if payment_status:
                subscription = Subscription.objects.filter(profile=profile).order_by('-created_at').first()
                if subscription:
                    subscription.payment_status = payment_status
                    subscription.is_active = (payment_status == 'verified')
                    if payment_status == 'verified' and not subscription.verified_by:
                        subscription.verified_by = request.user
                    subscription.save()
                else:
                    Subscription.objects.create(
                        profile=profile,
                        plan='basic',
                        amount=0,
                        payment_status=payment_status,
                        is_active=(payment_status == 'verified'),
                        verified_by=request.user if payment_status == 'verified' else None,
                    )
            
            ActivityLog.log(request, 'edited_member', 'MatrimonyProfile', profile.cm_id, f"Branch Admin edited member {profile.cm_id}")
            messages.success(request, f"Profile for {full_name} updated successfully.")
            return redirect('branch_admin_profiles')

    subscription = Subscription.objects.filter(profile=profile).order_by('-created_at').first()
    return render(request, 'branch_admin/ba-edit-member.html', {
        'branch': branch,
        'profile': profile,
        'subscription': subscription
    })

@login_required
@branch_admin_required
@require_POST
def branch_admin_delete_member(request, profile_id):
    branch = _get_user_branch(request.user)
    profile = get_object_or_404(MatrimonyProfile, id=profile_id, branch=branch)
    
    if profile.user:
        profile.user.delete() # Hard delete cascades
    else:
        profile.delete()
        
    messages.success(request, f"Member profile deleted successfully.")
    return redirect('branch_admin_profiles')

@login_required
@branch_admin_required
def branch_admin_verification(request):
    branch = _get_user_branch(request.user)
    pending = MatrimonyProfile.objects.select_related('user', 'church').filter(
        branch=branch,
        status__in=['pending', 'docs_review', 'pastor_verified']
    ) if branch else MatrimonyProfile.objects.none()
    return render(request, 'branch_admin/ba-verification.html', {'pending_profiles': pending})


@login_required
@branch_admin_required
def branch_admin_verify_profile(request, profile_id):
    branch = _get_user_branch(request.user)
    profile = get_object_or_404(MatrimonyProfile, id=profile_id, branch=branch)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        notes = request.POST.get('notes', '')
        
        if action == 'approve':
            profile.status = 'verified'
            messages.success(request, f"Profile {profile.cm_id} has been fully verified.")
        elif action == 'reject':
            profile.status = 'rejected'
            messages.error(request, f"Profile {profile.cm_id} has been rejected.")
        elif action == 'request_docs':
            profile.status = 'docs_review'
            messages.info(request, f"Documents requested for {profile.cm_id}.")
            
        profile.save()
        ActivityLog.log(request, "verify_profile", "MatrimonyProfile", profile.cm_id, f"Action: {action} on {profile.cm_id}. Notes: {notes}")
        return redirect('branch_admin_verification')

    # Get associated documents and subscriptions
    all_docs = Document.objects.filter(profile=profile)
    photos = [d for d in all_docs if d.doc_type == 'photo']
    identity_documents = [d for d in all_docs if d.doc_type not in ['photo', 'payment']]
    subscription = Subscription.objects.filter(profile=profile).first()
    
    return render(request, 'branch_admin/ba-verify-profile.html', {
        'profile': profile,
        'documents': all_docs,
        'photos': photos,
        'identity_documents': identity_documents,
        'subscription': subscription
    })


@login_required
@branch_admin_required
def branch_admin_matches(request):
    branch = _get_user_branch(request.user)
    matches = Match.objects.filter(
        Q(profile_groom__branch=branch) | Q(profile_bride__branch=branch)
    ) if branch else Match.objects.none()
    return render(request, 'branch_admin/ba-matches.html', {'matches': matches})



@login_required
@branch_admin_required
def branch_admin_update_match_status(request, match_id):
    branch = _get_user_branch(request.user)
    match = get_object_or_404(Match, Q(profile_groom__branch=branch) | Q(profile_bride__branch=branch), id=match_id)
    
    if request.method == 'POST':
        new_status = request.POST.get('status')
        if new_status in dict(MATCH_STATUS_CHOICES):
            match.status = new_status
            match.save()
            ActivityLog.log(request, "update_match_status", "Match", match.id, f"Match {match.id} -> {new_status}")
            messages.success(request, f"Match status updated to {match.get_status_display()}.")
    return redirect('branch_admin_matches')


@login_required
@branch_admin_required
def branch_admin_schedule_meeting(request, match_id):
    branch = _get_user_branch(request.user)
    match = get_object_or_404(Match, Q(profile_groom__branch=branch) | Q(profile_bride__branch=branch), id=match_id)

    if request.method == 'POST':
        date = request.POST.get('date')
        time_val = request.POST.get('time')
        location_type = request.POST.get('location_type')
        location = request.POST.get('location')
        assigned_pastor_id = request.POST.get('assigned_pastor_id')
        notes = request.POST.get('notes')

        pastor = None
        if assigned_pastor_id:
            pastor = get_object_or_404(User, id=assigned_pastor_id)

        Meeting.objects.create(
            match=match,
            date=date,
            time=time_val,
            location_type=location_type,
            location=location,
            assigned_pastor=pastor,
            notes=notes,
            status='scheduled'
        )
        ActivityLog.log(request, "scheduled_meeting", "Meeting", description=f"Meeting for Match {match.id} on {date}")
        messages.success(request, "Meeting scheduled successfully.")
        return redirect('branch_admin_meetings')

    # Get pastors linked to this branch's churches
    pastors = User.objects.filter(
        staff_profile__church__branch=branch, staff_profile__role='church_admin'
    ).distinct()
    return render(request, 'branch_admin/ba-schedule-meeting.html', {'match': match, 'pastors': pastors})


@login_required
@branch_admin_required
def branch_admin_meetings(request):
    branch = _get_user_branch(request.user)
    meetings = Meeting.objects.filter(
        Q(match__profile_groom__branch=branch) | Q(match__profile_bride__branch=branch)
    ) if branch else Meeting.objects.none()
    return render(request, 'branch_admin/ba-meetings.html', {'meetings': meetings})


@login_required
@branch_admin_required
def branch_admin_create_meeting(request):
    branch = _get_user_branch(request.user)
    if not branch:
        messages.error(request, "Branch not assigned.")
        return redirect('branch_admin_dashboard')

    if request.method == 'POST':
        groom_id = request.POST.get('groom_id')
        bride_id = request.POST.get('bride_id')
        date = request.POST.get('date')
        time_val = request.POST.get('time')
        location = request.POST.get('location')
        location_type = request.POST.get('location_type', 'church')
        pastor_id = request.POST.get('assigned_pastor_id')
        
        if groom_id and bride_id and date and time_val:
            groom = get_object_or_404(MatrimonyProfile, id=groom_id, branch=branch)
            bride = get_object_or_404(MatrimonyProfile, id=bride_id, branch=branch)
            
            # Get or create match automatically
            match, created = Match.objects.get_or_create(
                profile_bride=bride,
                profile_groom=groom,
                defaults={'proposed_by': request.user, 'status': 'accepted'}
            )
            
            pastor = User.objects.filter(id=pastor_id).first() if pastor_id else None
            
            Meeting.objects.create(
                match=match,
                date=date,
                time=time_val,
                location=location,
                location_type=location_type,
                assigned_pastor=pastor,
                created_by=request.user
            )
            
            ActivityLog.log(request, "create_meeting", "Meeting", description=f"Meeting created for {groom.cm_id} & {bride.cm_id}")
            messages.success(request, "Meeting scheduled successfully.")
            return redirect('branch_admin_meetings')
        else:
            messages.error(request, "Please fill all required fields.")

    grooms = MatrimonyProfile.objects.select_related('user', 'church').filter(branch=branch, gender='male', status='verified')
    brides = MatrimonyProfile.objects.select_related('user', 'church').filter(branch=branch, gender='female', status='verified')
    pastors = User.objects.filter(staff_profile__church__branch=branch, staff_profile__role='church_admin').distinct()
    
    return render(request, 'branch_admin/ba-create-meeting.html', {
        'grooms': grooms,
        'brides': brides,
        'pastors': pastors
    })


@login_required
@branch_admin_required
def branch_admin_churches(request):
    branch = _get_user_branch(request.user)
    churches = Church.objects.filter(branch=branch) if branch else Church.objects.none()
    return render(request, 'branch_admin/ba-churches.html', {'churches': churches})


@login_required
@branch_admin_required
def branch_admin_prayer_list(request):
    branch = _get_user_branch(request.user)
    prayers = PrayerRequest.objects.filter(branch=branch) if branch else PrayerRequest.objects.none()
    return render(request, 'branch_admin/ba-prayer-list.html', {'prayers': prayers})


@login_required
@branch_admin_required
def branch_admin_leads(request):
    leads = RegisterLead.objects.all()
    today_count = RegisterLead.objects.filter(created_at__date=timezone.now().date()).count()
    total_count = leads.count()
    return render(request, 'branch_admin/ba-leads.html', {
        'leads': leads,
        'today_count': today_count,
        'total_count': total_count,
    })


# ══════════════════════════════════════════════
# SUPER ADMIN VIEWS
# ══════════════════════════════════════════════

@super_admin_required
def sa_dashboard(request):
    # Paginate Recent Profiles (7 per page)
    profiles_list = MatrimonyProfile.objects.select_related('user', 'church').all().order_by('-id')
    profiles_paginator = Paginator(profiles_list, 7)
    profiles_page_number = request.GET.get('profiles_page', 1)
    recent_profiles = profiles_paginator.get_page(profiles_page_number)

    # Paginate Recent Activity (7 per page)
    logs_list = ActivityLog.objects.all().order_by('-id')
    logs_paginator = Paginator(logs_list, 7)
    logs_page_number = request.GET.get('activity_page', 1)
    recent_logs = logs_paginator.get_page(logs_page_number)

    context = {
        'total_profiles': MatrimonyProfile.objects.count(),
        'verified_profiles': MatrimonyProfile.objects.filter(status='verified').count(),
        'pending_verifications': MatrimonyProfile.objects.filter(
            status__in=['pending', 'docs_review', 'church_review']
        ).count(),
        'pending_deletion_requests': DeletionRequest.objects.filter(status='pending').count(),
        'active_matches': Match.objects.filter(
            status__in=['proposed', 'interest_sent', 'accepted']
        ).count(),
        'meetings_scheduled': Meeting.objects.filter(status='scheduled').count(),
        'successful_marriages': Match.objects.filter(status='closed').count(),
        'total_branches': Branch.objects.filter(is_active=True).count(),
        'total_churches': Church.objects.filter(is_approved=True).count(),
        'recent_logs': recent_logs,
        'recent_profiles': recent_profiles,
        'branches': Branch.objects.filter(is_active=True),
        # Leads Data (single row of 4)
        'recent_leads': RegisterLead.objects.all()[:4],
        'today_leads_count': RegisterLead.objects.filter(created_at__date=timezone.now().date()).count(),
        'total_leads_count': RegisterLead.objects.count(),
    }
    return render(request, 'super_admin/sa-dashboard.html', context)


@super_admin_required
def sa_profiles(request):
    user_type = request.GET.get('user_type')
    search_query = request.GET.get('search', '').strip()
    profiles = MatrimonyProfile.objects.select_related('user', 'church').all().order_by('-id')
    if user_type in ['church_member', 'online_user', 'branch_member']:
        profiles = profiles.filter(user_type=user_type)
        
    if search_query:
        from django.db.models import Q
        profiles = profiles.filter(Q(full_name__icontains=search_query) | Q(cm_id__icontains=search_query))
        
    paginator = Paginator(profiles, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'super_admin/sa-profiles.html', {
        'profiles': page_obj,
        'page_obj': page_obj,
        'active_user_type': user_type,
        'search_query': search_query,
        'branches': Branch.objects.filter(is_active=True),
    })


@super_admin_required
def sa_profile_detail_json(request, profile_id):
    """Return profile details as JSON for the modal view."""
    profile = get_object_or_404(MatrimonyProfile, id=profile_id)
    documents = Document.objects.filter(profile=profile)
    subscription = Subscription.objects.filter(profile=profile).order_by('-created_at').first()
    
    docs_list = []
    for doc in documents:
        docs_list.append({
            'type': doc.get_doc_type_display(),
            'status': doc.status,
            'url': doc.file.url if doc.file else '',
        })
    
    import json
    pref_text = profile.partner_preferences or '—'
    try:
        pref_data = json.loads(pref_text)
        if isinstance(pref_data, dict) and 'text' in pref_data:
            pref_text = pref_data['text'] or '—'
    except Exception:
        pass
        
    data = {
        'id': profile.id,
        'cm_id': profile.cm_id,
        'full_name': profile.full_name,
        'phone': profile.phone,
        'email': profile.email or '—',
        'gender': profile.get_gender_display(),
        'age': profile.age or 'N/A',
        'date_of_birth': str(profile.date_of_birth) if profile.date_of_birth else '—',
        'marital_status': profile.get_marital_status_display(),
        'height': profile.height or '—',
        'weight': profile.weight or '—',
        'complexion': profile.complexion or '—',
        'denomination': profile.denomination or '—',
        'church_name': profile.church_name or '—',
        'is_baptized': profile.is_baptized,
        'salvation_experience': profile.salvation_experience or '—',
        'church_name_address': profile.church_name_address or '—',
        'pastor_details': profile.pastor_details or '—',
        'church_membership_status': profile.church_membership_status or '—',
        'church_attendance_frequency': profile.church_attendance_frequency or '—',
        'ministry_involvement': profile.ministry_involvement or '—',
        'willing_premarital_training': profile.willing_premarital_training or '—',
        'mother_tongue': profile.mother_tongue or '—',
        'nationality': profile.nationality or '—',
        'father_name': profile.father_name or '—',
        'father_occupation': profile.father_occupation or '—',
        'mother_name': profile.mother_name or '—',
        'mother_occupation': profile.mother_occupation or '—',
        'current_address': profile.current_address or '—',
        'permanent_address': profile.permanent_address or '—',
        'city': profile.city or '—',
        'state': profile.state or '—',
        'physical_disability': profile.physical_disability or 'None',
        'hobbies_interests': profile.hobbies_interests or '—',
        'family_values': profile.family_values or '—',
        'family_background': profile.family_background or '—',
        'native_place': profile.native_place or '—',
        'family_current_address': profile.family_current_address or '—',
        'education': profile.education or '—',
        'additional_qualifications': profile.additional_qualifications or '—',
        'willingness_to_relocate': profile.willingness_to_relocate or '—',
        'profession': profile.profession or '—',
        'job_title': profile.job_title or '—',
        'company': profile.company or '—',
        'monthly_income': profile.monthly_income or '—',
        'work_location': profile.work_location or '—',
        'about_me': profile.about_me or '—',
        'partner_preferences': pref_text,
        'branch': profile.branch.name if profile.branch else 'Unassigned',
        'status_key': profile.status,
        'user_type': profile.get_user_type_display(),
        'profile_photo': profile.profile_photo.url if profile.profile_photo else '',
        'internal_notes': profile.internal_notes or '',
        'created_at': profile.created_at.strftime('%d %b %Y, %I:%M %p') if profile.created_at else '—',
        'documents': docs_list,
        'subscription': {
            'plan': subscription.get_plan_display() if subscription else 'None',
            'payment_status': subscription.payment_status if subscription else 'N/A',
        } if subscription else None,
    }
    return JsonResponse(data)


@super_admin_required
def sa_edit_profile(request, profile_id):
    """Super Admin edits any member profile details and status."""
    profile = get_object_or_404(MatrimonyProfile, id=profile_id)
    
    if request.method == 'POST':
        full_name = request.POST.get('full_name', '').strip()
        email = request.POST.get('email', '').strip()
        
        if email and MatrimonyProfile.objects.exclude(id=profile.id).filter(email__iexact=email).exists():
            messages.error(request, 'An account with this email address already exists.')
        else:
            profile.full_name = full_name
            profile.email = email
            profile.gender = request.POST.get('gender', profile.gender)
            profile.marital_status = request.POST.get('marital_status', profile.marital_status)
            profile.height = request.POST.get('height', profile.height)
            profile.complexion = request.POST.get('complexion', profile.complexion)
            profile.mother_tongue = request.POST.get('mother_tongue', profile.mother_tongue)
            
            # Spiritual Details
            profile.denomination = request.POST.get('denomination', profile.denomination)
            profile.is_baptized = request.POST.get('is_baptized') == 'True'
            profile.nationality = request.POST.get('nationality', profile.nationality)
            profile.languages_known = request.POST.get('languages_known', profile.languages_known)
            
            profile.salvation_experience = request.POST.get('salvation_experience', profile.salvation_experience)
            profile.church_name_address = request.POST.get('church_name_address', profile.church_name_address)
            profile.pastor_details = request.POST.get('pastor_details', profile.pastor_details)
            profile.church_membership_status = request.POST.get('church_membership_status', profile.church_membership_status)
            profile.church_attendance_frequency = request.POST.get('church_attendance_frequency', profile.church_attendance_frequency)
            profile.ministry_involvement = request.POST.get('ministry_involvement', profile.ministry_involvement)
            profile.willing_premarital_training = request.POST.get('willing_premarital_training', profile.willing_premarital_training)
            
            # Family Details
            profile.father_name = request.POST.get('father_name', profile.father_name)
            profile.father_occupation = request.POST.get('father_occupation', profile.father_occupation)
            profile.mother_name = request.POST.get('mother_name', profile.mother_name)
            profile.mother_occupation = request.POST.get('mother_occupation', profile.mother_occupation)
            profile.weight = request.POST.get('weight', profile.weight)
            
            profile.current_address = request.POST.get('current_address', profile.current_address)
            profile.permanent_address = request.POST.get('permanent_address', profile.permanent_address)
            profile.city = request.POST.get('city', profile.city)
            profile.state = request.POST.get('state', profile.state)
            profile.physical_disability = request.POST.get('physical_disability', profile.physical_disability)
            profile.hobbies_interests = request.POST.get('hobbies_interests', profile.hobbies_interests)
            profile.family_values = request.POST.get('family_values', profile.family_values)
            
            profile.has_siblings = request.POST.get('has_siblings') == 'True'
            if profile.has_siblings:
                bm = request.POST.get('siblings_married', 0) or 0
                bu = request.POST.get('brothers_unmarried', 0) or 0
                sm = request.POST.get('sisters_married', 0) or 0
                su = request.POST.get('sisters_unmarried', 0) or 0
                total = request.POST.get('siblings_total', 0) or 0
                profile.sibling_details = f"Brothers Married: {bm}, Brothers Unmarried: {bu}, Sisters Married: {sm}, Sisters Unmarried: {su}"
            else:
                profile.sibling_details = ''
                
            profile.family_background = request.POST.get('family_background', profile.family_background)
            profile.native_place = request.POST.get('native_place', profile.native_place)
            profile.family_current_address = request.POST.get('family_current_address', profile.family_current_address)
            
            # Education & Career
            profile.education = request.POST.get('education', profile.education)
            profile.additional_qualifications = request.POST.get('additional_qualifications', profile.additional_qualifications)
            profile.willingness_to_relocate = request.POST.get('willingness_to_relocate', profile.willingness_to_relocate)
            profile.profession = request.POST.get('profession', profile.profession)
            profile.job_title = request.POST.get('job_title', profile.job_title)
            profile.company = request.POST.get('company', profile.company)
            profile.monthly_income = request.POST.get('monthly_income', profile.monthly_income)
            profile.work_location = request.POST.get('work_location', profile.work_location)
            
            dob_str = request.POST.get('dob')
            if dob_str:
                from datetime import datetime
                try:
                    profile.date_of_birth = datetime.strptime(dob_str, '%Y-%m-%d').date()
                except ValueError:
                    pass
                    
            # Admin Status & Branch
            branch_id = request.POST.get('branch_id')
            if branch_id and branch_id != '':
                profile.branch_id = int(branch_id)
            elif branch_id == '':
                profile.branch = None
                
            status = request.POST.get('status')
            if status:
                profile.status = status

            profile.save()
            
            if profile.user:
                profile.user.first_name = full_name.split()[0] if ' ' in full_name else full_name
                profile.user.last_name = full_name.split()[-1] if ' ' in full_name else ''
                profile.user.save()
            
            # Handle payment status update
            payment_status = request.POST.get('payment_status')
            if payment_status:
                subscription = Subscription.objects.filter(profile=profile).order_by('-created_at').first()
                if subscription:
                    subscription.payment_status = payment_status
                    subscription.is_active = (payment_status == 'verified')
                    if payment_status == 'verified' and not subscription.verified_by:
                        subscription.verified_by = request.user
                    subscription.save()
                else:
                    Subscription.objects.create(
                        profile=profile,
                        plan='basic',
                        amount=0,
                        payment_status=payment_status,
                        is_active=(payment_status == 'verified'),
                        verified_by=request.user if payment_status == 'verified' else None,
                    )
            
            from covenant_matrimony.models import ActivityLog
            ActivityLog.log(request, 'edited_profile', 'MatrimonyProfile', profile.cm_id, f"Super Admin edited profile {profile.cm_id}")
            messages.success(request, f"Profile for {full_name} updated successfully.")
            return redirect('sa_profiles')

    subscription = Subscription.objects.filter(profile=profile).order_by('-created_at').first()
    branches = Branch.objects.filter(is_active=True).order_by('name')
    return render(request, 'super_admin/sa-edit-profile.html', {
        'profile': profile,
        'subscription': subscription,
        'branches': branches
    })


@super_admin_required
@require_POST
def sa_delete_profile(request, profile_id):
    """Super Admin deletes a profile."""
    profile = get_object_or_404(MatrimonyProfile, id=profile_id)
    name = profile.full_name
    cm_id = profile.cm_id
    
    if profile.user:
        profile.user.delete()
    else:
        profile.delete()
        
    from covenant_matrimony.models import ActivityLog
    ActivityLog.log(request, 'delete_profile', 'MatrimonyProfile', cm_id, f"Super Admin deleted profile {cm_id} ({name})")
    messages.success(request, f'Profile {name} ({cm_id}) has been successfully deleted.')
    
    return _redirect_back_to_profiles(request)


@super_admin_required
@require_POST
def sa_assign_branch(request, profile_id):
    """Assign a profile to a branch. Only online/church users can be reassigned."""
    profile = get_object_or_404(MatrimonyProfile, id=profile_id)

    # Branch-member profiles are locked to the branch that created them
    if profile.user_type == 'branch_member':
        messages.error(request, f'{profile.full_name} was created by a branch admin and cannot be reassigned.')
        return _redirect_back_to_profiles(request)

    branch_id = request.POST.get('branch_id')
    
    if branch_id:
        branch = get_object_or_404(Branch, id=branch_id)
        profile.branch = branch
        profile.save()
        ActivityLog.log(request, 'assign_branch', 'MatrimonyProfile', profile.cm_id,
                       f"Super Admin assigned {profile.cm_id} to branch: {branch.name}")
        messages.success(request, f'{profile.full_name} has been assigned to {branch.name}.')
    else:
        profile.branch = None
        profile.save()
        ActivityLog.log(request, 'unassign_branch', 'MatrimonyProfile', profile.cm_id,
                       f"Super Admin unassigned {profile.cm_id} from branch")
        messages.info(request, f'{profile.full_name} has been unassigned from any branch.')
    
    # Redirect back to the same page
    return _redirect_back_to_profiles(request)


@super_admin_required
@require_POST
def sa_approve_reject_profile(request, profile_id):
    """Approve or reject a profile."""
    profile = get_object_or_404(MatrimonyProfile, id=profile_id)
    action = request.POST.get('action')
    notes = request.POST.get('notes', '').strip()
    
    if action == 'approve':
        profile.status = 'verified'
        profile.save()
        ActivityLog.log(request, 'approve_profile', 'MatrimonyProfile', profile.cm_id,
                       f"Super Admin approved profile {profile.cm_id}. Notes: {notes}")
        messages.success(request, f'Profile {profile.cm_id} ({profile.full_name}) has been approved.')
    elif action == 'reject':
        profile.status = 'rejected'
        profile.save()
        ActivityLog.log(request, 'reject_profile', 'MatrimonyProfile', profile.cm_id,
                       f"Super Admin rejected profile {profile.cm_id}. Reason: {notes}")
        messages.warning(request, f'Profile {profile.cm_id} ({profile.full_name}) has been rejected.')
    elif action == 'pending':
        profile.status = 'pending'
        profile.save()
        ActivityLog.log(request, 'reset_profile_status', 'MatrimonyProfile', profile.cm_id,
                       f"Super Admin reset profile {profile.cm_id} to pending. Notes: {notes}")
        messages.info(request, f'Profile {profile.cm_id} ({profile.full_name}) has been set back to pending.')
    
    return _redirect_back_to_profiles(request)


@super_admin_required
@require_POST
def sa_add_notes(request, profile_id):
    """Add/update internal notes for a profile."""
    profile = get_object_or_404(MatrimonyProfile, id=profile_id)
    notes = request.POST.get('notes', '').strip()
    
    profile.internal_notes = notes
    profile.save()
    
    ActivityLog.log(request, 'add_notes', 'MatrimonyProfile', profile.cm_id,
                   f"Super Admin updated internal notes for {profile.cm_id}")
    messages.success(request, f'Internal notes updated for {profile.full_name}.')
    
    return _redirect_back_to_profiles(request)


def _redirect_back_to_profiles(request):
    """Helper to redirect back to profiles page preserving query params."""
    from urllib.parse import urlencode
    params = {}
    if request.POST.get('page'):
        params['page'] = request.POST.get('page')
    if request.POST.get('user_type'):
        params['user_type'] = request.POST.get('user_type')
    url = '/super-admin/profiles/'
    if params:
        url += '?' + urlencode(params)
    return redirect(url)


@super_admin_required
def sa_branches(request):
    branches_list = Branch.objects.all().order_by('-created_at') if hasattr(Branch, 'created_at') else Branch.objects.all()
    paginator = Paginator(branches_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, 'super_admin/sa-branches.html', {'branches': page_obj, 'page_obj': page_obj})


@super_admin_required
def sa_create_branch(request):
    if request.method == 'POST':
        # Branch Details
        name = request.POST.get('name')
        relationship_manager_name = request.POST.get('relationship_manager_name')
        city = request.POST.get('city')
        state = request.POST.get('state')
        phone = request.POST.get('phone')
        address = request.POST.get('address')
        
        # Admin Details
        admin_username = request.POST.get('admin_username')
        admin_email = request.POST.get('admin_email')
        admin_password = request.POST.get('admin_password')

        try:
            # Create Branch
            branch = Branch.objects.create(
                name=name, relationship_manager_name=relationship_manager_name, city=city, state=state, phone=phone, address=address, created_by=request.user
            )
            
            # Create User
            user = User.objects.create_user(username=admin_username, email=admin_email, password=admin_password)
            
            # Create Staff Profile
            StaffProfile.objects.create(user=user, role='branch_admin', branch=branch)
            
            ActivityLog.log(request, "create_branch", "Branch", branch.id, f"Created branch {branch.name} and admin {user.username}")
            messages.success(request, f"Branch '{branch.name}' and Admin '{user.username}' created successfully.")
            return redirect('sa_branches')
        except Exception as e:
            messages.error(request, f"Error creating branch: {e}")

    return render(request, 'super_admin/sa-create-branch.html')


@super_admin_required
@require_POST
def sa_toggle_branch_status(request, branch_id):
    """Activate / deactivate a branch."""
    branch = get_object_or_404(Branch, id=branch_id)
    branch.is_active = not branch.is_active
    branch.save(update_fields=['is_active'])

    ActivityLog.log(
        request, 'toggle_branch_status', 'Branch', branch.id,
        f"{'Activated' if branch.is_active else 'Deactivated'} branch {branch.name}"
    )
    messages.success(
        request,
        f"Branch '{branch.name}' is now {'Active' if branch.is_active else 'Inactive'}."
    )
    return redirect('sa_branches')


@super_admin_required
def sa_edit_branch(request, branch_id):
    """Edit an existing branch's details."""
    branch = get_object_or_404(Branch, id=branch_id)

    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        relationship_manager_name = request.POST.get('relationship_manager_name', '').strip()
        city = request.POST.get('city', '').strip()
        state = request.POST.get('state', '').strip()
        phone = request.POST.get('phone', '').strip()
        address = request.POST.get('address', '').strip()

        if not name or not city or not state:
            messages.error(request, "Branch name, city and state are required.")
            return render(request, 'super_admin/sa-edit-branch.html', {'branch': branch})

        try:
            branch.name = name
            branch.relationship_manager_name = relationship_manager_name
            branch.city = city
            branch.state = state
            branch.phone = phone
            branch.address = address
            branch.is_active = request.POST.get('is_active') == 'on'
            branch.save()

            ActivityLog.log(request, "edit_branch", "Branch", branch.id, f"Edited branch {branch.name}")
            messages.success(request, f"Branch '{branch.name}' updated successfully.")
            return redirect('sa_branches')
        except Exception as e:
            logger.exception('Error editing branch id=%s', branch_id)
            messages.error(request, f"Error updating branch: {e}")

    return render(request, 'super_admin/sa-edit-branch.html', {'branch': branch})


@super_admin_required
@require_POST
def sa_delete_branch(request, branch_id):
    """Permanently delete a branch. Staff/profiles/churches assigned to it
    are unassigned (their branch FK is SET_NULL), not deleted."""
    branch = get_object_or_404(Branch, id=branch_id)
    branch_name = branch.name

    branch.delete()

    ActivityLog.log(request, 'delete_branch', 'Branch', branch_id, f"Deleted branch {branch_name}")
    messages.success(request, f"Branch '{branch_name}' has been permanently deleted.")
    return redirect('sa_branches')


@super_admin_required
def sa_churches(request):
    churches_list = Church.objects.all().order_by('-created_at') if hasattr(Church, 'created_at') else Church.objects.all()
    paginator = Paginator(churches_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, 'super_admin/sa-churches.html', {'churches': page_obj, 'page_obj': page_obj})


@super_admin_required
def sa_create_church(request):
    if request.method == 'POST':
        # Church Details
        name = request.POST.get('name')
        pastor_name = request.POST.get('pastor_name')
        denomination = request.POST.get('denomination')
        phone = request.POST.get('phone')
        member_count = request.POST.get('member_count', 0)
        address = request.POST.get('address')
        city = request.POST.get('city')
        state = request.POST.get('state')
        branch_id = request.POST.get('branch_id')
        
        # Files
        pastor_photo = request.FILES.get('pastor_photo')
        id_proof = request.FILES.get('id_proof')
        
        # Admin Details
        admin_username = request.POST.get('admin_username')
        admin_email = request.POST.get('admin_email')
        admin_password = request.POST.get('admin_password')

        try:
            branch = None
            if branch_id:
                branch = Branch.objects.get(id=branch_id)
            else:
                # Automatic Branch Assignment Logic
                # 1. Try to find a branch in the exact same city
                branch = Branch.objects.filter(city__iexact=city, is_active=True).first()
                # 2. Fallback: try to find a branch in the same state
                if not branch and state:
                    branch = Branch.objects.filter(state__iexact=state, is_active=True).first()
                # 3. Fallback: just assign to the first active branch available
                if not branch:
                    branch = Branch.objects.filter(is_active=True).first()
                    
            if not branch:
                messages.error(request, "Cannot create church: No active branches available to assign.")
                return redirect('sa_create_church')
            
            # Create User for Pastor
            user = User.objects.create_user(username=admin_username, email=admin_email, password=admin_password)
            
            # Create Church
            church = Church.objects.create(
                name=name, 
                pastor_name=pastor_name, 
                denomination=denomination, 
                phone=phone, 
                member_count=member_count,
                address=address,
                city=city, 
                state=state,
                branch=branch, 
                pastor_photo=pastor_photo,
                id_proof=id_proof,
                is_approved=True, 
                approved_by=request.user, 
                admin_user=user, 
                approved_at=timezone.now()
            )
            
            # Create Staff Profile
            StaffProfile.objects.create(user=user, role='church_admin', church=church, branch=branch)
            
            ActivityLog.log(request, "create_church", "Church", church.id, f"Created church {church.name} and pastor {user.username} under branch {branch.name}")
            messages.success(request, f"Church '{church.name}' and Pastor '{user.username}' created successfully and automatically assigned to Branch '{branch.name}'.")
            return redirect('sa_churches')
        except Exception as e:
            messages.error(request, f"Error creating church: {e}")

    branches = Branch.objects.filter(is_active=True)
    return render(request, 'super_admin/sa-create-church.html', {'branches': branches})


@super_admin_required
def sa_matches(request):
    matches = Match.objects.all().order_by('-created_at')
    
    paginator = Paginator(matches, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'super_admin/sa-matches.html', {
        'matches': page_obj,
        'page_obj': page_obj
    })


@super_admin_required
def sa_meetings(request):
    meetings = Meeting.objects.all()
    return render(request, 'super_admin/sa-meetings.html', {'meetings': meetings})


@super_admin_required
def sa_create_meeting(request):
    if request.method == 'POST':
        groom_id = request.POST.get('groom_id')
        bride_id = request.POST.get('bride_id')
        date = request.POST.get('date')
        time_val = request.POST.get('time')
        location = request.POST.get('location')
        location_type = request.POST.get('location_type', 'branch_office')
        pastor_id = request.POST.get('assigned_pastor_id')
        
        if groom_id and bride_id and date and time_val:
            groom = get_object_or_404(MatrimonyProfile, id=groom_id)
            bride = get_object_or_404(MatrimonyProfile, id=bride_id)
            
            match, created = Match.objects.get_or_create(
                profile_bride=bride,
                profile_groom=groom,
                defaults={'proposed_by': request.user, 'status': 'accepted'}
            )
            
            pastor = User.objects.filter(id=pastor_id).first() if pastor_id else None
            
            Meeting.objects.create(
                match=match,
                date=date,
                time=time_val,
                location=location,
                location_type=location_type,
                assigned_pastor=pastor,
                created_by=request.user
            )
            
            ActivityLog.log(request, "create_meeting", "Meeting", description=f"Meeting scheduled by Super Admin for {groom.cm_id} & {bride.cm_id}")
            messages.success(request, "Meeting scheduled successfully.")
            return redirect('sa_meetings')
        else:
            messages.error(request, "Please fill all required fields.")

    grooms = MatrimonyProfile.objects.select_related('user').filter(gender='male', status='verified')
    brides = MatrimonyProfile.objects.select_related('user').filter(gender='female', status='verified')
    pastors = User.objects.filter(staff_profile__role__in=['church_admin', 'branch_admin']).distinct()
    
    return render(request, 'super_admin/sa-create-meeting.html', {
        'grooms': grooms,
        'brides': brides,
        'pastors': pastors
    })



@super_admin_required
def sa_verifications(request):
    tab = request.GET.get('tab', 'pending')
    
    if tab == 'history':
        profiles = MatrimonyProfile.objects.select_related('user', 'church').filter(
            status__in=['verified', 'rejected', 'closed']
        ).order_by('-updated_at')
    else:
        profiles = MatrimonyProfile.objects.select_related('user', 'church').filter(
            status__in=['pending', 'docs_review', 'church_review']
        ).order_by('-created_at')
        
    paginator = Paginator(profiles, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
        
    return render(request, 'super_admin/sa-verifications.html', {
        'profiles': page_obj,
        'page_obj': page_obj,
        'tab': tab
    })


@super_admin_required
def sa_verify_profile(request, profile_id):
    profile = get_object_or_404(MatrimonyProfile, id=profile_id)
    
    if request.method == 'POST':
        action = request.POST.get('action')
        notes = request.POST.get('notes', '')
        
        if action == 'approve':
            profile.status = 'verified'
            messages.success(request, f"Profile {profile.cm_id} has been fully verified.")
            # Ensure verification is updated
            verification, created = Verification.objects.get_or_create(profile=profile)
            verification.doc_status = 'approved'
            verification.doc_reviewed_at = timezone.now()
            verification.doc_notes = notes
            if verification.spiritual_status != 'approved':
                verification.spiritual_status = 'approved'
                verification.spiritual_reviewed_at = timezone.now()
            verification.save()
        elif action == 'reject':
            profile.status = 'rejected'
            messages.error(request, f"Profile {profile.cm_id} has been rejected.")
            verification, created = Verification.objects.get_or_create(profile=profile)
            verification.doc_status = 'rejected'
            verification.doc_reviewed_at = timezone.now()
            verification.rejection_reason = notes
            verification.save()
        elif action == 'request_docs':
            profile.status = 'docs_review'
            messages.info(request, f"Documents requested for {profile.cm_id}.")
            verification, created = Verification.objects.get_or_create(profile=profile)
            verification.doc_status = 'needs_info'
            verification.doc_reviewed_at = timezone.now()
            verification.doc_notes = notes
            verification.save()
            
        profile.save()
        ActivityLog.log(request, 'verify_profile', 'MatrimonyProfile', profile.cm_id, f"Super Admin verified profile: {action}. Notes: {notes}")
        return redirect('sa_verifications')

    # Get associated documents and subscriptions
    all_docs = Document.objects.filter(profile=profile)
    photos = [d for d in all_docs if d.doc_type == 'photo']
    identity_documents = [d for d in all_docs if d.doc_type not in ['photo', 'payment']]
    subscription = Subscription.objects.filter(profile=profile).first()
    
    return render(request, 'super_admin/sa-verify-profile.html', {
        'profile': profile,
        'documents': all_docs,
        'photos': photos,
        'identity_documents': identity_documents,
        'subscription': subscription
    })




@super_admin_required
def sa_reports(request):
    import json
    from django.db.models import Count
    from django.db.models.functions import TruncMonth

    # ── 1. Lead vs Profile comparison (phone-number matching) ──
    all_leads = RegisterLead.objects.all().order_by('-created_at')
    total_leads = all_leads.count()
    total_profiles = MatrimonyProfile.objects.count()

    # Build a set of all profile phone numbers for fast lookup
    profile_phone_set = set(
        MatrimonyProfile.objects.values_list('phone', flat=True)
    )
    # Map phone -> profile for linking
    profile_phone_map = {
        p.phone: p
        for p in MatrimonyProfile.objects.only('id', 'phone', 'full_name', 'cm_id', 'status', 'created_at')
    }

    # Compare each lead against the profile database
    lead_comparison = []  # Per-lead comparison data for the template
    matched_count = 0
    unmatched_count = 0

    for lead in all_leads:
        matched_profile = profile_phone_map.get(lead.phone)
        is_matched = matched_profile is not None
        if is_matched:
            matched_count += 1
            # Auto-fix: update lead_status if it was never marked converted
            if lead.lead_status != 'converted':
                lead.lead_status = 'converted'
                lead.converted_profile = matched_profile
                lead.save(update_fields=['lead_status', 'converted_profile'])
        else:
            unmatched_count += 1

        lead_comparison.append({
            'lead': lead,
            'is_matched': is_matched,
            'matched_profile': matched_profile,
        })

    conversion_rate = round((matched_count / total_leads * 100), 1) if total_leads > 0 else 0

    # Organic profiles (registered without a lead entry)
    lead_phone_set = set(all_leads.values_list('phone', flat=True))
    organic_profiles = total_profiles - matched_count

    # ── 2. Monthly Leads vs Registrations trend (all-time, filtered client-side) ──
    monthly_leads_data = (
        RegisterLead.objects
        .annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(count=Count('phone'))
        .order_by('month')
    )
    monthly_regs_data = (
        MatrimonyProfile.objects
        .annotate(month=TruncMonth('created_at'))
        .values('month')
        .annotate(count=Count('id'))
        .order_by('month')
    )

    # Merge into unified month labels
    all_months = set()
    leads_by_month = {}
    regs_by_month = {}
    for e in monthly_leads_data:
        key = e['month'].strftime('%b %Y')
        all_months.add(e['month'])
        leads_by_month[key] = e['count']
    for e in monthly_regs_data:
        key = e['month'].strftime('%b %Y')
        all_months.add(e['month'])
        regs_by_month[key] = e['count']

    sorted_months = sorted(all_months)
    trend_labels = [m.strftime('%b %Y') for m in sorted_months]
    trend_leads = [leads_by_month.get(l, 0) for l in trend_labels]
    trend_regs = [regs_by_month.get(l, 0) for l in trend_labels]

    context = {
        'total_leads': total_leads,
        'total_profiles': total_profiles,
        'matched_count': matched_count,
        'unmatched_count': unmatched_count,
        'conversion_rate': conversion_rate,
        'organic_profiles': organic_profiles,
        'lead_comparison': lead_comparison,
        'trend_labels': json.dumps(trend_labels),
        'trend_leads': json.dumps(trend_leads),
        'trend_regs': json.dumps(trend_regs),
    }
    return render(request, 'super_admin/sa-reports.html', context)


@super_admin_required
def sa_settings(request):
    return render(request, 'super_admin/sa-settings.html')


@super_admin_required
def sa_leads(request):
    leads = RegisterLead.objects.all().order_by('-created_at')
    today_count = RegisterLead.objects.filter(created_at__date=timezone.now().date()).count()
    total_count = leads.count()
    
    paginator = Paginator(leads, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    return render(request, 'super_admin/sa-leads.html', {
        'leads': page_obj,
        'page_obj': page_obj,
        'today_count': today_count,
        'total_count': total_count,
    })


@super_admin_required
def sa_activity_logs(request):
    """Activity log viewer — Super Admin exclusive."""
    logs = ActivityLog.objects.all()[:100]
    return render(request, 'super_admin/sa-activity-logs.html', {'logs': logs})


@super_admin_required
def sa_contact_messages(request):
    """View contact us messages — Super Admin exclusive."""
    
    # Mark as read functionality
    mark_read_id = request.GET.get('mark_read')
    if mark_read_id:
        msg = ContactMessage.objects.filter(id=mark_read_id).first()
        if msg:
            msg.is_read = True
            msg.save()
            return redirect('sa_contact_messages')

    # Filtering
    status_filter = request.GET.get('status', 'all')
    search_query = request.GET.get('q', '').strip()
    month_filter = request.GET.get('month', '')
    
    messages_list = ContactMessage.objects.all()
    
    if status_filter == 'new':
        messages_list = messages_list.filter(is_read=False)
    elif status_filter == 'read':
        messages_list = messages_list.filter(is_read=True)
        
    if month_filter:
        try:
            year, month = month_filter.split('-')
            messages_list = messages_list.filter(created_at__year=year, created_at__month=month)
        except ValueError:
            pass
            
    if search_query:
        from django.db.models import Q
        messages_list = messages_list.filter(
            Q(name__icontains=search_query) |
            Q(email__icontains=search_query) |
            Q(subject__icontains=search_query) |
            Q(message__icontains=search_query) |
            Q(phone__icontains=search_query)
        )

    messages_list = messages_list.order_by('-created_at')
    paginator = Paginator(messages_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'messages': page_obj,
        'page_obj': page_obj,
        'current_status': status_filter,
        'search_query': search_query,
        'current_month': month_filter,
    }
    return render(request, 'super_admin/sa-contact-messages.html', context)


# ══════════════════════════════════════════════
# CHURCH ADMIN VIEWS
# ══════════════════════════════════════════════

@login_required
@church_admin_required
def ca_dashboard(request):
    church = _get_user_church(request.user)
    profiles = MatrimonyProfile.objects.filter(church=church) if church else MatrimonyProfile.objects.none()
    context = {
        'verified_members': profiles.filter(status='verified').count(),
        'total_members': profiles.count(),
        'recent_members': profiles.order_by('-created_at')[:5],
    }
    return render(request, 'church_admin/index.html', context)


@login_required
@church_admin_required
def ca_verifications(request):
    return redirect('ca_dashboard')


@login_required
@church_admin_required
def ca_members(request):
    church = _get_user_church(request.user)
    search_query = request.GET.get('search', '').strip()
    members = MatrimonyProfile.objects.filter(
        church=church
    ) if church else MatrimonyProfile.objects.none()
    
    if search_query:
        from django.db.models import Q
        members = members.filter(Q(full_name__icontains=search_query) | Q(cm_id__icontains=search_query))
        
    return render(request, 'church_admin/ca-members.html', {'members': members, 'search_query': search_query})


@login_required
@church_admin_required
def church_admin_meetings(request):
    meetings = Meeting.objects.filter(assigned_pastor=request.user)
    return render(request, 'church_admin/ca-meetings.html', {'meetings': meetings})


@login_required
@church_admin_required
def church_admin_create_meeting(request):
    church = _get_user_church(request.user)
    if not church:
        messages.error(request, "Church not assigned.")
        return redirect('ca_dashboard')

    if request.method == 'POST':
        groom_id = request.POST.get('groom_id')
        bride_id = request.POST.get('bride_id')
        date = request.POST.get('date')
        time_val = request.POST.get('time')
        location = request.POST.get('location')
        location_type = request.POST.get('location_type', 'church')
        pastor_id = request.POST.get('assigned_pastor_id')
        
        if groom_id and bride_id and date and time_val:
            groom = get_object_or_404(MatrimonyProfile, id=groom_id, church=church)
            bride = get_object_or_404(MatrimonyProfile, id=bride_id, church=church)
            
            match, created = Match.objects.get_or_create(
                profile_bride=bride,
                profile_groom=groom,
                defaults={'proposed_by': request.user, 'status': 'accepted'}
            )
            
            pastor = User.objects.filter(id=pastor_id).first() if pastor_id else None
            
            Meeting.objects.create(
                match=match,
                date=date,
                time=time_val,
                location=location,
                location_type=location_type,
                assigned_pastor=pastor,
                created_by=request.user
            )
            
            ActivityLog.log(request, "create_meeting", "Meeting", description=f"Meeting scheduled by Church Admin for {groom.cm_id} & {bride.cm_id}")
            messages.success(request, "Meeting scheduled successfully.")
            return redirect('church_admin_meetings')
        else:
            messages.error(request, "Please fill all required fields.")

    grooms = MatrimonyProfile.objects.select_related('user').filter(church=church, gender='male', status='verified')
    brides = MatrimonyProfile.objects.select_related('user').filter(church=church, gender='female', status='verified')
    pastors = User.objects.filter(staff_profile__church=church, staff_profile__role='church_admin').distinct()
    
    return render(request, 'church_admin/ca-create-meeting.html', {
        'grooms': grooms,
        'brides': brides,
        'pastors': pastors
    })


@login_required
@church_admin_required
def church_admin_update_meeting(request, meeting_id):
    meeting = get_object_or_404(Meeting, id=meeting_id, assigned_pastor=request.user)
    if request.method == 'POST':
        feedback = request.POST.get('feedback')
        if feedback:
            meeting.feedback = feedback
            meeting.status = 'completed'
            meeting.save()
            ActivityLog.log(request, "completed_meeting", "Meeting", meeting.id, f"Added feedback for Meeting {meeting.id}")
            messages.success(request, "Meeting marked as completed.")
    return redirect('church_admin_meetings')


@login_required
@church_admin_required
def ca_add_member(request):
    """Church Admin adds a member from their congregation (fast-track)."""
    church = _get_user_church(request.user)

    if request.method == 'POST' and church:
        # 1. Extract & Validate
        phone = request.POST.get('phone', '').strip()
        full_name = request.POST.get('full_name', '').strip()
        password = request.POST.get('password')
        confirm_password = request.POST.get('confirm_password')
        pastor_note = request.POST.get('pastor_note', '').strip()
        payment_status = request.POST.get('payment_status', 'pending')

        if not password or password != confirm_password:
            messages.error(request, 'Passwords do not match or are empty.')
            return render(request, 'church_admin/ca-add-member.html', {'church': church})

        if User.objects.filter(username=phone).exists() or MatrimonyProfile.objects.filter(phone=phone).exists():
            messages.error(request, 'An account with this phone number already exists.')
            return render(request, 'church_admin/ca-add-member.html', {'church': church})

        # Age check
        dob_str = request.POST.get('date_of_birth')
        gender = request.POST.get('gender')
        if dob_str and gender:
            from datetime import datetime, date
            try:
                dob = datetime.strptime(dob_str, '%Y-%m-%d').date()
                today = date.today()
                age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
                if gender.lower() == 'male' and age < 21:
                    messages.error(request, 'Men must be at least 21 years old.')
                    return render(request, 'church_admin/ca-add-member.html', {'church': church})
                elif gender.lower() == 'female' and age < 18:
                    messages.error(request, 'Women must be at least 18 years old.')
                    return render(request, 'church_admin/ca-add-member.html', {'church': church})
            except ValueError:
                pass

        try:
            user, profile = _create_user_and_profile(
                request,
                phone=phone,
                full_name=full_name,
                email='',
                password=password,
                branch=None,
                church=church,
                status='verified',
                user_type='church_member',
                referred_by_pastor=True,
            )

            # Create a subscription based on selected payment status
            Subscription.objects.create(
                profile=profile,
                plan='basic',
                amount=0,
                payment_status=payment_status,
                is_active=(payment_status == 'verified'),
                verified_by=request.user if payment_status == 'verified' else None,
            )

            # Create church member record
            ChurchMember.objects.create(
                church=church,
                added_by=request.user,
                profile=profile,
                pastor_note=pastor_note,
                is_fast_tracked=True,
            )

            # Create verification record (spiritual pre-approved)
            Verification.objects.create(
                profile=profile,
                church_admin=request.user,
                doc_status='approved',
                doc_reviewed_at=timezone.now(),
                doc_notes="Added by pastor (pre-verified).",
                spiritual_status='approved',
                baptism_confirmed=True,
                membership_confirmed=True,
                character_confirmed=True,
                pastor_recommendation=pastor_note or "Added directly by pastor.",
                spiritual_reviewed_at=timezone.now(),
            )

            ActivityLog.log(
                request, 'added_member', 'MatrimonyProfile', profile.cm_id,
                f"Pastor added {full_name} from {church.name if church else 'unknown'} (fast-track)"
            )

            messages.success(request, f'Member {full_name} added successfully! (CM-ID: {profile.cm_id})')
            return redirect('ca_members')

        except Exception as e:
            messages.error(request, 'An error occurred while adding the member. Please try again.')
            logger.exception('Church admin add member error for phone=%s', phone)
            return render(request, 'church_admin/ca-add-member.html', {'church': church})

    return render(request, 'church_admin/ca-add-member.html', {'church': church})


# ══════════════════════════════════════════════
# HELPER FUNCTIONS
# ══════════════════════════════════════════════

def _get_user_branch(user):
    """Get the branch assigned to this admin user."""
    if user.is_superuser:
        from .models import Branch
        return Branch.objects.first()  # Allow superuser to test Branch Admin dashboard
    try:
        return user.staff_profile.branch
    except Exception:
        return None


def _get_user_church(user):
    """Get the church managed by this admin user."""
    try:
        return user.staff_profile.church
    except Exception:
        # Also check if they're linked via Church.admin_user
        try:
            return user.managed_church
        except Exception:
            return None


def _create_user_and_profile(request, phone, full_name, email, password, *,
                             branch=None, church=None, church_name=None,
                             status='pending', user_type='online_user',
                             referred_by_pastor=False, use_form_data=None):

    # Source of field data — either a validated form or raw POST
    src = use_form_data if use_form_data else request.POST
    _get = src.get if isinstance(src, dict) else src.get

    phone = normalize_phone(phone)

    # 1. Create Django User
    user = User.objects.create_user(
        username=phone,
        email=email,
        password=password,
        first_name=full_name.split()[0] if ' ' in full_name else full_name,
        last_name=full_name.split()[-1] if ' ' in full_name else '',
    )

    # 2. Resolve church name
    resolved_church_name = church_name or _get('church_name', '')

    # 3. Build sibling details
    has_siblings = _get('has_siblings', '') == 'True'
    if has_siblings:
        if use_form_data and isinstance(use_form_data, dict) and '_form_ref' in use_form_data:
            sibling_details = use_form_data['_form_ref'].get_sibling_details()
        else:
            bm = _get('brothers_married', 0) or _get('siblings_married', 0) or 0
            bu = _get('brothers_unmarried', 0) or 0
            sm = _get('sisters_married', 0) or 0
            su = _get('sisters_unmarried', 0) or 0
            total = _get('siblings_total', 0) or 0
            sibling_details = (
                f"Brothers Married: {bm}, Brothers Unmarried: {bu}, "
                f"Sisters Married: {sm}, Sisters Unmarried: {su}"
            )
    else:
        sibling_details = ''

    # 4. Create Matrimony Profile
    profile = MatrimonyProfile.objects.create(
        user=user,
        full_name=full_name,
        phone=phone,
        email=email,
        date_of_birth=_get('date_of_birth') or None,
        gender=_get('gender'),
        marital_status=_get('marital_status') or 'never_married',
        height=_get('height'),
        complexion=_get('complexion'),
        profile_for=_get('profile_for') or 'myself',
        denomination=_get('denomination'),
        church_name=resolved_church_name,
        church=church,
        is_baptized=_get('is_baptized', '') == 'True',
        mother_tongue=_get('mother_tongue'),
        nationality=_get('nationality') or 'Indian',
        languages_known=_get('languages_known'),
        father_name=_get('father_name'),
        father_occupation=_get('father_occupation'),
        mother_name=_get('mother_name'),
        mother_occupation=_get('mother_occupation'),
        has_siblings=has_siblings,
        sibling_details=sibling_details,
        weight=_get('weight'),
        education=_get('education'),
        additional_qualifications=_get('additional_qualifications'),
        willingness_to_relocate=_get('willingness_to_relocate'),
        profession=_get('profession'),
        job_title=_get('job_title'),
        company=_get('company'),
        monthly_income=_get('monthly_income'),
        work_location=_get('work_location'),
        food_preference=_get('food_preference') or 'non_vegetarian',
        employment_status=_get('employment_status') or None,
        about_me=_get('about_me'),
        
        # — Spiritual details additions
        salvation_experience=_get('salvation_experience'),
        church_name_address=_get('church_name_address'),
        pastor_details=_get('pastor_details'),
        church_membership_status=_get('church_membership_status'),
        church_attendance_frequency=_get('church_attendance_frequency'),
        ministry_involvement=_get('ministry_involvement_details') if _get('ministry_involvement_status') == 'Yes' else 'No',
        willing_premarital_training=_get('willing_premarital_training') or 'Yes',
        
        # — Personal/Family detail additions
        current_address=_get('current_address'),
        permanent_address=_get('permanent_address'),
        city=_get('city'),
        state=_get('state'),
        physical_disability=_get('physical_disability'),
        hobbies_interests=_get('hobbies_interests'),
        family_values=_get('family_values') or None,
        family_background=_get('family_background'),
        native_place=_get('native_place'),
        family_current_address=_get('family_current_address'),

        partner_preferences=_get('partner_preferences'),
        referred_by_pastor=referred_by_pastor,
        branch=branch,
        status=status,
        user_type=user_type,
        # Structured partner preferences
        pref_age_min=int(_get('pref_age_min') or 18),
        pref_age_max=int(_get('pref_age_max') or 40),
        pref_height_min=_get('pref_height_min') or "4'0\"",
        pref_height_max=_get('pref_height_max') or "7'0\"",
        pref_marital_status=_get('pref_marital_status') or 'any',
        pref_employment_status=_get('pref_employment_status') or 'any',
        pref_state=", ".join(src.getlist('pref_state')) if hasattr(src, 'getlist') and src.getlist('pref_state') else _get('pref_state'),
        pref_city=", ".join(src.getlist('pref_city')) if hasattr(src, 'getlist') and src.getlist('pref_city') else _get('pref_city'),
        pref_denomination=_get('pref_denomination'),
        pref_mother_tongue=_get('pref_mother_tongue'),
    )

    # 5. Handle profile photo (single dedicated field)
    if 'profile_photo' in request.FILES:
        profile_photo = request.FILES['profile_photo']
        if profile_photo.content_type in ALLOWED_IMAGE_TYPES and profile_photo.size <= MAX_UPLOAD_SIZE_BYTES:
            profile.profile_photo = profile_photo
            profile.save()
        else:
            logger.warning(
                'Rejected profile photo upload: type=%s size=%s for phone=%s',
                profile_photo.content_type, profile_photo.size, phone
            )

    # 5.5 Handle additional viewing photos (profile_photos multiple field)
    photos = request.FILES.getlist('profile_photos')
    for extra_photo in photos:
        if extra_photo.content_type in ALLOWED_IMAGE_TYPES and extra_photo.size <= MAX_UPLOAD_SIZE_BYTES:
            Document.objects.create(
                profile=profile,
                file=extra_photo,
                doc_type='photo',
                status='pending'
            )
        else:
            logger.warning(
                'Rejected extra profile photo upload: type=%s size=%s for phone=%s',
                extra_photo.content_type, extra_photo.size, phone
            )

    # 6. Handle identity documents (with validation)
    doc_map = {
        'doc_aadhaar': 'aadhaar',
        'doc_pan_dl': 'pancard',
        'doc_voter_id': 'voter_id',
        'doc_passport': 'passport',
        'doc_age_proof': 'age_proof',
        'doc_education_proof': 'education',
        'doc_church_certificate': 'baptism_cert',
    }
    for file_key, doc_type in doc_map.items():
        if file_key in request.FILES:
            uploaded = request.FILES[file_key]
            if uploaded.content_type in ALLOWED_DOC_TYPES and uploaded.size <= MAX_UPLOAD_SIZE_BYTES:
                Document.objects.create(
                    profile=profile,
                    file=uploaded,
                    doc_type=doc_type,
                )
            else:
                logger.warning(
                    'Rejected document upload %s: type=%s size=%s for phone=%s',
                    file_key, uploaded.content_type, uploaded.size, phone
                )

    # 7. Send Welcome Email
    if email:
        from django.core.mail import send_mail
        from django.conf import settings
        
        subject = 'Welcome to Covenant Matrimony – Registration Successful'
        message = f"""Dear Member,
Greetings in the precious name of our Lord Jesus Christ.

Thank you for registering with Covenant Matrimony. We are delighted to welcome you to our ministry-based Christian matrimony family.

Your registration has been received successfully. Our team will verify your profile and submitted documents within 24 hours. Once your profile is verified, it will be activated.

Login Details www.covenantmatrimony.in
User ID: {profile.cm_id}

You can then log in to view suitable verified matches. For your privacy and security, profile photos will remain blurred until both members express mutual interest.

Registration is Free. If you would like to know more about our membership packages, please contact us.

"God sets the solitary in families." — Psalm 68:6

We pray that the Lord will guide you and bless you with a suitable God-given helpmate according to His perfect will and timing.

For any assistance, please contact:
Member Support: +91 9480147008

Blessings,
Covenant Matrimony Team"""
        
        try:
            send_mail(
                subject,
                message,
                None,  # Uses DEFAULT_FROM_EMAIL
                [email],
                fail_silently=True,
            )
        except Exception as e:
            logger.error('Failed to send welcome email to %s: %s', email, str(e))

    # 8. Auto-mark matching RegisterLead as converted
    try:
        lead = RegisterLead.objects.filter(phone=phone).first()
        if lead and lead.lead_status != 'converted':
            lead.lead_status = 'converted'
            lead.converted_profile = profile
            lead.save(update_fields=['lead_status', 'converted_profile'])
    except Exception:
        pass  # Non-critical — don't block registration if lead update fails

    return user, profile


# ══════════════════════════════════════════════
# USER DASHBOARD VIEWS
# ══════════════════════════════════════════════

import json
from django.db.models import Q
from django.db.models.fields.files import ImageFieldFile

def parse_height(height_str):
    if not height_str: return 0
    try:
        parts = height_str.split("'")
        ft = int(parts[0])
        inc = int(parts[1].replace('"', ''))
        return ft * 12 + inc
    except:
        return 0

def get_suggested_matches(profile):
    opposite_gender = 'female' if profile.gender == 'male' else 'male'
    candidates = MatrimonyProfile.objects.filter(gender=opposite_gender, status='verified')

    # Exclude those already in a non-rejected match
    existing_match_profile_ids = Match.objects.filter(
        Q(profile_groom=profile) | Q(profile_bride=profile)
    ).exclude(status='rejected').values_list(
        'profile_bride' if profile.gender == 'male' else 'profile_groom', flat=True
    )
    candidates = candidates.exclude(id__in=existing_match_profile_ids)

    # ── My preferences (with safe defaults) ──
    my_age_min = profile.pref_age_min or 18
    my_age_max = profile.pref_age_max or 70
    my_ht_min = parse_height(profile.pref_height_min) or 0   # 0 means "no min restriction"
    my_ht_max = parse_height(profile.pref_height_max) or 999  # 999 means "no max restriction"
    my_mar_stat = profile.pref_marital_status or 'any'
    my_emp_stat = profile.pref_employment_status or 'any'
    my_pref_state = (profile.pref_state or '').strip().lower()
    my_pref_city = (profile.pref_city or '').strip().lower()
    my_pref_denomination = (profile.pref_denomination or '').strip().lower()
    my_pref_mother_tongue = (profile.pref_mother_tongue or '').strip().lower()

    # ── My own attributes (for two-way soft check) ──
    my_ht = parse_height(profile.height)   # 0 if not set — skip two-way height check in that case
    my_age = profile.age or 0
    my_mar = profile.marital_status
    my_emp = profile.employment_status
    my_state_val = (profile.branch.state if profile.branch else '').strip().lower()
    my_city_val = (profile.work_location or (profile.branch.city if profile.branch else '')).strip().lower()

    suggested = []

    for cand in candidates:
        cand_ht = parse_height(cand.height)
        cand_age = cand.age or 0

        # ── Filter: MY preferences against candidate ──
        # Age — skip check only if candidate age is unknown (0)
        if cand_age > 0:
            if cand_age < my_age_min or cand_age > my_age_max:
                continue

        # Height — only filter if both heights are known
        if my_ht_min > 0 and cand_ht > 0 and cand_ht < my_ht_min:
            continue
        if my_ht_max < 999 and cand_ht > 0 and cand_ht > my_ht_max:
            continue

        if my_mar_stat != 'any' and cand.marital_status and cand.marital_status != my_mar_stat:
            continue

        if my_emp_stat != 'any' and cand.employment_status and cand.employment_status != my_emp_stat:
            continue

        # Location: only filter if candidate actually has location data
        cand_state = (cand.branch.state if cand.branch else '').strip().lower()
        cand_city = (cand.work_location or (cand.branch.city if cand.branch else '')).strip().lower()

        if my_pref_state and my_pref_state not in ('any', '') and cand_state:
            my_pref_states_list = [s.strip() for s in my_pref_state.split(',')]
            if cand_state not in my_pref_states_list:
                continue
        if my_pref_city and my_pref_city not in ('any', '') and cand_city:
            my_pref_cities_list = [c.strip() for c in my_pref_city.split(',')]
            if cand_city not in my_pref_cities_list:
                continue

        # ── Two-way soft check: does candidate's preference accept ME? ──
        # Skip individual checks if my own attribute is unknown (0 / None)
        cand_pref_age_min = cand.pref_age_min or 18
        cand_pref_age_max = cand.pref_age_max or 70
        cand_pref_ht_min = parse_height(cand.pref_height_min) or 0
        cand_pref_ht_max = parse_height(cand.pref_height_max) or 999
        cand_pref_mar_stat = cand.pref_marital_status or 'any'
        cand_pref_emp_stat = cand.pref_employment_status or 'any'
        cand_pref_state = (cand.pref_state or '').strip().lower()
        cand_pref_city = (cand.pref_city or '').strip().lower()
        cand_pref_denomination = (cand.pref_denomination or '').strip().lower()
        cand_pref_mother_tongue = (cand.pref_mother_tongue or '').strip().lower()

        if my_age > 0:
            if my_age < cand_pref_age_min or my_age > cand_pref_age_max:
                continue

        if my_ht > 0:
            if cand_pref_ht_min > 0 and my_ht < cand_pref_ht_min:
                continue
            if cand_pref_ht_max < 999 and my_ht > cand_pref_ht_max:
                continue

        if cand_pref_mar_stat != 'any' and my_mar and my_mar != cand_pref_mar_stat:
            continue

        if cand_pref_emp_stat != 'any' and my_emp and my_emp != cand_pref_emp_stat:
            continue

        if cand_pref_state and cand_pref_state not in ('any', '') and my_state_val:
            cand_pref_states_list = [s.strip() for s in cand_pref_state.split(',')]
            if my_state_val not in cand_pref_states_list:
                continue
        if cand_pref_city and cand_pref_city not in ('any', '') and my_city_val:
            cand_pref_cities_list = [c.strip() for c in cand_pref_city.split(',')]
            if my_city_val not in cand_pref_cities_list:
                continue
        
        my_denomination_val = (profile.denomination or '').strip().lower()
        my_mother_tongue_val = (profile.mother_tongue or '').strip().lower()
        
        if cand_pref_denomination and cand_pref_denomination not in ('any', '') and my_denomination_val:
            if cand_pref_denomination != my_denomination_val:
                continue
        if cand_pref_mother_tongue and cand_pref_mother_tongue not in ('any', '') and my_mother_tongue_val:
            if cand_pref_mother_tongue != my_mother_tongue_val:
                continue

        suggested.append(cand)

    return suggested


def calculate_profile_completion(profile):
    fields_to_check = [
        profile.full_name, profile.phone, profile.email, profile.date_of_birth,
        profile.gender, profile.marital_status, profile.height, profile.weight,
        profile.profile_photo, profile.denomination, profile.church_name,
        profile.mother_tongue, profile.education, profile.profession,
        profile.monthly_income, profile.work_location, profile.about_me
    ]
    filled_fields = sum(1 for field in fields_to_check if field)
    return int((filled_fields / len(fields_to_check)) * 100)

def serialize_profile(p, current_profile=None, match_data=None):
    """Serialize MatrimonyProfile instance to JS-friendly dict."""
    badge = 'verified'
    if p.status == 'verified':
        badge = 'verified'
    
    has_sub = p.subscriptions.filter(is_active=True).exists()
    if has_sub:
        badge = 'premium'
    elif p.created_at and (timezone.now() - p.created_at).days < 10:
        badge = 'new'

    tag = 'preferred'
    if has_sub:
        tag = 'premium'
    elif current_profile and p.branch and current_profile.branch and p.branch.city == current_profile.branch.city:
        tag = 'nearby'
    elif p.created_at and (timezone.now() - p.created_at).days < 10:
        tag = 'new'

    image_url = p.profile_photo.url if p.profile_photo else "/static/img/default-avatar.png"
    if not p.profile_photo:
        image_url = f"https://i.pravatar.cc/400?img={p.id}"

    match_pct = 50  # base
    if current_profile:
        # Denomination match: +20
        if p.denomination and current_profile.denomination and p.denomination == current_profile.denomination:
            match_pct += 20
        # Age within preferred range: +10
        p_age = p.age or 0
        if p_age and current_profile.pref_age_min and current_profile.pref_age_max:
            if current_profile.pref_age_min <= p_age <= current_profile.pref_age_max:
                match_pct += 10
        # Location match (state): +10
        p_state = (p.branch.state if p.branch else '').strip().lower()
        my_state = (current_profile.branch.state if current_profile.branch else '').strip().lower()
        if p_state and my_state and p_state == my_state:
            match_pct += 10
        # Mother tongue match: +5
        if p.mother_tongue and current_profile.mother_tongue and p.mother_tongue.lower() == current_profile.mother_tongue.lower():
            match_pct += 5
        # Marital status preference: +5
        if not current_profile.pref_marital_status or current_profile.pref_marital_status == 'any' or p.marital_status == current_profile.pref_marital_status:
            match_pct += 5
        if match_pct > 99:
            match_pct = 99

    extra_photo_count = p.documents.filter(doc_type='photo', status='approved').count()
    total_photos = (1 if p.profile_photo else 0) + extra_photo_count

    data = {
        'id': p.id,
        'memberId': p.cm_id,
        'name': p.full_name.split()[0] if p.full_name else "User",
        'fullName': p.full_name,
        'age': p.age or "",
        'city': p.work_location or (p.branch.city if p.branch else ""),
        'state': p.branch.state if p.branch else "",
        'denomination': p.denomination or "",
        'parish': p.church_name or (p.church.name if p.church else ""),
        'education': p.education or "",
        'profession': p.profession or "",
        'height': p.height or "",
        'income': p.monthly_income or "",
        'motherTongue': p.mother_tongue or "",
        'phone': "",
        'about': p.about_me or "",
        'image': image_url,
        'badge': badge,
        'matchPct': match_pct,
        'verified': p.status in ['verified', 'matched', 'closed'],
        'tag': tag,
        'photos': total_photos,
        'blurred': getattr(p, 'is_photo_blurred', False),
    }
    
    if match_data:
        data['matchData'] = match_data
        if 'blurred' in match_data:
            data['blurred'] = match_data['blurred']
            
    return data


def get_shortlist_ids(profile):
    """Retrieve shortlisted profile IDs stored in partner_preferences."""
    if profile.partner_preferences:
        try:
            data = json.loads(profile.partner_preferences)
            if isinstance(data, dict) and 'shortlisted' in data:
                return data['shortlisted']
        except Exception:
            pass
    return []


def save_shortlist_ids(profile, ids):
    """Save shortlisted profile IDs in partner_preferences."""
    current_text = ""
    if profile.partner_preferences:
        try:
            existing_data = json.loads(profile.partner_preferences)
            if isinstance(existing_data, dict):
                current_text = existing_data.get('text', '')
            else:
                current_text = profile.partner_preferences
        except Exception:
            current_text = profile.partner_preferences
            
    new_data = {
        'text': current_text,
        'shortlisted': ids
    }
    profile.partner_preferences = json.dumps(new_data)
    profile.save()


def get_notifications(profile, suggested_ids, mutual_matches_ids, interests_received_ids):
    """Generate dynamic notifications for the user."""
    from django.utils.timesince import timesince

    # 1. Safely create notifications for newly suggested matches
    for r_id in suggested_ids:
        try:
            p = MatrimonyProfile.objects.get(id=r_id)
            # Create a notification if one doesn't exist for this suggested target
            Notification.objects.get_or_create(
                profile=profile,
                target_profile_id=r_id,
                notification_type='interest',
                defaults={
                    'text': f"A new match with {p.full_name} has been proposed for you by the Admin.",
                }
            )
        except MatrimonyProfile.DoesNotExist:
            pass

    # 2. Fetch all notifications from DB for this profile
    db_notifications = Notification.objects.filter(profile=profile).order_by('-created_at')[:20]
    
    notifications = []
    for n in db_notifications:
        # Time formatted as "X minutes/hours ago"
        time_str = f"{timesince(n.created_at).split(',')[0]} ago"
        if "0 minutes" in time_str or "0 seconds" in time_str:
            time_str = "Just now"

        notifications.append({
            'id': n.id,
            'type': n.notification_type,
            'text': n.text,
            'time': time_str,
            'unread': not n.is_read
        })

    return notifications


def _get_dashboard_context(request, active_tab):
    """Helper to compile general context for user dashboard views."""
    profile = get_object_or_404(MatrimonyProfile, user=request.user)
    
    # 1. Get mutual matches, interests sent, interests received
    matches = Match.objects.filter(Q(profile_groom=profile) | Q(profile_bride=profile)).exclude(status='rejected')
    
    opposite_profiles_serialized = []
    mutual_matches_ids = []
    interests_sent_ids = []
    interests_received_ids = []

    for m in matches:
        is_groom = profile.gender == 'male'
        partner_profile = m.profile_bride if is_groom else m.profile_groom
        target_id = partner_profile.id
        
        user_accepted = m.groom_accepted if is_groom else m.bride_accepted
        partner_accepted = m.bride_accepted if is_groom else m.groom_accepted
        
        # Profile owner's privacy setting: default is unblurred.
        # If the member chose to blur their profile photo, it remains blurred until mutual acceptance.
        is_mutual = (user_accepted and partner_accepted) or (m.status in ['accepted', 'confirmed'])
        blurred = getattr(partner_profile, 'is_photo_blurred', False) and not is_mutual
        
        match_data = {
            'match_id': m.id,
            'status': m.status,
            'user_accepted': user_accepted,
            'partner_accepted': partner_accepted,
            'blurred': blurred
        }
        
        opposite_profiles_serialized.append(serialize_profile(partner_profile, profile, match_data))
        
        if m.status in ['accepted', 'confirmed']:
            mutual_matches_ids.append(target_id)
        elif m.status == 'interest_sent':
            if user_accepted and not partner_accepted:
                interests_sent_ids.append(target_id)
            elif not user_accepted and partner_accepted:
                interests_received_ids.append(target_id)
                
    # 2. Get suggested matches
    suggested_profiles = get_suggested_matches(profile)
    suggested_ids = []
    for sp in suggested_profiles:
        suggested_ids.append(sp.id)
        # Suggestions obey the user's setting: unblurred by default!
        sp_data = serialize_profile(sp, profile, match_data={'blurred': getattr(sp, 'is_photo_blurred', False)})
        opposite_profiles_serialized.append(sp_data)
        
    shortlisted_ids = get_shortlist_ids(profile)
    notifications = get_notifications(profile, suggested_ids, mutual_matches_ids, interests_received_ids)
    
    # Serialize currentUser to match JS expected format
    city_name = profile.city or profile.work_location or (profile.branch.city if profile.branch else "")
    state_name = profile.state or (profile.branch.state if profile.branch else "")
    branch_city_name = profile.branch.city if profile.branch else ""
    branch_state_name = profile.branch.state if profile.branch else ""

    # Parse sibling counts if stored in the standard format
    bm, bu, sm, su = 0, 0, 0, 0
    if profile.sibling_details:
        m_bm = re.search(r'Brothers Married:\s*(\d+)', profile.sibling_details)
        m_bu = re.search(r'Brothers Unmarried:\s*(\d+)', profile.sibling_details)
        m_sm = re.search(r'Sisters Married:\s*(\d+)', profile.sibling_details)
        m_su = re.search(r'Sisters Unmarried:\s*(\d+)', profile.sibling_details)
        if m_bm: bm = int(m_bm.group(1))
        if m_bu: bu = int(m_bu.group(1))
        if m_sm: sm = int(m_sm.group(1))
        if m_su: su = int(m_su.group(1))

    pref_text = ""
    if profile.partner_preferences:
        try:
            data = json.loads(profile.partner_preferences)
            if isinstance(data, dict):
                pref_text = data.get('text', '')
            else:
                pref_text = profile.partner_preferences
        except Exception:
            pref_text = profile.partner_preferences

    # Identity documents metadata for the dashboard card
    doc_specs = [
        ('aadhaar', 'doc_aadhaar', 'Aadhaar Card', 'Government-issued ID proof', 'fa-fingerprint', True),
        ('age_proof', 'doc_age_proof', 'Age Proof', 'Birth Certificate / 10th Marksheet', 'fa-calendar-check', True),
        ('education', 'doc_education_proof', 'Education Proof', 'Degree / Marksheet / Certificate', 'fa-graduation-cap', True),
        ('baptism_cert', 'doc_church_certificate', 'Church Membership / Baptism Certificate', 'Issued by your local church/pastor', 'fa-church', True),
        ('passport', 'doc_passport', 'Passport', 'Optional nationality / ID proof', 'fa-passport', False),
    ]
    existing_docs = {}
    for d in profile.documents.exclude(doc_type='photo'):
        if d.doc_type not in existing_docs:
            existing_docs[d.doc_type] = d
    identity_docs = []
    for doc_type, form_key, label, hint, icon, is_required in doc_specs:
        doc_obj = existing_docs.get(doc_type)
        identity_docs.append({
            'doc_type': doc_type,
            'form_key': form_key,
            'label': label,
            'hint': hint,
            'icon': icon,
            'is_required': is_required,
            'doc': doc_obj,
        })

    pending_deletion_request = DeletionRequest.objects.filter(
        profile=profile, status='pending'
    ).first()
    latest_deletion_request = DeletionRequest.objects.filter(
        profile=profile
    ).first()
    
    current_user_data = {
        'name': profile.user.first_name or (profile.full_name.split()[0] if profile.full_name else "User"),
        'fullName': profile.full_name or "",
        'profileFor': profile.profile_for or 'myself',
        'gender': profile.gender or "",
        'age': profile.age or "",
        'email': profile.email or "",
        'phone': profile.phone or "",
        'city': city_name,
        'state': state_name,
        'workLocation': profile.work_location or branch_city_name,
        'branchCity': branch_city_name,
        'branchState': branch_state_name,
        'currentAddress': profile.current_address or "",
        'permanentAddress': profile.permanent_address or "",
        'physicalDisability': profile.physical_disability or "",
        'hobbiesInterests': profile.hobbies_interests or "",
        'familyValues': profile.family_values or "",
        'denomination': profile.denomination or "",
        'parish': profile.church_name or "",
        'salvationExperience': profile.salvation_experience or "",
        'churchNameAddress': profile.church_name_address or "",
        'pastorDetails': profile.pastor_details or "",
        'churchMembershipStatus': profile.church_membership_status or "",
        'churchAttendanceFrequency': profile.church_attendance_frequency or "",
        'ministryInvolvement': profile.ministry_involvement or "",
        'willingPremaritalTraining': profile.willing_premarital_training or "Yes",
        'education': profile.education or "",
        'additionalQualifications': profile.additional_qualifications or "",
        'willingnessToRelocate': profile.willingness_to_relocate or "",
        'profession': profile.profession or "",
        'jobTitle': profile.job_title or "",
        'company': profile.company or "",
        'height': profile.height or "",
        'income': profile.monthly_income or "",
        'motherTongue': profile.mother_tongue or "",
        'nationality': profile.nationality or "Indian",
        'languagesKnown': profile.languages_known or "",
        'isBaptized': profile.is_baptized,
        'about': profile.about_me or "",
        'memberId': profile.cm_id,
        'isPhotoBlurred': getattr(profile, 'is_photo_blurred', False),
        'image': profile.profile_photo.url if profile.profile_photo else "",
        'dob': profile.date_of_birth.strftime('%Y-%m-%d') if profile.date_of_birth else "",
        'dobDisplay': f"{profile.date_of_birth.strftime('%b %d, %Y')} ({profile.age} yrs)" if profile.date_of_birth else "Not specified",
        'maritalStatus': profile.marital_status or "",
        'weight': profile.weight or "",
        'complexion': profile.complexion or "",
        'foodPreference': profile.food_preference or "",
        'fatherName': profile.father_name or "",
        'fatherOccupation': profile.father_occupation or "",
        'motherName': profile.mother_name or "",
        'motherOccupation': profile.mother_occupation or "",
        'hasSiblings': profile.has_siblings,
        'brothersMarried': bm,
        'brothersUnmarried': bu,
        'sistersMarried': sm,
        'sistersUnmarried': su,
        'siblingDetails': profile.sibling_details or "",
        'familyBackground': profile.family_background or "",
        'nativePlace': profile.native_place or "",
        'familyCurrentAddress': profile.family_current_address or "",
        'partnerPreferences': pref_text,
        'prefState': profile.pref_state or "",
        'prefCity': profile.pref_city or "",
        'prefAgeMin': profile.pref_age_min or 18,
        'prefAgeMax': profile.pref_age_max or 70,
        'prefHeightMin': profile.pref_height_min or "4'0\"",
        'prefHeightMax': profile.pref_height_max or "7'0\"",
        'prefMaritalStatus': profile.pref_marital_status or "any",
        'prefEmploymentStatus': profile.pref_employment_status or "any",
        'prefDenomination': profile.pref_denomination or "",
        'prefMotherTongue': profile.pref_mother_tongue or "",
        'employmentStatus': profile.employment_status or "",
        'extraPhotos': [{'id': doc.id, 'url': doc.file.url} for doc in profile.documents.filter(doc_type='photo')],
        'currentPlanCode': profile.subscriptions.filter(is_active=True).first().plan if profile.subscriptions.filter(is_active=True).exists() else 'basic'
    }
    
    # Fetch subscription plans dynamically
    plans = SubscriptionPlan.objects.filter(is_active=True).order_by('sort_order', 'price')
    plans_data = []
    for p in plans:
        plans_data.append({
            'plan_code': p.plan_code,
            'name': p.name,
            'price': str(p.price).rstrip('0').rstrip('.') if p.price == int(p.price) else str(p.price),
            'duration': p.duration,
            'icon': p.icon,
            'button_text': p.button_text,
            'features': p.get_features_list(),
            'disabled_features': p.get_disabled_features_list(),
            'is_popular': p.is_popular
        })

    return {
        'profile': profile,
        'partner_preferences_text': pref_text,
        'identity_docs': identity_docs,
        'pending_deletion_request': pending_deletion_request,
        'latest_deletion_request': latest_deletion_request,
        'profile_completion': calculate_profile_completion(profile),
        'active_tab': active_tab,
        'current_user_json': json.dumps(current_user_data),
        'opposite_profiles_json': json.dumps(opposite_profiles_serialized),
        'suggested_ids': json.dumps(suggested_ids),
        'interests_sent_ids': json.dumps(interests_sent_ids),
        'interests_received_ids': json.dumps(interests_received_ids),
        'mutual_matches_ids': json.dumps(mutual_matches_ids),
        'shortlisted_ids': json.dumps(shortlisted_ids),
        'notifications_json': json.dumps(notifications),
        'subscription_plans_json': json.dumps(plans_data)
    }


@login_required
@onboarding_required
def user_dashboard(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
    return redirect('user_matches')


@login_required
@onboarding_required
def user_matches(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
    context = _get_dashboard_context(request, 'matches')
    return render(request, 'User_dashboard/matches.html', context)

@login_required
@onboarding_required
def user_match_detail(request, profile_id):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
        
    profile = get_object_or_404(MatrimonyProfile, user=request.user)
    target_profile = get_object_or_404(MatrimonyProfile, id=profile_id)
    
    match = Match.objects.filter(
        (Q(profile_groom=profile) & Q(profile_bride=target_profile)) |
        (Q(profile_groom=target_profile) & Q(profile_bride=profile))
    ).first()
    
    if (match and match.status == 'rejected') or profile.gender == target_profile.gender:
        messages.error(request, "You do not have permission to view this profile.")
        return redirect('user_matches')
        
    is_mutual = False
    if match:
        user_accepted = match.groom_accepted if profile.gender == 'male' else match.bride_accepted
        partner_accepted = match.bride_accepted if profile.gender == 'male' else match.groom_accepted
        is_mutual = (user_accepted and partner_accepted) or (match.status in ['accepted', 'confirmed'])
        
    blurred = getattr(target_profile, 'is_photo_blurred', False) and not is_mutual
        
    context = _get_dashboard_context(request, 'matches')
    context['target_profile'] = target_profile
    context['match'] = match
    context['is_blurred'] = blurred
    context['additional_photos'] = target_profile.documents.filter(doc_type='photo', status='approved')

    return render(request, 'User_dashboard/match_detail.html', context)


@login_required
@onboarding_required
def user_inbox(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
    context = _get_dashboard_context(request, 'inbox')
    return render(request, 'User_dashboard/inbox.html', context)


@login_required
@onboarding_required
def user_sent(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
    context = _get_dashboard_context(request, 'sent')
    return render(request, 'User_dashboard/sent.html', context)


@login_required
@onboarding_required
def user_shortlisted(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
    context = _get_dashboard_context(request, 'shortlisted')
    return render(request, 'User_dashboard/shortlisted.html', context)


@login_required
@onboarding_required
def user_notifications(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
    context = _get_dashboard_context(request, 'notifications')
    return render(request, 'User_dashboard/notifications.html', context)


@login_required
@onboarding_required
def user_profile(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
    context = _get_dashboard_context(request, 'profile')
    return render(request, 'User_dashboard/profile.html', context)


@login_required
@onboarding_required
@require_POST
def sync_state(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            profile = request.user.matrimony_profile

            shortlisted = data.get('shortlisted', [])

            # Only sync shortlist — match state is authoritative in DB,
            # not in localStorage. Deleting DB matches from client state
            # caused data loss when the JS state was stale/simulated.
            save_shortlist_ids(profile, shortlisted)

            return JsonResponse({'success': True})
        except Exception as e:
            logger.exception('sync_state error for user=%s', request.user.username)
            return JsonResponse({'success': False, 'error': 'An internal error occurred.'}, status=400)

    return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)


@login_required
@onboarding_required
@require_POST
def mark_notifications_read(request):
    try:
        data = json.loads(request.body)
        notification_ids = data.get('ids', [])
        profile = request.user.matrimony_profile
        
        if notification_ids:
            # Mark specific notifications as read
            Notification.objects.filter(profile=profile, id__in=notification_ids).update(is_read=True)
        else:
            # Mark all as read
            Notification.objects.filter(profile=profile).update(is_read=True)
            
        return JsonResponse({'success': True})
    except Exception as e:
        import logging
        logger = logging.getLogger(__name__)
        logger.exception('mark_notifications_read error for user=%s', request.user.username)
        return JsonResponse({'success': False, 'error': str(e)}, status=400)


@login_required
@onboarding_required
@require_POST
def update_profile(request):
    if request.method == 'POST':
        try:
            if request.content_type == 'application/json':
                data = json.loads(request.body)
            else:
                data = request.POST

            profile = request.user.matrimony_profile
            
            profile.full_name = data.get('fullName', profile.full_name)
            profile.gender = data.get('gender', profile.gender)
            profile.height = data.get('height', profile.height)
            profile.weight = data.get('weight', profile.weight)
            profile.complexion = data.get('complexion', profile.complexion)
            profile.marital_status = data.get('maritalStatus', profile.marital_status)
            profile.mother_tongue = data.get('motherTongue', profile.mother_tongue)
            profile.food_preference = data.get('foodPreference', profile.food_preference)
            profile.about_me = data.get('about', profile.about_me)
            profile.denomination = data.get('denomination', profile.denomination)
            profile.church_name = data.get('parish', profile.church_name)
            profile.education = data.get('education', profile.education)
            profile.profession = data.get('profession', profile.profession)
            profile.monthly_income = data.get('income', profile.monthly_income)
            city_value = data.get('city', profile.city)
            state_value = data.get('state', profile.state)
            if 'workLocation' in data:
                profile.work_location = data.get('workLocation', profile.work_location)
            elif city_value and not profile.work_location:
                profile.work_location = city_value
            profile.email = data.get('email', profile.email)
            profile.father_name = data.get('fatherName', profile.father_name)
            if state_value and city_value:
                branch = Branch.objects.filter(city__iexact=city_value.strip(), state__iexact=state_value.strip(), is_active=True).first()
                if branch:
                    profile.branch = branch
            profile.father_occupation = data.get('fatherOccupation', profile.father_occupation)
            profile.mother_name = data.get('motherName', profile.mother_name)
            profile.mother_occupation = data.get('motherOccupation', profile.mother_occupation)
            profile.has_siblings = data.get('hasSiblings', str(profile.has_siblings)) == 'True'
            if profile.has_siblings:
                try:
                    bm = int(data.get('brothersMarried') or 0)
                except (ValueError, TypeError):
                    bm = 0
                try:
                    bu = int(data.get('brothersUnmarried') or 0)
                except (ValueError, TypeError):
                    bu = 0
                try:
                    sm = int(data.get('sistersMarried') or 0)
                except (ValueError, TypeError):
                    sm = 0
                try:
                    su = int(data.get('sistersUnmarried') or 0)
                except (ValueError, TypeError):
                    su = 0
                if bm or bu or sm or su:
                    profile.sibling_details = (
                        f"Brothers Married: {bm}, Brothers Unmarried: {bu}, "
                        f"Sisters Married: {sm}, Sisters Unmarried: {su}"
                    )
                else:
                    profile.sibling_details = data.get('siblingDetails', profile.sibling_details)
            else:
                profile.sibling_details = ''
            if 'partnerPreferences' in data:
                new_text = data['partnerPreferences']
                current_json = {"text": "", "shortlisted": []}
                if profile.partner_preferences:
                    try:
                        parsed = json.loads(profile.partner_preferences)
                        if isinstance(parsed, dict):
                            current_json = parsed
                        else:
                            current_json['text'] = profile.partner_preferences
                    except Exception:
                        current_json['text'] = profile.partner_preferences
                current_json['text'] = new_text
                profile.partner_preferences = json.dumps(current_json)
            profile.pref_state = data.get('prefState', profile.pref_state)
            profile.pref_city = data.get('prefCity', profile.pref_city)
            profile.pref_denomination = data.get('prefDenomination', profile.pref_denomination)
            profile.pref_mother_tongue = data.get('prefMotherTongue', profile.pref_mother_tongue)
            profile.profile_for = data.get('profileFor', profile.profile_for)
            profile.is_baptized = data.get('isBaptized', str(profile.is_baptized)) == 'True'
            profile.nationality = data.get('nationality', profile.nationality)
            profile.languages_known = data.get('languagesKnown', profile.languages_known)
            profile.job_title = data.get('jobTitle', profile.job_title)
            profile.company = data.get('company', profile.company)
            if 'employmentStatus' in data and data['employmentStatus']:
                profile.employment_status = data['employmentStatus']
            
            # Spiritual Details
            if 'salvationExperience' in data: profile.salvation_experience = data['salvationExperience']
            if 'churchNameAddress' in data: profile.church_name_address = data['churchNameAddress']
            if 'pastorDetails' in data: profile.pastor_details = data['pastorDetails']
            if 'churchMembershipStatus' in data: profile.church_membership_status = data['churchMembershipStatus']
            if 'churchAttendanceFrequency' in data: profile.church_attendance_frequency = data['churchAttendanceFrequency']
            if 'ministryInvolvement' in data: profile.ministry_involvement = data['ministryInvolvement']
            if 'willingPremaritalTraining' in data: profile.willing_premarital_training = data['willingPremaritalTraining']
            
            # Education Details
            if 'additionalQualifications' in data: profile.additional_qualifications = data['additionalQualifications']
            if 'willingnessToRelocate' in data: profile.willingness_to_relocate = data['willingnessToRelocate']
            
            # Personal Details
            if 'currentAddress' in data: profile.current_address = data['currentAddress']
            if 'permanentAddress' in data: profile.permanent_address = data['permanentAddress']
            if 'city' in data: profile.city = data['city']
            if 'state' in data: profile.state = data['state']
            if 'physicalDisability' in data: profile.physical_disability = data['physicalDisability']
            if 'hobbiesInterests' in data: profile.hobbies_interests = data['hobbiesInterests']
            if 'familyValues' in data: profile.family_values = data['familyValues']
            
            # Family Details
            if 'familyBackground' in data: profile.family_background = data['familyBackground']
            if 'nativePlace' in data: profile.native_place = data['nativePlace']
            if 'familyCurrentAddress' in data: profile.family_current_address = data['familyCurrentAddress']

            if 'prefAgeMin' in data and data['prefAgeMin']: profile.pref_age_min = int(data['prefAgeMin'])
            if 'prefAgeMax' in data and data['prefAgeMax']: profile.pref_age_max = int(data['prefAgeMax'])
            if 'prefHeightMin' in data: profile.pref_height_min = data['prefHeightMin']
            if 'prefHeightMax' in data: profile.pref_height_max = data['prefHeightMax']
            if 'prefMaritalStatus' in data: profile.pref_marital_status = data['prefMaritalStatus']
            if 'prefEmploymentStatus' in data: profile.pref_employment_status = data['prefEmploymentStatus']
            
            if 'isPhotoBlurred' in data or 'is_photo_blurred' in data:
                b_val = data.get('isPhotoBlurred', data.get('is_photo_blurred'))
                profile.is_photo_blurred = (b_val is True or b_val == 'true' or b_val == 'True' or b_val == 1 or b_val == '1')

            # Handle DOB
            dob_str = data.get('dob')
            if dob_str:
                from datetime import datetime
                try:
                    profile.date_of_birth = datetime.strptime(dob_str, '%Y-%m-%d').date()
                except ValueError:
                    pass
            
            # Validate profile photo upload
            if 'profile_photo' in request.FILES:
                photo = request.FILES['profile_photo']
                if photo.content_type not in ALLOWED_IMAGE_TYPES:
                    return JsonResponse({
                        'success': False,
                        'error': 'Invalid image format. Only JPG, PNG, WebP and GIF are allowed.'
                    }, status=400)
                if photo.size > MAX_UPLOAD_SIZE_BYTES:
                    return JsonResponse({
                        'success': False,
                        'error': f'Image too large. Maximum size is {MAX_UPLOAD_SIZE_MB}MB.'
                    }, status=400)
                profile.profile_photo = photo
            
            profile.save()

            # Handle identity document re-uploads
            doc_map = {
                'doc_aadhaar': 'aadhaar',
                'doc_pan_dl': 'pancard',
                'doc_voter_id': 'voter_id',
                'doc_passport': 'passport',
                'doc_age_proof': 'age_proof',
                'doc_education_proof': 'education',
                'doc_church_certificate': 'baptism_cert',
            }
            for file_key, doc_type in doc_map.items():
                if file_key in request.FILES:
                    uploaded = request.FILES[file_key]
                    if uploaded.content_type not in ALLOWED_DOC_TYPES:
                        return JsonResponse({
                            'success': False,
                            'error': f'Invalid format for {file_key}. Only JPG, PNG, WebP, GIF, and PDF are allowed.'
                        }, status=400)
                    if uploaded.size > MAX_UPLOAD_SIZE_BYTES:
                        return JsonResponse({
                            'success': False,
                            'error': f'Document too large. Maximum file size is {MAX_UPLOAD_SIZE_MB}MB.'
                        }, status=400)
                    doc = Document.objects.filter(profile=profile, doc_type=doc_type).first()
                    if doc:
                        doc.file = uploaded
                        doc.status = 'pending'  # Re-upload requires re-verification
                        doc.rejection_reason = ''
                        doc.save()
                    else:
                        Document.objects.create(
                            profile=profile,
                            file=uploaded,
                            doc_type=doc_type,
                            status='pending',
                        )
            
            # Handle additional profile photos (for viewing)
            if 'profile_photos' in request.FILES:
                extra_photos = request.FILES.getlist('profile_photos')
                for ep in extra_photos:
                    if ep.content_type in ALLOWED_IMAGE_TYPES and ep.size <= MAX_UPLOAD_SIZE_BYTES:
                        Document.objects.create(
                            profile=profile,
                            file=ep,
                            doc_type='photo',
                            status='pending'
                        )
                    else:
                        logger.warning(
                            'Rejected extra profile photo upload: type=%s size=%s for user=%s',
                            ep.content_type, ep.size, request.user.username
                        )

            user = request.user
            full_name = profile.full_name
            user.first_name = full_name.split()[0] if ' ' in full_name else full_name
            user.last_name = full_name.split()[-1] if ' ' in full_name else ''
            user.save()
            
            image_url = profile.profile_photo.url if profile.profile_photo else ""
            extra_photos_data = [{'id': doc.id, 'url': doc.file.url} for doc in profile.documents.filter(doc_type='photo')]
            docs_data = [
                {
                    'doc_type': d.doc_type,
                    'url': d.file.url if d.file else '',
                    'status': d.status,
                    'status_display': d.get_status_display(),
                    'rejection_reason': d.rejection_reason or '',
                }
                for d in profile.documents.exclude(doc_type='photo')
            ]
            dob_display = (
                f"{profile.date_of_birth.strftime('%b %d, %Y')} ({profile.age} yrs)"
                if profile.date_of_birth else "Not specified"
            )
            return JsonResponse({
                'success': True,
                'image_url': image_url,
                'extra_photos': extra_photos_data,
                'documents': docs_data,
                'dob_display': dob_display,
                'age': profile.age or '',
                'is_photo_blurred': profile.is_photo_blurred
            })
        except Exception as e:
            logger.exception('update_profile error for user=%s', request.user.username)
            return JsonResponse({'success': False, 'error': 'An internal error occurred.'}, status=400)
            
    return JsonResponse({'success': False, 'error': 'Method not allowed'}, status=405)


@login_required
@onboarding_required
@require_POST
def toggle_photo_blur(request):
    """Toggle or set whether current user's profile photo is blurred to others."""
    try:
        profile = request.user.matrimony_profile
        data = {}
        if request.body:
            try:
                data = json.loads(request.body)
            except Exception:
                pass
        
        if 'is_blurred' in data or 'is_photo_blurred' in data or 'isPhotoBlurred' in data:
            val = data.get('is_blurred', data.get('is_photo_blurred', data.get('isPhotoBlurred')))
            profile.is_photo_blurred = (val is True or val == 'true' or val == 'True' or val == 1 or val == '1')
        else:
            profile.is_photo_blurred = not profile.is_photo_blurred
            
        profile.save(update_fields=['is_photo_blurred'])
        
        state_text = 'blurred to other members' if profile.is_photo_blurred else 'unblurred and visible to other members'
        return JsonResponse({
            'success': True,
            'is_photo_blurred': profile.is_photo_blurred,
            'message': f'Your profile photo is now {state_text}.'
        })
    except Exception as e:
        logger.exception('toggle_photo_blur error for user=%s', request.user.username)
        return JsonResponse({'success': False, 'error': 'Failed to update photo privacy.'}, status=400)


@login_required
@onboarding_required
def user_accept_match(request, target_id):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)

    profile = get_object_or_404(MatrimonyProfile, user=request.user)
    target_profile = get_object_or_404(MatrimonyProfile, id=target_id)

    # Prevent same-gender matches
    if profile.gender == target_profile.gender:
        messages.error(request, "Invalid match request.")
        return redirect('user_matches')

    if profile.gender == 'male':
        match, created = Match.objects.get_or_create(
            profile_groom=profile, profile_bride=target_profile,
            defaults={'status': 'interest_sent', 'groom_accepted': True, 'bride_accepted': False}
        )
        if not created:
            match.groom_accepted = True
    else:
        match, created = Match.objects.get_or_create(
            profile_groom=target_profile, profile_bride=profile,
            defaults={'status': 'interest_sent', 'groom_accepted': False, 'bride_accepted': True}
        )
        if not created:
            match.bride_accepted = True

    if match.groom_accepted and match.bride_accepted:
        match.status = 'accepted'
    else:
        match.status = 'interest_sent'

    match.save()
    if match.status == 'accepted':
        # Create mutual match notifications for both
        Notification.objects.create(
            profile=profile,
            notification_type='accept',
            text=f"It's a match! You and {target_profile.full_name} are now connected."
        )
        Notification.objects.create(
            profile=target_profile,
            notification_type='accept',
            text=f"It's a match! You and {profile.full_name} are now connected."
        )
        messages.success(
            request,
            f"It's a match! You and {target_profile.full_name} have accepted each other. "
            f"The Pastor will coordinate your meeting soon."
        )
    else:
        # Interest sent - notify target
        Notification.objects.create(
            profile=target_profile,
            notification_type='interest',
            text=f"{profile.full_name} has expressed interest in your profile."
        )
        messages.success(request, f"Interest sent to {target_profile.full_name}.")
    return redirect('user_matches')

@login_required
@onboarding_required
def user_decline_match(request, target_id):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
        
    profile = get_object_or_404(MatrimonyProfile, user=request.user)
    target_profile = get_object_or_404(MatrimonyProfile, id=target_id)
    
    if profile.gender == 'male':
        match = Match.objects.filter(profile_groom=profile, profile_bride=target_profile).first()
    else:
        match = Match.objects.filter(profile_groom=target_profile, profile_bride=profile).first()
        
    if match:
        match.status = 'rejected'
        match.save()
        messages.success(request, "Match declined.")
    else:
        # If no match exists, maybe they declined a suggestion?
        # We should create a rejected match to prevent it from showing up again
        if profile.gender == 'male':
            Match.objects.create(profile_groom=profile, profile_bride=target_profile, status='rejected')
        else:
            Match.objects.create(profile_groom=target_profile, profile_bride=profile, status='rejected')
        messages.success(request, "Profile hidden.")
        
    return redirect('user_matches')


@login_required
@super_admin_required
def sa_successful_marriages(request):
    marriages = SuccessfulMarriage.objects.all()
    return render(request, 'super_admin/sa-successful-marriages.html', {'marriages': marriages})


@login_required
@super_admin_required
def sa_add_successful_marriage(request):
    if request.method == 'POST':
        bride_id = request.POST.get('bride_id')
        groom_id = request.POST.get('groom_id')
        marriage_date = request.POST.get('marriage_date')
        notes = request.POST.get('notes')

        if bride_id and groom_id:
            bride = get_object_or_404(MatrimonyProfile, id=bride_id)
            groom = get_object_or_404(MatrimonyProfile, id=groom_id)
            
            # Create successful marriage record
            marriage = SuccessfulMarriage.objects.create(
                bride=bride,
                groom=groom,
                marriage_date=marriage_date if marriage_date else None,
                notes=notes,
                created_by=request.user
            )

            # Update statuses to closed
            bride.status = 'closed'
            groom.status = 'closed'
            bride.save(update_fields=['status'])
            groom.save(update_fields=['status'])
            
            # Cancel any active subscriptions for both users
            Subscription.objects.filter(profile__in=[bride, groom], is_active=True).update(is_active=False)

            ActivityLog.log(request, "record_successful_marriage", "SuccessfulMarriage", description=f"Recorded successful marriage: {groom.cm_id} & {bride.cm_id}")
            messages.success(request, "Successful marriage recorded successfully! The profiles have been marked as Closed.")
            return redirect('sa_successful_marriages')

    # Fetch matched and verified profiles that are not closed
    brides = MatrimonyProfile.objects.filter(gender='female').exclude(status='closed')
    grooms = MatrimonyProfile.objects.filter(gender='male').exclude(status='closed')
    return render(request, 'super_admin/sa-add-successful-marriage.html', {'brides': brides, 'grooms': grooms})


@login_required
@church_admin_required
def ca_matches(request):
    church = _get_user_church(request.user)
    if not church:
        messages.error(request, "You are not assigned to a church.")
        return redirect('ca_dashboard')
        
    matches = Match.objects.filter(profile_groom__church=church).order_by('-created_at')
    return render(request, 'church_admin/ca-matches.html', {'matches': matches, 'church': church})


# ══════════════════════════════════════════════
# NEW USER DASHBOARD VIEWS (Documents & Deletion Request)
# ══════════════════════════════════════════════

@login_required
@onboarding_required
@require_POST
def upload_identity_document(request):
    """Allow individual members to upload or replace identity documents from their dashboard."""
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return JsonResponse({'success': False, 'error': 'Unauthorized'}, status=403)

    profile = get_object_or_404(MatrimonyProfile, user=request.user)
    doc_type = request.POST.get('doc_type', '').strip()
    allowed_doc_keys = {
        'aadhaar', 'pancard', 'voter_id', 'passport',
        'age_proof', 'education', 'baptism_cert',
    }
    if doc_type not in allowed_doc_keys:
        return JsonResponse({'success': False, 'error': 'Invalid document type.'}, status=400)

    uploaded = request.FILES.get('document_file')
    if not uploaded:
        return JsonResponse({'success': False, 'error': 'Please select a file to upload.'}, status=400)

    if uploaded.content_type not in ALLOWED_DOC_TYPES:
        return JsonResponse({
            'success': False,
            'error': 'Invalid file format. Only JPG, PNG, WebP, GIF, and PDF files are allowed.'
        }, status=400)

    if uploaded.size > MAX_UPLOAD_SIZE_BYTES:
        return JsonResponse({
            'success': False,
            'error': f'File too large. Maximum allowed size is {MAX_UPLOAD_SIZE_MB}MB.'
        }, status=400)

    doc = Document.objects.filter(profile=profile, doc_type=doc_type).first()
    if doc:
        doc.file = uploaded
        doc.status = 'pending'
        doc.rejection_reason = ''
        doc.verified_by = None
        doc.verified_at = None
        doc.save()
        action_label = 're-uploaded'
    else:
        doc = Document.objects.create(
            profile=profile,
            doc_type=doc_type,
            file=uploaded,
            status='pending',
        )
        action_label = 'uploaded'

    ActivityLog.log(
        request,
        'upload_document',
        'Document',
        profile.cm_id,
        f"Member {profile.cm_id} ({profile.full_name}) {action_label} {doc.get_doc_type_display()}."
    )

    return JsonResponse({
        'success': True,
        'message': f'{doc.get_doc_type_display()} {action_label} successfully! It is now pending review.',
        'doc': {
            'id': doc.id,
            'doc_type': doc.doc_type,
            'label': doc.get_doc_type_display(),
            'url': doc.file.url,
            'status': doc.status,
            'status_display': doc.get_status_display(),
            'uploaded_at': doc.uploaded_at.strftime('%d %b %Y, %I:%M %p') if doc.uploaded_at else '',
        }
    })


@login_required
@onboarding_required
@require_POST
def request_profile_deletion(request):
    """Submit a profile deletion request for Super Admin review (members cannot self-delete)."""
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)

    profile = get_object_or_404(MatrimonyProfile, user=request.user)
    reason = request.POST.get('reason', '').strip()

    if not reason:
        messages.error(request, 'Please provide a reason for requesting profile deletion.')
        return redirect('user_profile')

    if len(reason) < 5:
        messages.error(request, 'Please provide a clear reason (at least 5 characters) for your deletion request.')
        return redirect('user_profile')

    existing = DeletionRequest.objects.filter(profile=profile, status='pending').first()
    if existing:
        messages.info(request, 'You already have a pending deletion request awaiting Super Admin review.')
        return redirect('user_profile')

    DeletionRequest.objects.create(
        profile=profile,
        profile_cm_id=profile.cm_id,
        profile_name=profile.full_name,
        profile_phone=profile.phone,
        profile_email=profile.email,
        reason=reason,
        status='pending',
    )

    ActivityLog.log(
        request,
        'deletion_requested',
        'DeletionRequest',
        profile.cm_id,
        f"Member {profile.cm_id} ({profile.full_name}) requested profile deletion. Reason: {reason[:120]}"
    )

    messages.success(
        request,
        'Your profile deletion request has been submitted and forwarded to the Super Admin for review.'
    )
    return redirect('user_profile')


# ══════════════════════════════════════════════
# SUPER ADMIN: PROFILE DELETION REQUESTS
# ══════════════════════════════════════════════

@super_admin_required
def sa_deletion_requests(request):
    """Super Admin reviews member profile deletion requests."""
    status_filter = request.GET.get('status', 'pending')
    search_query = request.GET.get('search', '').strip()

    requests_qs = DeletionRequest.objects.select_related('profile', 'reviewed_by').all()

    if status_filter in ['pending', 'approved', 'rejected']:
        requests_qs = requests_qs.filter(status=status_filter)

    if search_query:
        requests_qs = requests_qs.filter(
            Q(profile_name__icontains=search_query) |
            Q(profile_cm_id__icontains=search_query) |
            Q(profile_phone__icontains=search_query) |
            Q(reason__icontains=search_query)
        )

    paginator = Paginator(requests_qs, 15)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'requests': page_obj,
        'page_obj': page_obj,
        'status_filter': status_filter,
        'search_query': search_query,
        'pending_count': DeletionRequest.objects.filter(status='pending').count(),
        'approved_count': DeletionRequest.objects.filter(status='approved').count(),
        'rejected_count': DeletionRequest.objects.filter(status='rejected').count(),
        'total_count': DeletionRequest.objects.count(),
    }
    return render(request, 'super_admin/sa-deletion-requests.html', context)


@super_admin_required
@require_POST
def sa_approve_deletion(request, req_id):
    """Super Admin approves a deletion request and permanently deletes the member profile."""
    del_req = get_object_or_404(DeletionRequest, id=req_id)

    if del_req.status != 'pending':
        messages.warning(request, 'This deletion request has already been processed.')
        return redirect('sa_deletion_requests')

    admin_notes = request.POST.get('admin_notes', '').strip()
    profile = del_req.profile
    cm_id = del_req.profile_cm_id or (profile.cm_id if profile else 'Unknown')
    name = del_req.profile_name or (profile.full_name if profile else 'Unknown')

    # Update request snapshot and status BEFORE deleting profile
    del_req.profile_cm_id = cm_id
    del_req.profile_name = name
    if profile:
        del_req.profile_phone = del_req.profile_phone or profile.phone
        del_req.profile_email = del_req.profile_email or profile.email
    del_req.status = 'approved'
    del_req.admin_notes = admin_notes
    del_req.reviewed_by = request.user
    del_req.reviewed_at = timezone.now()
    del_req.profile = None
    del_req.save()

    if profile:
        if profile.user:
            profile.user.delete()
        else:
            profile.delete()

    ActivityLog.log(
        request,
        'approve_deletion',
        'MatrimonyProfile',
        cm_id,
        f"Super Admin approved deletion request and permanently deleted profile {cm_id} ({name})."
    )

    messages.success(
        request,
        f'Deletion request approved. Profile {name} ({cm_id}) has been permanently deleted.'
    )
    return redirect('sa_deletion_requests')


@super_admin_required
@require_POST
def sa_reject_deletion(request, req_id):
    """Super Admin rejects a deletion request, keeping the member profile active."""
    del_req = get_object_or_404(DeletionRequest, id=req_id)

    if del_req.status != 'pending':
        messages.warning(request, 'This deletion request has already been processed.')
        return redirect('sa_deletion_requests')

    admin_notes = request.POST.get('admin_notes', '').strip()
    del_req.status = 'rejected'
    del_req.admin_notes = admin_notes
    del_req.reviewed_by = request.user
    del_req.reviewed_at = timezone.now()
    del_req.save()

    ActivityLog.log(
        request,
        'reject_deletion',
        'DeletionRequest',
        del_req.profile_cm_id,
        f"Super Admin rejected deletion request for {del_req.profile_cm_id} ({del_req.profile_name})."
    )

    messages.success(
        request,
        f'Deletion request for {del_req.profile_name} ({del_req.profile_cm_id}) has been rejected.'
    )
    return redirect('sa_deletion_requests')

# ══════════════════════════════════════════════
# NEW USER ONBOARDING VIEWS
# ══════════════════════════════════════════════

@login_required
def account_verification(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
        
    profile = getattr(request.user, 'matrimony_profile', None)
    if not profile:
        return redirect('index')
        
    if profile.status == 'verified':
        return redirect('subscription_page')
        
    if profile.status == 'closed':
        from django.db.models import Q
        marriage = SuccessfulMarriage.objects.filter(Q(bride=profile) | Q(groom=profile)).first()
        if marriage:
            return render(request, 'user_success_celebration.html', {'profile': profile, 'marriage': marriage})
            
    return render(request, 'user_verification.html', {'profile': profile})


@login_required
def subscription_page(request):
    if getattr(request, 'role', get_user_role(request.user)) != 'user':
        return _redirect_by_role(request.user)
        
    profile = getattr(request.user, 'matrimony_profile', None)
    if not profile:
        return redirect('index')
        
    if profile.status != 'verified':
        return redirect('account_verification')
        
    subscription = profile.subscriptions.filter(is_active=True).first()
    # Allow users with existing subscriptions to view the upgrade page
        
    pending_subscription = profile.subscriptions.filter(payment_status='pending').first()
    
    if request.method == 'POST':
        plan = request.POST.get('plan')
        if not SubscriptionPlan.objects.filter(plan_code=plan).exists():
            plan = 'basic'
            
        if plan == 'basic':
            if pending_subscription:
                pending_subscription.plan = 'basic'
                pending_subscription.payment_status = 'verified'
                pending_subscription.is_active = True
                pending_subscription.save()
            else:
                Subscription.objects.create(
                    profile=profile,
                    plan='basic',
                    payment_status='verified',
                    is_active=True
                )
            messages.success(request, 'Free plan activated successfully.')
            return redirect('user_dashboard')
            
        payment_screenshot = request.FILES.get('payment_screenshot')
        
        if payment_screenshot:
            if pending_subscription:
                pending_subscription.plan = plan
                pending_subscription.payment_screenshot = payment_screenshot
                pending_subscription.save()
            else:
                Subscription.objects.create(
                    profile=profile,
                    plan=plan,
                    payment_screenshot=payment_screenshot,
                    payment_status='pending'
                )
            messages.success(request, 'Payment proof submitted successfully. Awaiting Super Admin approval.')
            return redirect('subscription_page')
        else:
            messages.error(request, 'Please provide a valid payment screenshot.')
            
    # Calculate amounts dynamically
    active_plans = SubscriptionPlan.objects.filter(is_active=True).order_by('sort_order')
    plan_amounts = {p.plan_code: float(p.price) for p in active_plans}
            
    return render(request, 'subscription_page.html', {
        'profile': profile,
        'pending_subscription': pending_subscription,
        'plans': active_plans,
        'plan_amounts': json.dumps(plan_amounts)
    })

# ══════════════════════════════════════════════
# SUPER ADMIN SUBSCRIPTION VIEWS
# ══════════════════════════════════════════════

@login_required
@super_admin_required
def sa_subscriptions(request):
    # Fetch all subscriptions, latest first
    subscriptions_list = Subscription.objects.all().order_by('-created_at')
    paginator = Paginator(subscriptions_list, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    return render(request, 'super_admin/subscriptions.html', {'subscriptions': page_obj, 'page_obj': page_obj})


@login_required
@super_admin_required
@require_POST
def sa_verify_payment(request, sub_id):
    subscription = get_object_or_404(Subscription, id=sub_id)
    action = request.POST.get('action')
    
    if action == 'approve':
        # Deactivate any existing active subscriptions for this profile
        Subscription.objects.filter(profile=subscription.profile, is_active=True).update(is_active=False)
        
        subscription.payment_status = 'verified'
        subscription.is_active = True
        subscription.verified_by = request.user
        subscription.save()
        ActivityLog.log(request, "verify_payment", "Subscription", subscription.id, f"Approved subscription for {subscription.profile.cm_id}")
        messages.success(request, f"Payment verified and subscription activated for {subscription.profile.cm_id}.")
    elif action == 'reject':
        subscription.payment_status = 'rejected'
        subscription.is_active = False
        subscription.verified_by = request.user
        subscription.save()
        ActivityLog.log(request, "reject_payment", "Subscription", subscription.id, f"Rejected subscription for {subscription.profile.cm_id}")
        messages.error(request, f"Payment rejected for {subscription.profile.cm_id}.")
        
    return redirect('sa_subscriptions')


@login_required
@super_admin_required
def sa_manage_plans(request):
    """View and edit subscription plans."""
    if request.method == 'POST':
        plan_id = request.POST.get('plan_id')
        plan = get_object_or_404(SubscriptionPlan, id=plan_id)
        
        plan.name = request.POST.get('name')
        plan.price = request.POST.get('price')
        plan.duration = request.POST.get('duration')
        plan.icon = request.POST.get('icon')
        plan.button_text = request.POST.get('button_text')
        plan.features = request.POST.get('features')
        plan.disabled_features = request.POST.get('disabled_features')
        plan.is_popular = request.POST.get('is_popular') == 'on'
        plan.is_active = request.POST.get('is_active') == 'on'
        
        # Handle sort order safely
        try:
            plan.sort_order = int(request.POST.get('sort_order', 0))
        except ValueError:
            pass
            
        plan.save()
        messages.success(request, f"Plan '{plan.name}' updated successfully.")
        return redirect('sa_manage_plans')
        
    plans = SubscriptionPlan.objects.all().order_by('sort_order')
    return render(request, 'super_admin/sa-manage-plans.html', {'plans': plans})
