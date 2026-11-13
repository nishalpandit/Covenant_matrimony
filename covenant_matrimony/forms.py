from django import forms
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from .models import MatrimonyProfile


class LoginForm(forms.Form):
    """Form for all login types (User, Church, Branch)."""
    username = forms.CharField(
        max_length=255,
        required=True,
        error_messages={'required': 'Username is required.'}
    )
    password = forms.CharField(
        widget=forms.PasswordInput,
        required=True,
        error_messages={'required': 'Password is required.'}
    )
    role_tab = forms.CharField(
        max_length=10,
        required=False,
        initial='user'
    )
    next = forms.CharField(
        max_length=500,
        required=False
    )

    def clean_username(self):
        username = self.cleaned_data['username'].strip()
        if not username:
            raise ValidationError('Username cannot be empty.')
        return username

    def clean_role_tab(self):
        role_tab = self.cleaned_data.get('role_tab', 'user')
        if role_tab not in ('user', 'church', 'branch'):
            return 'user'
        return role_tab 


class UserRegistrationForm(forms.Form):
    """
    Form for user registration (multi-step).
    Validates all fields submitted from the 6-step registration wizard.
    """
    # ── Step 1: Personal Details ──
    profile_for = forms.ChoiceField(
        choices=[
            ('myself', 'Myself'), ('daughter', 'Daughter'), ('son', 'Son'),
            ('sister', 'Sister'), ('brother', 'Brother'), ('nephew', 'Nephew'),
            ('niece', 'Niece'), ('relative', 'Relative'), ('friend', 'Friend'),
        ],
        initial='myself'
    )
    full_name = forms.CharField(
        max_length=255,
        required=True,
        error_messages={'required': 'Full name is required.'}
    )
    phone = forms.CharField(
        max_length=20,
        required=True,
        error_messages={'required': 'Phone number is required.'}
    )
    email = forms.EmailField(
        required=True,
        error_messages={
            'required': 'Email address is required.',
            'invalid': 'Please enter a valid email address.'
        }
    )
    date_of_birth = forms.DateField(
        required=True,
        error_messages={'required': 'Date of birth is required.'}
    )
    gender = forms.ChoiceField(
        choices=[('male', 'Male'), ('female', 'Female')],
        required=True
    )
    marital_status = forms.ChoiceField(
        choices=[
            ('never_married', 'Never Married'),
            ('divorced', 'Divorced'),
            ('widowed', 'Widowed'),
        ],
        initial='never_married'
    )
    height = forms.CharField(max_length=20, required=True)
    complexion = forms.CharField(max_length=50, required=False)
    current_address = forms.CharField(required=False)
    permanent_address = forms.CharField(required=False)
    state = forms.CharField(max_length=100, required=False)
    city = forms.CharField(max_length=100, required=False)
    physical_disability = forms.CharField(max_length=255, required=False)
    hobbies_interests = forms.CharField(required=False)
    family_values = forms.ChoiceField(
        choices=[
            ('', 'Select Family Values'),
            ('Traditional', 'Traditional'),
            ('Moderate', 'Moderate'),
            ('Liberal', 'Liberal'),
        ],
        required=False
    )
    food_preference = forms.ChoiceField(
        choices=[
            ('vegetarian', 'Vegetarian'),
            ('non_vegetarian', 'Non-Vegetarian'),
            ('eggetarian', 'Eggetarian'),
        ],
        required=False
    )

    # ── Step 2: Spiritual Details ──
    denomination = forms.ChoiceField(
        choices=[
            ('', 'Select Denomination'),
            ('Assemblies of God (AG)', 'Assemblies of God (AG)'),
            ('Indian Pentecostal Church of God (IPC)', 'Indian Pentecostal Church of God (IPC)'),
            ('Sharon Fellowship Church', 'Sharon Fellowship Church'),
            ('Church of God', 'Church of God'),
            ('New Life Fellowship', 'New Life Fellowship'),
            ('Full Gospel Church', 'Full Gospel Church'),
            ('Independent Church', 'Independent Church'),
            ('C&IG Mission', 'C&IG Mission'),
            ('Hebron (Bakht Singh Fellowship)', 'Hebron (Bakht Singh Fellowship)'),
            ('The Pentecostal Mission (TPM)', 'The Pentecostal Mission (TPM)'),
            ('Church of South India (CSI)', 'Church of South India (CSI)'),
            ('Church of North India (CNI)', 'Church of North India (CNI)'),
            ('Baptist', 'Baptist'),
            ('Methodist', 'Methodist'),
            ('Lutheran', 'Lutheran'),
            ('Seventh-day Adventist (SDA)', 'Seventh-day Adventist (SDA)'),
            ('Brethren', 'Brethren'),
            ('Evangelical Church', 'Evangelical Church'),
            ('Anglican', 'Anglican'),
            ('Presbyterian', 'Presbyterian'),
            ('Mar Thoma', 'Mar Thoma'),
            ('Orthodox', 'Orthodox'),
            ('Jacobite', 'Jacobite'),
            ('Roman Catholic', 'Roman Catholic'),
            ('Syro-Malabar Catholic', 'Syro-Malabar Catholic'),
            ('Syro-Malankara Catholic', 'Syro-Malankara Catholic'),
            ('Non-Denominational', 'Non-Denominational'),
            ('Other Denomination', 'Other Denomination')
        ],
        required=True,
        error_messages={'required': 'Denomination is required.'}
    )
    church_name = forms.CharField(max_length=255, required=False)
    is_baptized = forms.CharField(max_length=5, required=False)
    mother_tongue = forms.CharField(max_length=50, required=False)
    nationality = forms.CharField(max_length=50, required=False, initial='Indian')
    languages_known = forms.CharField(max_length=255, required=False)
    salvation_experience = forms.CharField(required=False)
    church_name_address = forms.CharField(required=False)
    pastor_details = forms.CharField(required=False)
    church_membership_status = forms.CharField(max_length=50, required=False)
    church_attendance_frequency = forms.CharField(max_length=50, required=False)
    ministry_involvement_status = forms.CharField(max_length=10, required=False)
    ministry_involvement_details = forms.CharField(required=False)
    willing_premarital_training = forms.CharField(max_length=10, required=False)

    # ── Step 3: Family Information ──
    father_name = forms.CharField(max_length=255, required=True,
                                  error_messages={'required': "Father's name is required."})
    father_occupation = forms.CharField(max_length=255, required=False)
    mother_name = forms.CharField(max_length=255, required=True,
                                  error_messages={'required': "Mother's name is required."})
    mother_occupation = forms.CharField(max_length=255, required=False)
    weight = forms.CharField(max_length=20, required=False)
    has_siblings = forms.CharField(max_length=5, required=False)
    brothers_married = forms.IntegerField(required=False, min_value=0)
    brothers_unmarried = forms.IntegerField(required=False, min_value=0)
    sisters_married = forms.IntegerField(required=False, min_value=0)
    sisters_unmarried = forms.IntegerField(required=False, min_value=0)
    family_background = forms.CharField(required=False)
    native_place = forms.CharField(max_length=255, required=False)
    family_current_address = forms.CharField(required=False)

    # ── Step 4: Education & Career ──
    employment_status = forms.ChoiceField(
        choices=[
            ('', 'Select Employment Status'),
            ('employed', 'Employed'),
            ('self_employed', 'Self-Employed'),
            ('business', 'Business'),
            ('government', 'Government Job'),
            ('unemployed', 'Unemployed'),
            ('student', 'Student'),
            ('homemaker', 'Homemaker'),
        ],
        required=False
    )
    education = forms.CharField(max_length=255, required=True,
                                error_messages={'required': 'Education is required.'})
    additional_qualifications = forms.CharField(required=False)
    willingness_to_relocate = forms.CharField(max_length=50, required=False)
    profession = forms.CharField(max_length=255, required=True,
                                 error_messages={'required': 'Profession is required.'})
    job_title = forms.CharField(max_length=255, required=False)
    company = forms.CharField(max_length=255, required=False)
    monthly_income = forms.CharField(max_length=50, required=False)
    work_location = forms.CharField(max_length=255, required=False)

    # ── Step 5: Documents — handled via request.FILES, not in this form ──

    # ── Step 6: Preferences & Account ──
    about_me = forms.CharField(widget=forms.Textarea, required=True,
                               error_messages={'required': 'Please write a few words about yourself.'})
    partner_preferences = forms.CharField(widget=forms.Textarea, required=False)
    password = forms.CharField(
        min_length=8,
        widget=forms.PasswordInput,
        required=True,
        error_messages={
            'required': 'Password is required.',
            'min_length': 'Password must be at least 8 characters.'
        }
    )
    confirm_password = forms.CharField(
        widget=forms.PasswordInput,
        required=True,
        error_messages={'required': 'Please confirm your password.'}
    )
    agree_terms = forms.BooleanField(
        required=True,
        error_messages={'required': 'You must agree to the Terms & Conditions.'}
    )

    def clean_phone(self):
        import re
        phone = self.cleaned_data['phone'].strip()
        if not phone:
            raise ValidationError('Phone number is required.')
        # Normalize: strip spaces, dashes, parentheses — keep only digits (and a leading '+')
        cleaned = re.sub(r'[^\d+]', '', phone)
        # Strip common Indian country-code prefixes so the stored value is digits-only
        if cleaned.startswith('+91') and len(cleaned) > 12:
            cleaned = cleaned[3:]
        elif cleaned.startswith('91') and len(cleaned) > 11:
            cleaned = cleaned[2:]
        elif cleaned.startswith('091'):
            cleaned = cleaned[3:]
        elif cleaned.startswith('0') and len(cleaned) == 11:
            cleaned = cleaned[1:]
        # Remove any residual '+' (present when a non-Indian country code was kept)
        cleaned = cleaned.replace('+', '')
        # Accept 5–15 digits — covers all international subscriber numbers (ITU-T E.164)
        if len(cleaned) < 5:
            raise ValidationError('Phone number must be at least 5 digits.')
        if len(cleaned) > 15:
            raise ValidationError('Phone number must not exceed 15 digits.')
        if User.objects.filter(username=cleaned).exists():
            raise ValidationError('An account with this phone number already exists.')
        if MatrimonyProfile.objects.filter(phone=cleaned).exists():
            raise ValidationError('An account with this phone number already exists.')
        return cleaned

    def clean_email(self):
        email = self.cleaned_data.get('email', '').strip()
        if email and MatrimonyProfile.objects.filter(email__iexact=email).exists():
            raise ValidationError('An account with this email address already exists.')
        return email

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get('password')
        confirm_password = cleaned_data.get('confirm_password')

        if password and confirm_password and password != confirm_password:
            self.add_error('confirm_password', 'Passwords do not match.')

        dob = cleaned_data.get('date_of_birth')
        gender = cleaned_data.get('gender')
        if dob and gender:
            from datetime import date
            today = date.today()
            age = today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))
            if gender.lower() == 'male' and age < 21:
                self.add_error('date_of_birth', 'Men must be at least 21 years old.')
            elif gender.lower() == 'female' and age < 18:
                self.add_error('date_of_birth', 'Women must be at least 18 years old.')

        return cleaned_data

    def get_sibling_details(self):
        """Build sibling details string from form data."""
        if self.cleaned_data.get('has_siblings') == 'True':
            bm = self.cleaned_data.get('brothers_married', 0) or 0
            bu = self.cleaned_data.get('brothers_unmarried', 0) or 0
            sm = self.cleaned_data.get('sisters_married', 0) or 0
            su = self.cleaned_data.get('sisters_unmarried', 0) or 0
            return f"Brothers Married: {bm}, Brothers Unmarried: {bu}, Sisters Married: {sm}, Sisters Unmarried: {su}"
        return ""