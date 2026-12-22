from django.contrib import admin
from .models import (
    Branch, Church, StaffProfile, MatrimonyProfile, Document,
    Verification, Match, Meeting, ActivityLog, ChurchMember,
    Subscription, PrayerRequest, RegisterLead,
    SuccessfulMarriage, ContactMessage, PasswordResetOTP, DeletionRequest,
)


# ──────────────────────────────────────────────
# INLINE MODELS
# ──────────────────────────────────────────────
class DocumentInline(admin.TabularInline):
    model = Document
    extra = 0
    readonly_fields = ('uploaded_at',)


class VerificationInline(admin.StackedInline):
    model = Verification
    extra = 0


# ──────────────────────────────────────────────
# BRANCH
# ──────────────────────────────────────────────
@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'state', 'is_active', 'created_at')
    list_filter = ('state', 'is_active')
    search_fields = ('name', 'city', 'state')


# ──────────────────────────────────────────────
# CHURCH
# ──────────────────────────────────────────────
@admin.register(Church)
class ChurchAdmin(admin.ModelAdmin):
    list_display = ('name', 'denomination', 'pastor_name', 'branch', 'is_approved')
    list_filter = ('is_approved', 'denomination', 'branch')
    search_fields = ('name', 'pastor_name', 'city')


# ──────────────────────────────────────────────
# STAFF PROFILE
# ──────────────────────────────────────────────
@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'branch', 'church', 'created_at')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name')


# ──────────────────────────────────────────────
# MATRIMONY PROFILE
# ──────────────────────────────────────────────
@admin.register(MatrimonyProfile)
class MatrimonyProfileAdmin(admin.ModelAdmin):
    list_display = ('cm_id', 'full_name', 'gender', 'denomination', 'user_type', 'status', 'branch', 'created_at')
    list_filter = ('status', 'user_type', 'gender', 'branch', 'denomination')
    search_fields = ('cm_id', 'full_name', 'phone', 'email')
    readonly_fields = ('cm_id', 'created_at', 'updated_at')
    inlines = [DocumentInline, VerificationInline]

    fieldsets = (
        ('Identity', {
            'fields': ('user', 'cm_id', 'full_name', 'phone', 'email', 'profile_photo', 'profile_for')
        }),
        ('Personal', {
            'fields': ('date_of_birth', 'gender', 'marital_status', 'height', 'weight', 'complexion')
        }),
        ('Spiritual', {
            'fields': ('denomination', 'church_name', 'church', 'is_baptized',
                       'mother_tongue', 'nationality', 'languages_known')
        }),
        ('Family', {
            'fields': ('father_name', 'father_occupation', 'mother_name',
                       'mother_occupation', 'has_siblings', 'sibling_details')
        }),
        ('Career', {
            'fields': ('education', 'profession', 'job_title', 'company',
                       'monthly_income', 'work_location', 'food_preference')
        }),
        ('Preferences', {
            'fields': ('about_me', 'partner_preferences', 'referred_by_pastor')
        }),
        ('Assignment', {
            'fields': ('branch', 'status', 'user_type')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


# ──────────────────────────────────────────────
# DOCUMENT
# ──────────────────────────────────────────────
@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ('profile', 'doc_type', 'status', 'verified_by', 'uploaded_at')
    list_filter = ('doc_type', 'status')
    search_fields = ('profile__cm_id', 'profile__full_name')


# ──────────────────────────────────────────────
# VERIFICATION
# ──────────────────────────────────────────────
@admin.register(Verification)
class VerificationAdmin(admin.ModelAdmin):
    list_display = ('profile', 'doc_status', 'spiritual_status', 'created_at')
    list_filter = ('doc_status', 'spiritual_status')
    search_fields = ('profile__cm_id', 'profile__full_name')


# ──────────────────────────────────────────────
# MATCH
# ──────────────────────────────────────────────
@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = ('profile_groom', 'profile_bride', 'status', 'proposed_by', 'created_at')
    list_filter = ('status',)
    search_fields = ('profile_groom__cm_id', 'profile_bride__cm_id',
                     'profile_groom__full_name', 'profile_bride__full_name')


# ──────────────────────────────────────────────
# MEETING
# ──────────────────────────────────────────────
@admin.register(Meeting)
class MeetingAdmin(admin.ModelAdmin):
    list_display = ('match', 'date', 'time', 'location_type', 'status', 'assigned_pastor')
    list_filter = ('status', 'location_type')
    search_fields = ('location',)


# ──────────────────────────────────────────────
# ACTIVITY LOG
# ──────────────────────────────────────────────
@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'actor', 'action', 'target_type', 'target_id')
    list_filter = ('action', 'target_type')
    search_fields = ('actor__username', 'description', 'target_id')
    readonly_fields = ('actor', 'action', 'target_type', 'target_id',
                       'description', 'ip_address', 'timestamp')

    def has_add_permission(self, request):
        return False  # Logs are created programmatically only

    def has_change_permission(self, request, obj=None):
        return False  # Logs should never be edited


# ──────────────────────────────────────────────
# CHURCH MEMBER
# ──────────────────────────────────────────────
@admin.register(ChurchMember)
class ChurchMemberAdmin(admin.ModelAdmin):
    list_display = ('profile', 'church', 'added_by', 'is_fast_tracked', 'created_at')
    list_filter = ('church', 'is_fast_tracked')
    search_fields = ('profile__full_name', 'church__name')


# ──────────────────────────────────────────────
# SUBSCRIPTION
# ──────────────────────────────────────────────
@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('profile', 'plan', 'amount', 'payment_status', 'is_active', 'start_date', 'end_date')
    list_filter = ('plan', 'payment_status', 'is_active')
    search_fields = ('profile__cm_id', 'profile__full_name', 'transaction_id')


# ──────────────────────────────────────────────
# PRAYER REQUEST
# ──────────────────────────────────────────────
@admin.register(PrayerRequest)
class PrayerRequestAdmin(admin.ModelAdmin):
    list_display = ('profile', 'branch', 'is_answered', 'created_at')
    list_filter = ('is_answered', 'branch')
    search_fields = ('profile__full_name', 'request_text')


# ──────────────────────────────────────────────
# REGISTER LEAD
# ──────────────────────────────────────────────
@admin.register(RegisterLead)
class RegisterLeadAdmin(admin.ModelAdmin):
    list_display = ('name', 'phone', 'source', 'lead_status', 'created_at')
    list_filter = ('source', 'lead_status')
    search_fields = ('name', 'phone')


# ──────────────────────────────────────────────
# SUCCESSFUL MARRIAGE
# ──────────────────────────────────────────────
@admin.register(SuccessfulMarriage)
class SuccessfulMarriageAdmin(admin.ModelAdmin):
    list_display = ('groom', 'bride', 'marriage_date', 'created_by', 'created_at')
    list_filter = ('marriage_date',)
    search_fields = ('groom__full_name', 'bride__full_name', 'groom__cm_id', 'bride__cm_id')


# ──────────────────────────────────────────────
# CONTACT MESSAGE
# ──────────────────────────────────────────────
@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ('name', 'email', 'subject', 'is_read', 'created_at')
    list_filter = ('is_read',)
    search_fields = ('name', 'email', 'subject', 'message')


# ──────────────────────────────────────────────
# PASSWORD RESET OTP
# ──────────────────────────────────────────────
@admin.register(PasswordResetOTP)
class PasswordResetOTPAdmin(admin.ModelAdmin):
    list_display = ('user', 'email', 'otp', 'is_used', 'created_at', 'expires_at')
    list_filter = ('is_used',)
    search_fields = ('user__username', 'email')
    readonly_fields = ('user', 'otp', 'email', 'created_at', 'expires_at')


# ──────────────────────────────────────────────
# DELETION REQUEST
# ──────────────────────────────────────────────
@admin.register(DeletionRequest)
class DeletionRequestAdmin(admin.ModelAdmin):
    list_display = ('profile_cm_id', 'profile_name', 'status', 'reviewed_by', 'created_at', 'reviewed_at')
    list_filter = ('status',)
    search_fields = ('profile_cm_id', 'profile_name', 'profile_phone', 'profile_email', 'reason')
    readonly_fields = ('profile_cm_id', 'profile_name', 'profile_phone', 'profile_email', 'created_at', 'updated_at')

