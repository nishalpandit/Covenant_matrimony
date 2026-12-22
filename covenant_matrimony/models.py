import datetime
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone


# ──────────────────────────────────────────────
# ROLE CHOICES (stored on UserProfile)
# ──────────────────────────────────────────────
ROLE_CHOICES = [
    ('super_admin', 'Super Admin'),
    ('branch_admin', 'Branch Admin'),
    ('church_admin', 'Church Admin'),
    ('user', 'User'),
]


# ──────────────────────────────────────────────
# 1. BRANCH — Regional office (city/district)
# ──────────────────────────────────────────────
class Branch(models.Model):
    name = models.CharField(max_length=255)
    relationship_manager_name = models.CharField(max_length=255, blank=True, null=True)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    address = models.TextField(blank=True, null=True)
    phone = models.CharField(max_length=20, blank=True, null=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_branches'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} — {self.city}, {self.state}"

    class Meta:
        verbose_name_plural = "Branches"
        ordering = ['name']


# ──────────────────────────────────────────────
# 2. CHURCH — Linked to a branch
# ──────────────────────────────────────────────
class Church(models.Model):
    name = models.CharField(max_length=255)
    denomination = models.CharField(max_length=100, blank=True, null=True)
    pastor_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, blank=True, null=True)
    email = models.EmailField(blank=True, null=True)
    address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    member_count = models.PositiveIntegerField(default=0)
    branch = models.ForeignKey(
        Branch, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='churches'
    )
    is_approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='approved_churches'
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    pastor_photo = models.ImageField(
        upload_to='churches/pastor_photos/', blank=True, null=True
    )
    id_proof = models.FileField(
        upload_to='churches/id_proofs/', blank=True, null=True
    )
    # Church Admin login (one pastor = one user account)
    admin_user = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='managed_church'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({self.denomination or 'N/A'})"

    class Meta:
        verbose_name_plural = "Churches"
        ordering = ['name']


# ──────────────────────────────────────────────
# 3. STAFF PROFILE — Extends Django User for
#    Super Admin, Branch Admin, Church Admin
# ──────────────────────────────────────────────
class StaffProfile(models.Model):
    """
    Extends the Django User model with role and assignment info.
    Used for admin/staff users (NOT regular matrimony users).
    """
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='staff_profile')
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='user')
    phone = models.CharField(max_length=20, blank=True, null=True)
    branch = models.ForeignKey(
        Branch, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='staff_members',
        help_text="Branch this admin is assigned to (for branch_admin role)"
    )
    church = models.ForeignKey(
        Church, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='staff_members',
        help_text="Church this admin manages (for church_admin role)"
    )
    avatar = models.ImageField(
        upload_to='staff/avatars/', blank=True, null=True,
        help_text="Profile picture for the admin dashboard"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.get_role_display()})"

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# 4. USER PROFILE — Matrimony member profile
# ──────────────────────────────────────────────
USER_TYPE_CHOICES = [
    ('church_member', 'Church Member'),
    ('online_user', 'Online User'),
    ('branch_member', 'Branch Admin Added'),
]

PROFILE_STATUS_CHOICES = [
    ('lead', 'Lead'),
    ('pending', 'Pending Review'),
    ('docs_review', 'Documents Under Review'),
    ('docs_verified', 'Documents Verified'),
    ('pastor_verified', 'Pastor Verified (Fast-Track)'),
    ('church_review', 'Church Review Pending'),
    ('verified', 'Fully Verified'),
    ('matched', 'Matched'),
    ('closed', 'Closed (Married)'),
    ('rejected', 'Rejected'),
    ('suspended', 'Suspended'),
]

GENDER_CHOICES = [
    ('male', 'Male'),
    ('female', 'Female'),
]

MARITAL_STATUS_CHOICES = [
    ('never_married', 'Never Married'),
    ('divorced', 'Divorced'),
    ('widowed', 'Widowed'),
]

FOOD_CHOICES = [
    ('vegetarian', 'Vegetarian'),
    ('non_vegetarian', 'Non-Vegetarian'),
    ('eggetarian', 'Eggetarian'),
]

EMPLOYMENT_STATUS_CHOICES = [
    ('employed', 'Employed'),
    ('self_employed', 'Self-Employed'),
    ('business', 'Business'),
    ('government', 'Government Job'),
    ('unemployed', 'Unemployed'),
    ('student', 'Student'),
    ('homemaker', 'Homemaker'),
]

PREF_MARITAL_STATUS_CHOICES = [
    ('any', 'Any / No Preference'),
    ('never_married', 'Never Married'),
    ('divorced', 'Divorced'),
    ('widowed', 'Widowed'),
]

PREF_EMPLOYMENT_STATUS_CHOICES = [
    ('any', 'Any / No Preference'),
    ('employed', 'Employed'),
    ('self_employed', 'Self-Employed'),
    ('business', 'Business'),
    ('government', 'Government Job'),
]

FAMILY_VALUES_CHOICES = [
    ('Traditional', 'Traditional'),
    ('Moderate', 'Moderate'),
    ('Liberal', 'Liberal'),
]

def profile_photo_path(instance, filename):
    """Upload photos to media/profiles/CM-XXXX-XXXXX/photos/"""
    return f"profiles/{instance.cm_id}/photos/{filename}"


class MatrimonyProfile(models.Model):
    """Full matrimony profile for a registered user."""

    # — Identity & Auth
    user = models.OneToOneField(
        User, on_delete=models.CASCADE, null=True, blank=True,
        related_name='matrimony_profile'
    )
    cm_id = models.CharField(
        max_length=20, unique=True, editable=False,
        help_text="Auto-generated: CM-2025-00001"
    )

    # — Personal Details
    full_name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, unique=True)
    email = models.EmailField(blank=True, null=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES)
    marital_status = models.CharField(
        max_length=20, choices=MARITAL_STATUS_CHOICES, default='never_married'
    )
    height = models.CharField(max_length=20, blank=True, null=True)
    weight = models.CharField(max_length=20, blank=True, null=True)
    complexion = models.CharField(max_length=50, blank=True, null=True)
    profile_photo = models.ImageField(
        upload_to=profile_photo_path, blank=True, null=True
    )
    is_photo_blurred = models.BooleanField(
        default=False,
        help_text="If True, member's profile photo is blurred to other users"
    )
    profile_for = models.CharField(
        max_length=20, default='myself',
        choices=[
            ('myself', 'Myself'), ('brother', 'Brother'), ('sister', 'Sister'),
            ('nephew', 'Nephew'), ('niece', 'Niece'), ('friend', 'Friend'),
            ('daughter', 'Daughter'), ('son', 'Son'), ('relative', 'Relative'),
        ]
    )
    current_address = models.TextField(blank=True, null=True)
    permanent_address = models.TextField(blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, null=True)
    state = models.CharField(max_length=100, blank=True, null=True)
    physical_disability = models.CharField(max_length=255, blank=True, null=True)
    hobbies_interests = models.TextField(blank=True, null=True)
    family_values = models.CharField(
        max_length=50, choices=FAMILY_VALUES_CHOICES, blank=True, null=True
    )

    # — Spiritual Details
    denomination = models.CharField(max_length=100, blank=True, null=True)
    church_name = models.CharField(max_length=255, blank=True, null=True)
    church = models.ForeignKey(
        Church, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='profiles'
    )
    is_baptized = models.BooleanField(default=False)
    mother_tongue = models.CharField(max_length=50, blank=True, null=True)
    nationality = models.CharField(max_length=50, default='Indian')
    languages_known = models.CharField(max_length=255, blank=True, null=True)

    salvation_experience = models.TextField(blank=True, null=True)
    church_name_address = models.TextField(blank=True, null=True)
    pastor_details = models.TextField(blank=True, null=True)
    church_membership_status = models.CharField(max_length=50, blank=True, null=True)
    church_attendance_frequency = models.CharField(max_length=50, blank=True, null=True)
    ministry_involvement = models.TextField(blank=True, null=True)
    willing_premarital_training = models.CharField(max_length=10, default='Yes')

    # — Family Details
    father_name = models.CharField(max_length=255, blank=True, null=True)
    father_occupation = models.CharField(max_length=255, blank=True, null=True)
    mother_name = models.CharField(max_length=255, blank=True, null=True)
    mother_occupation = models.CharField(max_length=255, blank=True, null=True)
    has_siblings = models.BooleanField(default=False)
    sibling_details = models.TextField(blank=True, null=True)
    family_background = models.TextField(blank=True, null=True)
    native_place = models.CharField(max_length=255, blank=True, null=True)
    family_current_address = models.TextField(blank=True, null=True)

    # — Education & Career
    education = models.CharField(max_length=255, blank=True, null=True)
    additional_qualifications = models.TextField(blank=True, null=True)
    willingness_to_relocate = models.CharField(max_length=50, blank=True, null=True)
    profession = models.CharField(max_length=255, blank=True, null=True)
    job_title = models.CharField(max_length=255, blank=True, null=True)
    company = models.CharField(max_length=255, blank=True, null=True)
    monthly_income = models.CharField(max_length=50, blank=True, null=True)
    work_location = models.CharField(max_length=255, blank=True, null=True)
    food_preference = models.CharField(
        max_length=20, choices=FOOD_CHOICES, default='non_vegetarian'
    )
    employment_status = models.CharField(
        max_length=20, choices=EMPLOYMENT_STATUS_CHOICES,
        blank=True, null=True,
        help_text="User's own employment status"
    )

    # — Preferences
    about_me = models.TextField(blank=True, null=True)
    partner_preferences = models.TextField(blank=True, null=True)  # kept for shortlist JSON storage
    referred_by_pastor = models.BooleanField(default=False)

    # — Structured Partner Preferences (used for match filtering)
    pref_age_min = models.PositiveIntegerField(
        null=True, blank=True, default=18,
        help_text="Minimum preferred partner age"
    )
    pref_age_max = models.PositiveIntegerField(
        null=True, blank=True, default=40,
        help_text="Maximum preferred partner age"
    )
    pref_height_min = models.CharField(
        max_length=10, blank=True, null=True, default="4'0\"",
        help_text="Minimum preferred height (e.g. 5'0\")"
    )
    pref_height_max = models.CharField(
        max_length=10, blank=True, null=True, default="7'0\"",
        help_text="Maximum preferred height (e.g. 6'2\")"
    )
    pref_marital_status = models.CharField(
        max_length=20, choices=PREF_MARITAL_STATUS_CHOICES,
        default='any', blank=True,
        help_text="Preferred partner marital status"
    )
    pref_employment_status = models.CharField(
        max_length=20, choices=PREF_EMPLOYMENT_STATUS_CHOICES,
        default='any', blank=True,
        help_text="Preferred partner employment status"
    )
    pref_state = models.CharField(
        max_length=100, blank=True, null=True,
        help_text="Preferred partner state"
    )
    pref_city = models.CharField(
        max_length=100, blank=True, null=True,
        help_text="Preferred partner city"
    )
    pref_denomination = models.CharField(
        max_length=100, blank=True, null=True,
        help_text="Preferred partner denomination"
    )
    pref_mother_tongue = models.CharField(
        max_length=100, blank=True, null=True,
        help_text="Preferred partner mother tongue"
    )

    # — Assignment & Status
    branch = models.ForeignKey(
        Branch, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='profiles'
    )   
    status = models.CharField(
        max_length=20, choices=PROFILE_STATUS_CHOICES, default='pending'
    )
    user_type = models.CharField(
        max_length=20, choices=USER_TYPE_CHOICES, default='online_user'
    )

    # — Internal Admin Notes
    internal_notes = models.TextField(
        blank=True, null=True,
        help_text="Super Admin internal notes for this profile"
    )

    # — Timestamps

    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        """Auto-generate CM-ID on first save with concurrency protection."""
        if not self.cm_id:
            from django.db import transaction
            year = timezone.now().year
            
            with transaction.atomic():
                last_profile = MatrimonyProfile.objects.filter(
                    cm_id__startswith=f"CM-{year}-"
                ).select_for_update().order_by('-cm_id').first()

                if last_profile:
                    last_num = int(last_profile.cm_id.split('-')[-1])
                    new_num = last_num + 1
                else:
                    new_num = 1

                self.cm_id = f"CM-{year}-{new_num:05d}"
                super().save(*args, **kwargs)
        else:
            super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.cm_id} — {self.full_name}"

    @property
    def age(self):
        if self.date_of_birth:
            today = datetime.date.today()
            return today.year - self.date_of_birth.year - (
                (today.month, today.day) < (self.date_of_birth.month, self.date_of_birth.day)
            )
        return None

    @property
    def branch_city(self):
        return self.branch.city if self.branch and self.branch.city else ''

    @property
    def branch_state(self):
        return self.branch.state if self.branch and self.branch.state else ''

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# 5. DOCUMENT — Uploaded verification documents
# ──────────────────────────────────────────────
DOC_TYPE_CHOICES = [
    ('aadhaar', 'Aadhaar Card'),
    ('pancard', 'PAN Card / Driving License'),
    ('voter_id', 'Voter ID'),
    ('passport', 'Passport (Nationality)'),
    ('age_proof', 'Age Proof'),
    ('education', 'Education Certificate'),
    ('baptism_cert', 'Baptism Certificate'),
    ('pastor_letter', 'Pastor Recommendation Letter'),
    ('photo', 'Profile Photo'),
    ('payment', 'Payment Screenshot'),
    ('other', 'Other'),
]

DOC_STATUS_CHOICES = [
    ('pending', 'Pending'),
    ('approved', 'Approved'),
    ('rejected', 'Rejected'),
    ('reupload', 'Re-upload Requested'),
]


def document_upload_path(instance, filename):
    return f"profiles/{instance.profile.cm_id}/documents/{filename}"


class Document(models.Model):
    profile = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='documents'
    )
    doc_type = models.CharField(max_length=20, choices=DOC_TYPE_CHOICES)
    file = models.FileField(upload_to=document_upload_path)
    status = models.CharField(
        max_length=20, choices=DOC_STATUS_CHOICES, default='pending'
    )
    verified_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='verified_documents'
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True, null=True)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.profile.cm_id} — {self.get_doc_type_display()}"

    class Meta:
        ordering = ['-uploaded_at']


# ──────────────────────────────────────────────
# 6. VERIFICATION — Tracks the review process
# ──────────────────────────────────────────────
VERIFICATION_STATUS_CHOICES = [
    ('pending', 'Pending'),
    ('approved', 'Approved'),
    ('rejected', 'Rejected'),
    ('needs_info', 'Needs More Information'),
]


class Verification(models.Model):
    profile = models.OneToOneField(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='verification'
    )

    # Branch Admin review (documents)
    branch_admin = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='branch_verifications'
    )
    doc_status = models.CharField(
        max_length=20, choices=VERIFICATION_STATUS_CHOICES, default='pending'
    )
    doc_reviewed_at = models.DateTimeField(null=True, blank=True)
    doc_notes = models.TextField(blank=True, null=True)

    # Church Admin review (spiritual)
    church_admin = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='church_verifications'
    )
    spiritual_status = models.CharField(
        max_length=20, choices=VERIFICATION_STATUS_CHOICES, default='pending'
    )
    baptism_confirmed = models.BooleanField(default=False)
    membership_confirmed = models.BooleanField(default=False)
    character_confirmed = models.BooleanField(default=False)
    pastor_recommendation = models.TextField(blank=True, null=True)
    spiritual_reviewed_at = models.DateTimeField(null=True, blank=True)

    # Rejection (if applicable)
    rejection_reason = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Verification: {self.profile.cm_id}"


# ──────────────────────────────────────────────
# 7. MATCH — Proposed matches between profiles
# ──────────────────────────────────────────────
MATCH_STATUS_CHOICES = [
    ('proposed', 'Proposed'),
    ('interest_sent', 'Interest Sent'),
    ('accepted', 'Accepted'),
    ('rejected', 'Rejected'),
    ('confirmed', 'Confirmed (Marriage Fixed)'),
    ('closed', 'Closed (Married)'),
]


class Match(models.Model):
    profile_bride = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='matches_as_bride'
    )
    profile_groom = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='matches_as_groom'
    )
    proposed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='proposed_matches',
        help_text="Branch Admin who proposed this match"
    )
    status = models.CharField(
        max_length=20, choices=MATCH_STATUS_CHOICES, default='proposed'
    )
    bride_accepted = models.BooleanField(default=False)
    groom_accepted = models.BooleanField(default=False)
    compatibility_score = models.PositiveIntegerField(
        null=True, blank=True,
        help_text="Auto-calculated compatibility percentage"
    )
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def save(self, *args, **kwargs):
        if self.bride_accepted and self.groom_accepted:
            self.status = 'accepted'
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.profile_groom.cm_id} ↔ {self.profile_bride.cm_id} ({self.get_status_display()})"

    class Meta:
        verbose_name_plural = "Matches"
        ordering = ['-created_at']
        unique_together = ['profile_bride', 'profile_groom']


# ──────────────────────────────────────────────
# 7.4 NOTIFICATIONS — Track user alerts
# ──────────────────────────────────────────────
class Notification(models.Model):
    profile = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='notifications'
    )
    notification_type = models.CharField(
        max_length=20, 
        choices=[('accept', 'Match Accepted'), ('interest', 'Interest Received/Suggested')],
        default='interest'
    )
    text = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    
    # For suggestion notifications, optionally tie it to a target profile ID so we don't duplicate
    target_profile_id = models.IntegerField(null=True, blank=True)

    def __str__(self):
        return f"Notification for {self.profile.cm_id}: {self.text[:30]}"

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# 7.5 SUCCESSFUL MARRIAGE — Track finalized marriages
# ──────────────────────────────────────────────
class SuccessfulMarriage(models.Model):
    bride = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='successful_as_bride'
    )
    groom = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='successful_as_groom'
    )
    marriage_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True, null=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='recorded_successful_marriages'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.groom.full_name} & {self.bride.full_name} ({self.marriage_date})"

    class Meta:
        ordering = ['-marriage_date', '-created_at']


# ──────────────────────────────────────────────
# 8. MEETING — Scheduled meetings for matches
# ──────────────────────────────────────────────
MEETING_STATUS_CHOICES = [
    ('scheduled', 'Scheduled'),
    ('completed', 'Completed'),
    ('cancelled', 'Cancelled'),
]


class Meeting(models.Model):
    match = models.ForeignKey(
        Match, on_delete=models.CASCADE, related_name='meetings'
    )
    date = models.DateField()
    time = models.TimeField()
    location = models.CharField(max_length=500)
    location_type = models.CharField(
        max_length=20, default='church',
        choices=[
            ('church', 'Church'), ('branch_office', 'Branch Office'),
            ('other', 'Other'),
        ]
    )
    assigned_pastor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='assigned_meetings',
        help_text="Pastor assigned to oversee this meeting"
    )
    status = models.CharField(
        max_length=20, choices=MEETING_STATUS_CHOICES, default='scheduled'
    )
    notes = models.TextField(blank=True, null=True)
    feedback = models.TextField(
        blank=True, null=True,
        help_text="Feedback after the meeting is completed"
    )
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='created_meetings'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Meeting: {self.match} on {self.date}"

    class Meta:
        ordering = ['-date', '-time']


# ──────────────────────────────────────────────
# 9. ACTIVITY LOG — Super Admin audit trail
# ──────────────────────────────────────────────
class ActivityLog(models.Model):
    actor = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='activity_logs'
    )
    action = models.CharField(
        max_length=50,
        help_text="e.g. approved_profile, rejected_match, created_meeting"
    )
    target_type = models.CharField(
        max_length=50,
        help_text="Model name: MatrimonyProfile, Match, Church, etc."
    )
    target_id = models.CharField(
        max_length=50, blank=True, null=True,
        help_text="ID or CM-ID of the affected object"
    )
    description = models.TextField(
        blank=True, null=True,
        help_text="Human-readable description of the action"
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"[{self.timestamp:%Y-%m-%d %H:%M}] {self.actor} → {self.action}"

    class Meta:
        ordering = ['-timestamp']

    @classmethod
    def log(cls, request, action, target_type, target_id=None, description=None):
        """Helper method to create a log entry."""
        ip = request.META.get('HTTP_X_FORWARDED_FOR', '').split(',')[0].strip()
        if not ip:
            ip = request.META.get('REMOTE_ADDR')

        return cls.objects.create(
            actor=request.user if request.user.is_authenticated else None,
            action=action,
            target_type=target_type,
            target_id=str(target_id) if target_id else None,
            description=description,
            ip_address=ip,
        )


# ──────────────────────────────────────────────
# 10. CHURCH MEMBER — Pastor-added profiles
# ──────────────────────────────────────────────
class ChurchMember(models.Model):
    """Tracks members added directly by a Church Admin (fast-track)."""
    church = models.ForeignKey(
        Church, on_delete=models.CASCADE, related_name='added_members'
    )
    added_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='added_church_members'
    )
    profile = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='church_membership'
    )
    pastor_note = models.TextField(
        blank=True, null=True,
        help_text="Pastor's personal note about this member"
    )
    is_fast_tracked = models.BooleanField(
        default=True,
        help_text="If True, skips church verification step"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.profile.full_name} @ {self.church.name}"

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# 11. SUBSCRIPTION — Payment & plan tracking
# ──────────────────────────────────────────────
PAYMENT_STATUS_CHOICES = [
    ('pending', 'Pending Verification'),
    ('verified', 'Verified'),
    ('rejected', 'Rejected'),
]


def payment_screenshot_path(instance, filename):
    return f"profiles/{instance.profile.cm_id}/payments/{filename}"


class Subscription(models.Model):
    profile = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='subscriptions'
    )
    plan = models.CharField(max_length=20, default='basic')
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    payment_screenshot = models.FileField(
        upload_to=payment_screenshot_path, blank=True, null=True
    )
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    payment_status = models.CharField(
        max_length=20, choices=PAYMENT_STATUS_CHOICES, default='pending'
    )
    verified_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='verified_payments'
    )
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    is_active = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def get_plan_display(self):
        try:
            plan_obj = SubscriptionPlan.objects.get(plan_code=self.plan)
            return plan_obj.name
        except SubscriptionPlan.DoesNotExist:
            return self.plan.capitalize()

    def __str__(self):
        return f"{self.profile.cm_id} — {self.get_plan_display()}"

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# 12. PRAYER REQUEST
# ──────────────────────────────────────────────
class PrayerRequest(models.Model):
    profile = models.ForeignKey(
        MatrimonyProfile, on_delete=models.CASCADE, related_name='prayer_requests'
    )
    branch = models.ForeignKey(
        Branch, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='prayer_requests'
    )
    request_text = models.TextField()
    prayer_notes = models.TextField(
        blank=True, null=True,
        help_text="Admin's prayer notes and follow-up"
    )
    is_answered = models.BooleanField(default=False)
    answered_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        status = "✅ Answered" if self.is_answered else "🙏 Active"
        return f"{status} — {self.profile.full_name}"

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# 13. REGISTER LEAD — Landing page quick form
#     (Updated from original — added source tracking)
# ──────────────────────────────────────────────
LEAD_SOURCE_CHOICES = [
    ('website', 'Website'),
    ('pastor_referral', 'Pastor Referral'),
    ('whatsapp', 'WhatsApp'),
    ('facebook', 'Facebook'),
    ('instagram', 'Instagram'),
    ('friend', 'Friend/Family'),
    ('other', 'Other'),
]

LEAD_STATUS_CHOICES = [
    ('new', 'New'),
    ('contacted', 'Contacted'),
    ('converted', 'Converted to Profile'),
    ('not_interested', 'Not Interested'),
]


class RegisterLead(models.Model):
    name = models.CharField(max_length=255)
    phone = models.CharField(max_length=20, primary_key=True)
    source = models.CharField(
        max_length=20, choices=LEAD_SOURCE_CHOICES, default='website'
    )
    profile_for = models.CharField(max_length=50, blank=True, null=True)
    lead_status = models.CharField(
        max_length=20, choices=LEAD_STATUS_CHOICES, default='new'
    )
    converted_profile = models.ForeignKey(
        MatrimonyProfile, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='lead',
        help_text="Profile created from this lead (if converted)"
    )
    notes = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} — {self.phone}"

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# 14. CONTACT MESSAGE
# ──────────────────────────────────────────────
class ContactMessage(models.Model):
    name = models.CharField(max_length=255)
    email = models.EmailField()
    phone = models.CharField(max_length=20, blank=True, null=True)
    subject = models.CharField(max_length=255)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} - {self.subject}"

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# 15. PASSWORD RESET OTP — Forgot password flow
# ──────────────────────────────────────────────
class PasswordResetOTP(models.Model):
    """Stores OTPs for the forgot-password email verification flow."""
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name='password_otps'
    )
    otp = models.CharField(max_length=6)
    email = models.EmailField()
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    is_used = models.BooleanField(default=False)

    def is_expired(self):
        return timezone.now() > self.expires_at

    def __str__(self):
        status = "Used" if self.is_used else ("Expired" if self.is_expired() else "Active")
        return f"OTP for {self.user.username} — {status}"

    class Meta:
        ordering = ['-created_at']


# ──────────────────────────────────────────────
# SUBSCRIPTION PLAN — Editable plan configuration
# ──────────────────────────────────────────────
class SubscriptionPlan(models.Model):
    plan_code = models.CharField(max_length=30, unique=True, help_text="Internal key e.g. basic, silver, premium, diamond")
    name = models.CharField(max_length=100, help_text="Display name e.g. Gold Plan")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0, help_text="Price in ₹ (0 for free)")
    duration = models.CharField(max_length=50, blank=True, default='', help_text="e.g. '3 Months', 'Lifetime', 'Free'")
    icon = models.CharField(max_length=80, default='fas fa-star', help_text="FontAwesome class e.g. fas fa-crown")
    button_text = models.CharField(max_length=60, default='Select Plan', help_text="CTA button label")
    features = models.TextField(blank=True, default='', help_text="Pipe-separated enabled features e.g. 'View 50 Profiles|Express Interest'")
    disabled_features = models.TextField(blank=True, default='', help_text="Pipe-separated disabled features (shown with ✗)")
    is_popular = models.BooleanField(default=False, help_text="Show 'Most Popular' tag")
    is_active = models.BooleanField(default=True, help_text="Whether plan is visible to users")
    sort_order = models.IntegerField(default=0, help_text="Display order (lower = first)")

    def get_features_list(self):
        """Return enabled features as a list."""
        return [f.strip() for f in self.features.split('|') if f.strip()] if self.features else []

    def get_disabled_features_list(self):
        """Return disabled features as a list."""
        return [f.strip() for f in self.disabled_features.split('|') if f.strip()] if self.disabled_features else []

    def __str__(self):
        return f"{self.name} (₹{self.price})"

    class Meta:
        ordering = ['sort_order', 'price']


# ──────────────────────────────────────────────
# 16. DELETION REQUEST — Member requests Super Admin
#     to permanently delete their profile
# ──────────────────────────────────────────────
DELETION_REQUEST_STATUS_CHOICES = [
    ('pending', 'Pending Review'),
    ('approved', 'Approved (Deleted)'),
    ('rejected', 'Rejected'),
]


class DeletionRequest(models.Model):
    profile = models.ForeignKey(
        MatrimonyProfile, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='deletion_requests'
    )
    # Snapshot fields preserved even after the profile is permanently deleted
    profile_cm_id = models.CharField(max_length=20, blank=True, default='')
    profile_name = models.CharField(max_length=255, blank=True, default='')
    profile_phone = models.CharField(max_length=20, blank=True, default='')
    profile_email = models.EmailField(blank=True, null=True)
    reason = models.TextField(help_text="Member's reason for requesting profile deletion")
    status = models.CharField(
        max_length=20, choices=DELETION_REQUEST_STATUS_CHOICES, default='pending'
    )
    admin_notes = models.TextField(
        blank=True, null=True, help_text="Super Admin review notes"
    )
    reviewed_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='reviewed_deletion_requests'
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.profile_cm_id or 'Deleted'} — {self.profile_name} ({self.get_status_display()})"

    class Meta:
        ordering = ['-created_at']
