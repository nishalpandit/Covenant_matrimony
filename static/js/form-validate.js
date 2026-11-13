/**
 * Covenant Matrimony — Form Validation
 * Multi-step form validation, password match, file validation
 */

document.addEventListener('DOMContentLoaded', function() {
  initFormValidation();
});

// ===== VALIDATION RULES =====
const rules = {
  required: (value) => {
    if (Array.isArray(value)) return value.length > 0;
    return value !== null && value !== undefined && value.trim() !== '';
  },
  email: (value) => {
    if (!value) return true;
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return emailRegex.test(value);
  },
  phone: (value) => {
    if (!value) return true;
    // Try to detect selected country code from a select with id 'country_code'
    const countrySelect = document.getElementById('country_code');
    const cc = countrySelect ? countrySelect.value.replace('+', '') : null;

    // India: mobile numbers typically start with 6-9 and are 10 digits
    if (cc === '91') {
      return /^[6-9]\d{9}$/.test(value);
    }

    // US/Canada: 10 digits
    if (cc === '1') {
      return /^\d{10}$/.test(value);
    }

    // Fallback: accept 5-15 digits (covers most international national numbers)
    return /^\d{5,15}$/.test(value);
  },
  minLength: (value, length) => {
    return !value || value.length >= length;
  },
  maxLength: (value, length) => {
    return !value || value.length <= length;
  },
  password: (value) => {
    if (!value) return true;
    // At least 8 chars, 1 uppercase, 1 lowercase, 1 number
    const passwordRegex = /^(?=.*[a-z])(?=.*[A-Z])(?=.*\d).{8,}$/;
    return passwordRegex.test(value);
  },
  match: (value, otherValue) => {
    return value === otherValue;
  },
  fileSize: (file, maxSizeMB) => {
    if (!file) return true;
    return file.size <= maxSizeMB * 1024 * 1024;
  },
  fileType: (file, allowedTypes) => {
    if (!file) return true;
    return allowedTypes.includes(file.type);
  },
  wordCount: (value, maxWords) => {
    if (!value) return true;
    const words = value.trim().split(/\s+/).filter(w => w.length > 0);
    return words.length <= maxWords;
  },
  date: (value) => {
    if (!value) return true;
    const date = new Date(value);
    return !isNaN(date.getTime());
  },
  age: (value, min, max) => {
    if (!value) return true;
    const birthDate = new Date(value);
    const today = new Date();
    let age = today.getFullYear() - birthDate.getFullYear();
    const m = today.getMonth() - birthDate.getMonth();
    if (m < 0 || (m === 0 && today.getDate() < birthDate.getDate())) {
      age--;
    }
    return age >= min && age <= max;
  }
};

// ===== VALIDATE FIELD =====
function validateField(input, validations) {
  const value = input.type === 'checkbox' ? input.checked : input.value;
  const errors = [];
  
  for (const validation in validations) {
    let rule = validations[validation];
    let params = [];
    
    if (typeof rule === 'object') {
      params = rule.params || [];
      rule = rule.rule;
    }
    
    if (typeof rules[validation] === 'function') {
      const isValid = validation === 'match' 
        ? rules[validation](value, params[0])
        : params.length > 0 
          ? rules[validation](value, ...params)
          : rules[validation](value);
      
      if (!isValid) {
        errors.push(getErrorMessage(validation, validations[validation]));
      }
    }
  }
  
  return errors;
}

// ===== GET ERROR MESSAGE =====
function getErrorMessage(validation, config) {
  const messages = {
    required: 'This field is required',
    email: 'Please enter a valid email address',
    phone: 'Please enter a valid phone number',
    minLength: `Minimum ${config?.params?.[0] || 'required'} characters required`,
    maxLength: `Maximum ${config?.params?.[0] || 'required'} characters allowed`,
    password: 'Password must be at least 8 characters with uppercase, lowercase and number',
    match: 'Passwords do not match',
    fileSize: 'File size must be less than 2MB',
    fileType: 'Please upload a valid image file (JPG, PNG)',
    wordCount: `Maximum ${config?.params?.[0] || 'required'} words allowed`,
    age: 'Age must be between 18 and 70',
    date: 'Please enter a valid date'
  };
  
  return messages[validation] || `Invalid ${validation}`;
}

// ===== SHOW/HIDE ERROR =====
function showFieldError(input, message) {
  const formGroup = input.closest('.form-group');
  if (!formGroup) return;
  
  input.classList.add('error');
  formGroup.classList.add('has-error');
  
  let errorEl = formGroup.querySelector('.form-error');
  if (!errorEl) {
    errorEl = document.createElement('div');
    errorEl.className = 'form-error';
    formGroup.appendChild(errorEl);
  }
  
  errorEl.textContent = message;
}

function clearFieldError(input) {
  const formGroup = input.closest('.form-group');
  if (!formGroup) return;
  
  input.classList.remove('error');
  formGroup.classList.classList.remove('has-error');
  
  const errorEl = formGroup.querySelector('.form-error');
  if (errorEl) {
    errorEl.remove();
  }
}

// ===== INIT FORM VALIDATION =====
function initFormValidation() {
  // Multi-step form navigation
  const multiStepForms = document.querySelectorAll('.multi-step-form');
  
  multiStepForms.forEach(form => {
    initMultiStepForm(form);
  });
  
  // File upload validation
  const fileInputs = document.querySelectorAll('input[type="file"]');
  fileInputs.forEach(input => {
    input.addEventListener('change', function() {
      validateFile(this);
    });
  });
  
  // Word count for textareas
  const textareas = document.querySelectorAll('[data-word-count]');
  textareas.forEach(textarea => {
    const maxWords = parseInt(textarea.dataset.wordCount);
    const counter = document.createElement('div');
    counter.className = 'word-counter';
    counter.style.cssText = 'font-size: 0.75rem; color: var(--text-muted); text-align: right; margin-top: 0.25rem;';
    textarea.parentElement.appendChild(counter);
    
    textarea.addEventListener('input', function() {
      updateWordCount(this, counter, maxWords);
    });
  });
}

// ===== MULTI-STEP FORM =====
function initMultiStepForm(form) {
  const steps = form.querySelectorAll('.form-step');
  const progressBar = form.querySelector('.progress-steps');
  let currentStep = 0;
  
  // Next buttons
  const nextBtns = form.querySelectorAll('[data-next]');
  nextBtns.forEach(btn => {
    btn.addEventListener('click', function() {
      const stepIndex = parseInt(this.dataset.next);
      if (validateStep(steps[currentStep])) {
        goToStep(stepIndex);
      }
    });
  });
  
  // Previous buttons
  const prevBtns = form.querySelectorAll('[data-prev]');
  prevBtns.forEach(btn => {
    btn.addEventListener('click', function() {
      goToStep(currentStep - 1);
    });
  });
  
  function goToStep(index) {
    if (index < 0 || index >= steps.length) return;
    
    // Hide current step
    steps[currentStep].classList.remove('active');
    steps[currentStep].style.display = 'none';
    
    // Show new step
    steps[index].classList.add('active');
    steps[index].style.display = 'block';
    
    // Update progress
    updateProgress(index, steps.length);
    
    currentStep = index;
  }
  
  function updateProgress(step, total) {
    if (!progressBar) return;
    
    const progressSteps = progressBar.querySelectorAll('.progress-step');
    progressSteps.forEach((stepEl, i) => {
      stepEl.classList.remove('active', 'completed');
      if (i < step) {
        stepEl.classList.add('completed');
      } else if (i === step) {
        stepEl.classList.add('active');
      }
    });
    
    const progressBarFill = progressBar.querySelector('.progress-fill');
    if (progressBarFill) {
      const percentage = ((step + 1) / total) * 100;
      progressBarFill.style.width = `${percentage}%`;
    }
  }
  
  function validateStep(step) {
    const inputs = step.querySelectorAll('input, select, textarea');
    let isValid = true;
    
    inputs.forEach(input => {
      const validations = getValidations(input);
      if (Object.keys(validations).length > 0) {
        const errors = validateField(input, validations);
        if (errors.length > 0) {
          showFieldError(input, errors[0]);
          isValid = false;
        } else {
          clearFieldError(input);
        }
      }
    });
    
    return isValid;
  }
}

// ===== GET VALIDATIONS FROM DATA ATTRIBUTES =====
function getValidations(input) {
  const validations = {};
  
  if (input.required) {
    validations.required = true;
  }
  
  if (input.dataset.type === 'email') {
    validations.email = true;
  }
  
  if (input.dataset.type === 'phone') {
    validations.phone = true;
  }
  
  if (input.dataset.minLength) {
    validations.minLength = { params: [parseInt(input.dataset.minLength)] };
  }
  
  if (input.dataset.maxLength) {
    validations.maxLength = { params: [parseInt(input.dataset.maxLength)] };
  }
  
  if (input.dataset.type === 'password') {
    validations.password = true;
  }
  
  if (input.dataset.wordCount) {
    validations.wordCount = { params: [parseInt(input.dataset.wordCount)] };
  }
  
  return validations;
}

// ===== VALIDATE FILE =====
function validateFile(input) {
  const file = input.files[0];
  const maxSize = parseInt(input.dataset.maxSize) || 2;
  const allowedTypes = (input.dataset.accept || 'image/*').split(',').map(t => t.trim());
  
  if (!file) return true;
  
  // Check file size
  if (!rules.fileSize(file, maxSize)) {
    showFieldError(input, `File size must be less than ${maxSize}MB`);
    input.value = '';
    return false;
  }
  
  // Check file type
  const isValidType = allowedTypes.some(type => {
    if (type === 'image/*') return file.type.startsWith('image/');
    return file.type === type;
  });
  
  if (!isValidType) {
    showFieldError(input, 'Please upload a valid image file');
    input.value = '';
    return false;
  }
  
  clearFieldError(input);
  return true;
}

// ===== UPDATE WORD COUNT =====
function updateWordCount(textarea, counter, maxWords) {
  const words = textarea.value.trim().split(/\s+/).filter(w => w.length > 0);
  const count = words.length;
  
  counter.textContent = `${count} / ${maxWords} words`;
  
  if (count > maxWords) {
    counter.style.color = 'var(--danger)';
  } else {
    counter.style.color = 'var(--text-muted)';
  }
}

// ===== VALIDATE FORM ON SUBMIT =====
function validateForm(formId) {
  const form = document.getElementById(formId);
  if (!form) return false;
  
  const inputs = form.querySelectorAll('input, select, textarea');
  let isValid = true;
  
  inputs.forEach(input => {
    const validations = getValidations(input);
    if (Object.keys(validations).length > 0) {
      const errors = validateField(input, validations);
      if (errors.length > 0) {
        showFieldError(input, errors[0]);
        isValid = false;
      } else {
        clearFieldError(input);
      }
    }
  });
  
  return isValid;
}

// ===== PASSWORD STRENGTH =====
function checkPasswordStrength(password) {
  let strength = 0;
  const feedback = [];
  
  if (password.length >= 8) {
    strength++;
  } else {
    feedback.push('At least 8 characters');
  }
  
  if (/[a-z]/.test(password)) {
    strength++;
  } else {
    feedback.push('Lowercase letter');
  }
  
  if (/[A-Z]/.test(password)) {
    strength++;
  } else {
    feedback.push('Uppercase letter');
  }
  
  if (/\d/.test(password)) {
    strength++;
  } else {
    feedback.push('Number');
  }
  
  if (/[^a-zA-Z0-9]/.test(password)) {
    strength++;
  }
  
  const levels = ['Very Weak', 'Weak', 'Fair', 'Strong', 'Very Strong'];
  
  return {
    score: strength,
    level: levels[strength] || 'Very Weak',
    feedback: feedback
  };
}

function showPasswordStrength(password, containerId) {
  const container = document.getElementById(containerId);
  if (!container) return;
  
  const strength = checkPasswordStrength(password);
  
  const colors = ['#8A1A1A', '#C97A1A', '#C9A84C', '#1A7A4A', '#1A7A4A'];
  const color = colors[strength.score] || colors[0];
  
  container.innerHTML = `
    <div style="margin-top: 0.5rem;">
      <div style="display: flex; gap: 4px; margin-bottom: 0.25rem;">
        ${[1,2,3,4,5].map(i => `
          <div style="flex: 1; height: 4px; border-radius: 2px; background: ${i <= strength.score ? color : 'var(--border)'}"></div>
        `).join('')}
      </div>
      <div style="font-size: 0.75rem; color: ${color}">${strength.level}</div>
    </div>
  `;
}