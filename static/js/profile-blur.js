/**
 * Covenant Matrimony — Profile Blur Functionality
 * Subscription-based profile visibility
 */

document.addEventListener('DOMContentLoaded', function() {
  initProfileBlur();
});

// ===== CHECK SUBSCRIPTION STATUS =====
function isSubscribed() {
  const body = document.body;
  return body.dataset.subscribed === 'true';
}

// ===== INIT PROFILE BLUR =====
function initProfileBlur() {
  const body = document.body;
  const isUserSubscribed = isSubscribed();
  
  // Get all profile photo wrappers
  const photoWrappers = document.querySelectorAll('.profile-photo-wrapper');
  
  photoWrappers.forEach(wrapper => {
    const photo = wrapper.querySelector('.profile-photo');
    const existingOverlay = wrapper.querySelector('.blur-overlay');
    
    // Remove existing overlay if any
    if (existingOverlay) {
      existingOverlay.remove();
    }
    
    if (!isUserSubscribed) {
      // Apply blur
      if (photo) {
        photo.classList.add('blurred');
      }
      
      // Create overlay
      const overlay = document.createElement('div');
      overlay.className = 'blur-overlay';
      overlay.innerHTML = `
        <i class="fa-solid fa-lock"></i>
        <p>Subscribe to view</p>
        <a href="subscription.html" class="btn btn-gold btn-sm">Subscribe Now</a>
      `;
      wrapper.appendChild(overlay);
      
      // Make wrapper relative if not already
      wrapper.style.position = 'relative';
    } else {
      // Remove blur
      if (photo) {
        photo.classList.remove('blurred');
      }
    }
  });
  
  // Blur contact information
  blurContactInfo(!isUserSubscribed);
  
  // Update action buttons based on subscription
  updateActionButtons(!isUserSubscribed);
}

// ===== BLUR CONTACT INFO =====
function blurContactInfo(blur) {
  const contactFields = document.querySelectorAll('.contact-locked');
  
  contactFields.forEach(field => {
    if (blur) {
      const text = field.textContent.trim();
      field.innerHTML = `
        <span class="contact-blurred">••••••••</span>
        <i class="fa-solid fa-lock" style="margin-left: 0.5rem; color: var(--text-muted);"></i>
      `;
      field.classList.add('blur-active');
    } else {
      field.classList.remove('blur-active');
    }
  });
}

// ===== UPDATE ACTION BUTTONS =====
function updateActionButtons(isLocked) {
  // Interest buttons
  const interestBtns = document.querySelectorAll('.btn-interest');
  interestBtns.forEach(btn => {
    if (isLocked) {
      btn.disabled = true;
      btn.classList.add('disabled');
      btn.dataset.tooltip = 'Subscribe to send interest';
    } else {
      btn.disabled = false;
      btn.classList.remove('disabled');
      btn.removeAttribute('data-tooltip');
    }
  });
  
  // View profile buttons
  const viewBtns = document.querySelectorAll('.btn-view-profile');
  viewBtns.forEach(btn => {
    // View profile is always allowed, but shows blurred view if not subscribed
    // Add unlock icon if locked
    const card = btn.closest('.profile-card');
    if (card && isLocked) {
      const existingLock = card.querySelector('.card-lock-badge');
      if (!existingLock) {
        const badge = document.createElement('span');
        badge.className = 'card-lock-badge';
        badge.innerHTML = '<i class="fa-solid fa-lock"></i> Locked';
        badge.style.cssText = `
          position: absolute;
          top: 1rem;
          right: 1rem;
          background: var(--primary-blue);
          color: white;
          padding: 0.25rem 0.75rem;
          border-radius: 9999px;
          font-size: 0.75rem;
          display: flex;
          align-items: center;
          gap: 0.25rem;
        `;
        card.style.position = 'relative';
        card.appendChild(badge);
      }
    }
  });
}

// ===== UNLOCK PROFILE (simulate) =====
function unlockProfile(cmId) {
  showConfirmModal({
    title: 'Unlock Profile',
    message: `You are about to unlock the full profile of ${cmId}. This will use one of your available profile views. Continue?`,
    confirmText: 'Unlock',
    confirmClass: 'btn-gold',
    onConfirm: () => {
      showToast(`Profile ${cmId} unlocked successfully!`, 'success');
      // In real app, this would update subscription count and reveal profile
    }
  });
}

// ===== REQUEST MUTUAL INTEREST =====
function requestInterest(profileId) {
  showConfirmModal({
    title: 'Send Interest',
    message: `Send an interest request to profile ${profileId}?`,
    confirmText: 'Send Request',
    confirmClass: 'btn-gold',
    onConfirm: () => {
      showToast('Interest request sent successfully!', 'success');
      // In real app, this would create interest record
    }
  });
}

// ===== ADD TO PRAYER LIST =====
function addToPrayerList(profileId) {
  const input = document.createElement('div');
  input.innerHTML = `
    <div class="form-group">
      <label class="form-label">Prayer Notes (optional)</label>
      <textarea class="form-textarea" placeholder="Add any specific prayer points for this profile..."></textarea>
    </div>
  `;
  
  showFormModal({
    title: 'Add to Prayer List',
    content: input.innerHTML,
    submitText: 'Add to Prayer',
    size: 'modal-sm',
    onSubmit: (formData) => {
      showToast(`${profileId} added to prayer list!`, 'success');
    }
  });
}

// ===== SUBSCRIPTION BANNER CTA =====
function scrollToSubscription() {
  const subSection = document.querySelector('.subscription-section');
  if (subSection) {
    subSection.scrollIntoView({ behavior: 'smooth' });
  } else {
    window.location.href = 'subscription.html';
  }
}

// ===== GET PROFILE VISIBILITY STATUS =====
function getProfileVisibility(profileId, callback) {
  // Simulated API call
  setTimeout(() => {
    const isSubscribed = isSubscribed();
    callback({
      canViewFull: isSubscribed,
      canSendInterest: isSubscribed,
      canViewContact: false, // Only after mutual acceptance
      mutualAccepted: false
    });
  }, 200);
}