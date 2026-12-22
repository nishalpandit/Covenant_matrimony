// ============================================
// SHARED APPLICATION LOGIC
// ============================================

let blurObserver = null;

// CSRF Token helper for Django AJAX requests
function getCookie(name) {
    let cookieValue = null;
    if (document.cookie && document.cookie !== '') {
        const cookies = document.cookie.split(';');
        for (let i = 0; i < cookies.length; i++) {
            const cookie = cookies[i].trim();
            if (cookie.substring(0, name.length + 1) === (name + '=')) {
                cookieValue = decodeURIComponent(cookie.substring(name.length + 1));
                break;
            }
        }
    }
    return cookieValue;
}

// Ensure blurred images stay blurred - protects against unintended unblurring
function ensureBlurRemains() {
    const blurredImages = document.querySelectorAll('.profile-card-img img.blurred');
    if (blurredImages.length === 0) return;

    if (blurObserver) {
        blurObserver.disconnect();
    }

    const targetStyle = `filter: blur(8px) !important; pointer-events: none; user-select: none; transform: scale(1.1);`;
    blurredImages.forEach(img => {
        if (img.getAttribute('style') !== targetStyle) {
            img.setAttribute('style', targetStyle);
        }
    });

    if (blurObserver) {
        blurObserver.observe(document.body, {
            subtree: true,
            attributes: true,
            attributeFilter: ['style', 'class']
        });
    }
}

const safeDefaultNotifications = typeof defaultNotifications !== 'undefined' ? defaultNotifications : [];

// State Management with localStorage & Django Sync
function getState() {
    const defaultState = {
        interestsSent: [],
        interestsReceived: [],
        mutualMatches: [],
        shortlisted: [],
        notifications: safeDefaultNotifications
    };
    
    const saved = localStorage.getItem('convonentState');
    if (saved) {
        try {
            return JSON.parse(saved);
        } catch (e) {
            return defaultState;
        }
    }
    return defaultState;
}

function saveState(state) {
    localStorage.setItem('convonentState', JSON.stringify(state));
    
    // Sync state with Django database in real-time
    fetch('/dashboard/sync-state/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': getCookie('csrftoken')
        },
        body: JSON.stringify({
            interestsSent: state.interestsSent || [],
            interestsReceived: state.interestsReceived || [],
            mutualMatches: state.mutualMatches || [],
            shortlisted: state.shortlisted || [],
            notifications: state.notifications || []
        })
    })
    .then(res => res.json())
    .then(data => {
        if (!data.success) {
            console.error('Failed to sync state with database:', data.error);
        }
    })
    .catch(err => console.error('Error syncing state with database:', err));
}

function syncUserHeaderSidebar() {
    const user = currentUser;
    if (!user) return;
    
    // Update top avatar
    const topAvatar = document.getElementById('topAvatar');
    if (topAvatar) {
        if (user.image) {
            topAvatar.innerHTML = `<img src="${user.image}" style="width:100%;height:100%;object-fit:cover;border-radius:50%">`;
        } else {
            topAvatar.textContent = user.name ? user.name.charAt(0).toUpperCase() : 'U';
        }
    }
    
    // Update side avatar
    const sideAvatar = document.getElementById('sideAvatar');
    if (sideAvatar) {
        if (user.image) {
            sideAvatar.innerHTML = `<img src="${user.image}" style="width:100%;height:100%;object-fit:cover;border-radius:50%">`;
        } else {
            sideAvatar.textContent = user.name ? user.name.charAt(0).toUpperCase() : 'U';
        }
    }

    // Update profile page avatar (if on profile page)
    const profilePageAvatar = document.getElementById('profilePageAvatar');
    if (profilePageAvatar) {
        if (user.image) {
            profilePageAvatar.innerHTML = `<img src="${user.image}" style="width:100%;height:100%;object-fit:cover;border-radius:50%">`;
        } else {
            profilePageAvatar.textContent = user.name ? user.name.charAt(0).toUpperCase() : 'U';
        }
    }
    
    // Update side name
    const sideName = document.getElementById('sideName');
    if (sideName) {
        sideName.textContent = user.name;
    }
    
    // Update member ID
    const sideMemberId = document.getElementById('sideMemberId');
    if (sideMemberId) {
        sideMemberId.textContent = user.memberId || 'CM-283746';
    }

    // Sync photo privacy status UI
    if (typeof user.isPhotoBlurred !== 'undefined') {
        updatePhotoBlurUI(user.isPhotoBlurred);
    }
}

function initState() {
    // Always use fresh server-provided currentUser data (has latest profile photo, name, etc.)
    // Only update localStorage to match — never let stale cache overwrite server data.
    localStorage.setItem('convonentUser', JSON.stringify(currentUser));

    // Initialize state if needed
    if (!localStorage.getItem('convonentState')) {
        saveState(getState());
    }

    // Sync UI elements
    syncUserHeaderSidebar();
}

// Get opposite gender profiles
function getOppositeProfiles() {
    if (typeof oppositeProfiles !== 'undefined') {
        return oppositeProfiles;
    }
    if (!window.currentUser || !currentUser.gender) {
        console.warn('currentUser is not defined; defaulting to empty profiles.');
        return [];
    }
    return currentUser.gender === 'male' ? femaleProfiles : maleProfiles;
}

function setProfileListLoading(isLoading) {
    const container = document.getElementById('profileList');
    if (!container) return;
    container.classList.toggle('loading', isLoading);
}

// Get profile by ID
function getProfileById(id) {
    return getOppositeProfiles().find(p => p.id === id);
}

// Update badges in navigation
function updateBadges() {
    const state = getState();
    
    const matchesBadge = document.getElementById('matchesBadge');
    if (matchesBadge) {
        if (state.mutualMatches.length > 0) {
            matchesBadge.textContent = state.mutualMatches.length;
            matchesBadge.classList.remove('hidden');
        } else {
            matchesBadge.classList.add('hidden');
        }
    }
    
    const inboxBadge = document.getElementById('inboxBadge');
    if (inboxBadge) {
        if (state.interestsReceived.length > 0) {
            inboxBadge.textContent = state.interestsReceived.length;
            inboxBadge.classList.remove('hidden');
        } else {
            inboxBadge.classList.add('hidden');
        }
    }
    
    const notifDot = document.getElementById('notifDot');
    if (notifDot) {
        const unread = state.notifications.filter(n => n.unread).length;
        if (unread > 0) {
            notifDot.classList.add('show');
        } else {
            notifDot.classList.remove('show');
        }
    }
}

// Update sidebar stats
function updateSidebarStats() {
    const state = getState();
    
    const ssProposals = document.getElementById('ssProposals');
    if (ssProposals) ssProposals.textContent = (state.suggestedMatches || []).length;
    
    const ssSent = document.getElementById('ssSent');
    if (ssSent) ssSent.textContent = state.interestsSent.length;
    
    const ssReceived = document.getElementById('ssReceived');
    if (ssReceived) ssReceived.textContent = state.interestsReceived.length;
    
    const ssAccepted = document.getElementById('ssAccepted');
    if (ssAccepted) ssAccepted.textContent = state.mutualMatches.length;
    
    const ssShortlisted = document.getElementById('ssShortlisted');
    if (ssShortlisted) ssShortlisted.textContent = state.shortlisted.length;
    
    const stSent = document.getElementById('stSent');
    if (stSent) stSent.textContent = state.interestsSent.length;
    
    const stAccepted = document.getElementById('stAccepted');
    if (stAccepted) stAccepted.textContent = state.mutualMatches.length;
}

// Build profile card HTML
function buildCard(p, context) {
    const state = getState();
    const matched = state.mutualMatches.includes(p.id);
    const sent = state.interestsSent && state.interestsSent.includes(p.id);
    const isShort = state.shortlisted && state.shortlisted.includes(p.id);
    
    // Check blur flag: defaults to unblurred unless explicitly set to blurred
    let isBlurred = false;
    if (p.blurred !== undefined) {
        isBlurred = Boolean(p.blurred);
    }
    if (p.matchData && p.matchData.blurred !== undefined) {
        isBlurred = Boolean(p.matchData.blurred);
    }
    if (matched) {
        isBlurred = false;
    }
    
    // Apply blur with inline style for maximum specificity
    const imgStyle = !isBlurred ? '' : 'filter: blur(8px) !important; transform: scale(1.1);';
    const blurCls = !isBlurred ? '' : 'blurred';
    const overlayCls = !isBlurred ? 'hide' : '';

    const tagHTML = p.badge === 'new'
        ? '<div class="profile-tag tag-new">New</div>'
        : p.badge === 'premium'
            ? '<div class="profile-tag tag-premium"><i class="fas fa-crown" style="margin-right:4px"></i> Premium</div>'
            : '<div class="profile-tag tag-verified"><i class="fas fa-check" style="margin-right:4px"></i> Verified</div>';

    const contactHTML = matched
        ? `<div class="profile-card-contact"><i class="fas fa-church"></i><span class="contact-visible">Contact details hidden — Meetings coordinated by Pastor</span></div>`
        : `<div class="profile-card-contact"><i class="fas fa-lock"></i><span class="contact-hidden">Contact details hidden — Coordinated by Pastor on Match</span></div>`;

    const displayId = p.memberId || `CM-${100000 + p.id}`;
    const locationParts = [p.city, p.state].filter(Boolean).join(', ') || 'Location not specified';
    const photoBadgeText = p.photos > 0 ? `1/${p.photos} Photo${p.photos > 1 ? 's' : ''}` : 'No Photos';
    const ageText = p.age ? `${p.age} yrs` : '';
    const heightText = p.height || '';

    let actionsHTML = '';
    const viewDetailBtn = `<a href="/dashboard/matches/profile/${p.id}/" class="pca-btn pca-view"><i class="far fa-user"></i> View Profile</a>`;

    if (context === 'proposal') {
        actionsHTML = `
            <button class="pca-btn pca-connect" onclick="acceptMatch(${p.matchData.match_id})"><i class="fas fa-check"></i> Accept Match</button>
            ${viewDetailBtn}
            <button class="pca-btn pca-decline" onclick="declineMatch(${p.matchData.match_id})"><i class="fas fa-times"></i> Decline</button>
        `;
    } else if (context === 'pending') {
        actionsHTML = `
            <div class="pca-status-pill pca-status-pending"><i class="far fa-clock"></i> Waiting for ${p.name.split(' ')[0]}</div>
            ${viewDetailBtn}
        `;
    } else if (context === 'mutual') {
        actionsHTML = `
            <div class="pca-status-pill pca-status-mutual"><i class="fas fa-check-circle"></i> Mutual Match</div>
            ${viewDetailBtn}
        `;
    } else if (context === 'inbox') {
        actionsHTML = `
            <button class="pca-btn pca-connect" onclick="acceptInterest(${p.id})"><i class="fas fa-check"></i> Accept</button>
            ${viewDetailBtn}
            <button class="pca-btn pca-decline" onclick="declineInterest(${p.id})"><i class="fas fa-times"></i> Decline</button>
        `;
    } else if (context === 'matched') {
        actionsHTML = `
            <button class="pca-btn pca-connect matched"><i class="fas fa-check-double"></i> Matched</button>
            ${viewDetailBtn}
        `;
    } else if (context === 'sent') {
        actionsHTML = `
            <button class="pca-btn pca-connect sent"><i class="far fa-clock"></i> Awaiting Response</button>
            ${viewDetailBtn}
        `;
    } else {
        if (matched) {
            actionsHTML = `
                <button class="pca-btn pca-connect matched"><i class="fas fa-check-double"></i> Matched</button>
                ${viewDetailBtn}
            `;
        } else if (sent) {
            actionsHTML = `
                <button class="pca-btn pca-connect sent"><i class="far fa-clock"></i> Awaiting Response</button>
                ${viewDetailBtn}
            `;
        } else {
            actionsHTML = `
                <button class="pca-btn pca-connect" onclick="sendInterest(${p.id})"><i class="far fa-paper-plane"></i> Send Interest</button>
                ${viewDetailBtn}
            `;
        }
    }

    return `
    <div class="profile-card" data-id="${p.id}">
        <div class="profile-card-img" oncontextmenu="return false;" ondragstart="return false;">
            <img src="${p.image}" alt="${p.name}" class="${blurCls}" style="${imgStyle}" loading="lazy" draggable="false" oncontextmenu="return false;" onmousedown="return false;">
            <div class="photo-protection-shield"></div>
            <div class="blur-lock-overlay ${overlayCls}"><i class="fas fa-lock"></i></div>
            ${tagHTML}
            <div class="photo-count"><i class="far fa-image"></i> ${photoBadgeText}</div>
        </div>
        <div class="profile-card-body">
            <div class="profile-card-top">
                <div class="profile-card-identity">
                    <div class="profile-card-name-row">
                        <span class="profile-card-name">${p.name}</span>${p.verified ? '<i class="fas fa-certificate vi-badge" title="Verified"></i>' : ''}
                    </div>
                    <p class="profile-card-id">${displayId}</p>
                    <p class="profile-card-meta"><i class="fas fa-location-dot"></i> ${locationParts}</p>
                </div>
                <div class="profile-card-age-col">
                    ${ageText ? `<span class="profile-card-age">${ageText}</span>` : ''}
                    ${heightText ? `<span class="profile-card-height">${heightText}</span>` : ''}
                </div>
            </div>
            <div class="profile-card-divider"></div>
            <div class="profile-card-details">
                <div class="pcd-item">
                    <span class="pcd-icon"><i class="fas fa-cross"></i></span>
                    <div class="pcd-text">
                        <span class="pcd-label">Denomination</span>
                        <span class="pcd-value">${p.denomination || 'Not specified'}</span>
                    </div>
                </div>
                <div class="pcd-item">
                    <span class="pcd-icon"><i class="fas fa-graduation-cap"></i></span>
                    <div class="pcd-text">
                        <span class="pcd-label">Education</span>
                        <span class="pcd-value">${p.education || 'Not specified'}</span>
                    </div>
                </div>
                <div class="pcd-item">
                    <span class="pcd-icon"><i class="fas fa-briefcase"></i></span>
                    <div class="pcd-text">
                        <span class="pcd-label">Profession</span>
                        <span class="pcd-value">${p.profession || 'Not specified'}</span>
                    </div>
                </div>
                <div class="pcd-item">
                    <span class="pcd-icon"><i class="fas fa-coins"></i></span>
                    <div class="pcd-text">
                        <span class="pcd-label">Income</span>
                        <span class="pcd-value">${p.income || 'Not specified'}</span>
                    </div>
                </div>
                <div class="pcd-item">
                    <span class="pcd-icon"><i class="fas fa-church"></i></span>
                    <div class="pcd-text">
                        <span class="pcd-label">Parish</span>
                        <span class="pcd-value">${p.parish || 'Not specified'}</span>
                    </div>
                </div>
                <div class="pcd-item">
                    <span class="pcd-icon"><i class="far fa-comment-dots"></i></span>
                    <div class="pcd-text">
                        <span class="pcd-label">Language</span>
                        <span class="pcd-value">${p.motherTongue || 'Not specified'}</span>
                    </div>
                </div>
            </div>
            <div class="profile-card-about-box">
                <h4 class="about-title">About</h4>
                <p class="profile-card-about">${p.about || 'No description added yet.'}</p>
            </div>
            ${contactHTML}
            <div class="profile-card-actions">${actionsHTML}</div>
        </div>
    </div>`;
}

// Send Interest
// NOTE: Whether this becomes a one-sided "interest sent" or an instant mutual
// match (because the other profile already sent interest to you) can only be
// known for sure on the server — the client's local cache can be stale.
// So we never guess/fake the outcome here. We always hand off to the same
// backend endpoint used by acceptMatch()/declineMatch(), and let the
// server-rendered dbState (re-bootstrapped on every page load via
// base_dashboard.html) and the Django messages toast tell the user what
// actually happened (see user_accept_match's differentiated success message).
function sendInterest(id) {
    window.location.href = `/dashboard/matches/${id}/accept/`;
}

// Accept Interest
function acceptInterest(id) {
    const state = getState();
    const p = getProfileById(id);
    
    if (!state.mutualMatches.includes(id)) {
        state.mutualMatches.push(id);
    }
    state.interestsReceived = state.interestsReceived.filter(i => i !== id);
    state.interestsSent = state.interestsSent.filter(i => i !== id);
    
    state.notifications.unshift({
        type: 'accept',
        text: `It's a match! You and ${p.name} are now connected.`,
        time: 'Just now',
        unread: true
    });
    
    saveState(state);
    showMatchModal(p);
    updateBadges();
    updateSidebarStats();
    if (typeof renderList === 'function') renderList();
}

// Decline Interest
function declineInterest(id) {
    const state = getState();
    const p = getProfileById(id);
    
    state.interestsReceived = state.interestsReceived.filter(i => i !== id);
    saveState(state);
    
    showToast(`Declined interest from ${p.name}`, 'fa-times');
    updateBadges();
    updateSidebarStats();
    if (typeof renderList === 'function') renderList();
}

// Toggle Shortlist
function toggleShortlist(id) {
    const state = getState();
    const p = getProfileById(id);
    
    if (state.shortlisted.includes(id)) {
        state.shortlisted = state.shortlisted.filter(i => i !== id);
        showToast(`Removed ${p.name} from shortlist`, 'fa-bookmark');
    } else {
        state.shortlisted.push(id);
        showToast(`${p.name} shortlisted`, 'fa-bookmark');
    }
    
    saveState(state);
    updateSidebarStats();
    if (typeof renderList === 'function') renderList();
}

// Modal Functions
function showMatchModal(p) {
    document.getElementById('modalIcon').className = 'modal-icon mi-match';
    document.getElementById('modalIcon').innerHTML = '<i class="fas fa-heart"></i>';
    document.getElementById('modalTitle').textContent = "It's a Match!";
    document.getElementById('modalText').innerHTML = `You and <strong>${p.name}</strong> have accepted each other's interest!<br><br>The Pastor will coordinate your meeting soon. Photos are now <strong>unblurred</strong>. Visit <a href="/dashboard/matches/" style="color:var(--blue-600);font-weight:600">My Matches</a> to view.`;
    document.getElementById('modalOverlay').classList.add('show');
}

function showUpgradeModal() {
    const modalBox = document.querySelector('.modal-box');
    if (modalBox) {
        modalBox.classList.add('upgrade-modal-box');
    }
    
    // Hide standard success/match elements
    const modalIcon = document.getElementById('modalIcon');
    const modalTitle = document.getElementById('modalTitle');
    const modalBtn = document.querySelector('.modal-btn');
    if (modalIcon) modalIcon.style.display = 'none';
    if (modalTitle) modalTitle.style.display = 'none';
    if (modalBtn) modalBtn.style.display = 'none';

    let plansHtml = '';
    const plans = (typeof subscriptionPlans !== 'undefined') ? subscriptionPlans : [];
    
    if (plans.length === 0) {
        plansHtml = '<p style="text-align:center; color:var(--gray-500);">No premium plans available at the moment.</p>';
    } else {
        plans.forEach(plan => {
            const popularClass = plan.is_popular ? 'popular' : '';
            const nameStyle = plan.is_popular ? 'color:var(--gold-600)' : '';
            
            let featuresHtml = '';
            if (plan.features) {
                plan.features.forEach(f => {
                    featuresHtml += `<li><i class="fas fa-check"></i> ${f}</li>`;
                });
            }
            if (plan.disabled_features) {
                plan.disabled_features.forEach(f => {
                    featuresHtml += `<li><i class="fas fa-times" style="color:var(--red-400)"></i> <span style="color:var(--gray-400)">${f}</span></li>`;
                });
            }

            plansHtml += `
            <div class="pricing-card ${popularClass}">
                <div class="pricing-header">
                    <div class="pricing-name" style="${nameStyle}">${plan.name}</div>
                    <div class="pricing-price">₹${plan.price}<span>/ ${plan.duration}</span></div>
                </div>
                <ul class="pricing-features">
                    ${featuresHtml}
                </ul>
                <button class="pricing-btn" onclick="selectPlan('${plan.plan_code}', ${plan.price}, '${plan.name}')">${plan.button_text || 'Select Plan'}</button>
            </div>
            `;
        });
    }

    document.getElementById('modalText').innerHTML = `
        <h2 style="font-family:'Playfair Display',serif;font-size:22px;color:var(--blue-900);margin-bottom:6px;text-align:center;">Choose Your Premium Plan</h2>
        <p style="font-size:13px;color:var(--gray-500);text-align:center;margin-bottom:20px;">Upgrade to connect with matches overseen by the Pastor</p>
        
        <div class="pricing-grid">
            ${plansHtml}
        </div>
    `;
    document.getElementById('modalOverlay').classList.add('show');
}

function closeModal() {
    document.getElementById('modalOverlay').classList.remove('show');
    
    // Restore styling and elements
    const modalBox = document.querySelector('.modal-box');
    if (modalBox) {
        modalBox.classList.remove('upgrade-modal-box');
    }
    
    const modalIcon = document.getElementById('modalIcon');
    const modalTitle = document.getElementById('modalTitle');
    const modalBtn = document.querySelector('.modal-btn');
    if (modalIcon) modalIcon.style.display = 'block';
    if (modalTitle) modalTitle.style.display = 'block';
    if (modalBtn) modalBtn.style.display = 'block';
}

function selectPlan(planCode, price, planName) {
    closeModal();
    if (typeof currentUser !== 'undefined' && planCode === currentUser.currentPlanCode) {
        showToast(`You are already on the ${planName} plan!`, 'fa-info-circle');
        return;
    }
    
    // Redirect to subscription page and pass planCode as query param to auto-open payment modal
    window.location.href = `/dashboard/subscription/?plan=${planCode}`;
}

// Toast Notification
function showToast(msg, icon = 'fa-check') {
    const wrap = document.getElementById('toastWrap');
    const t = document.createElement('div');
    t.className = 'toast';
    t.innerHTML = `<i class="fas ${icon}"></i> ${msg}`;
    wrap.appendChild(t);
    setTimeout(() => {
        t.style.transition = 'opacity .3s';
        t.style.opacity = '0';
        setTimeout(() => t.remove(), 300);
    }, 3500);
}

function closeMobileSidebar() {
    const sidebar = document.querySelector('.left-sidebar');
    if (sidebar) sidebar.classList.remove('open');
    document.body.classList.remove('sidebar-open');
}

// Mobile Navigation Toggle
function toggleMobileNav() {
    const sidebar = document.querySelector('.left-sidebar');
    const nav = document.getElementById('topbarNav');

    if (window.innerWidth <= 900) {
        if (sidebar) {
            const isOpen = sidebar.classList.contains('open');
            sidebar.classList.toggle('open', !isOpen);
            document.body.classList.toggle('sidebar-open', !isOpen);
        }
        if (nav) {
            nav.classList.remove('open');
        }
        return;
    }

    if (nav) nav.classList.toggle('open');
}

document.addEventListener('click', function (event) {
    const sidebar = document.querySelector('.left-sidebar');
    const menuBtn = document.querySelector('.mobile-menu-btn');

    if (window.innerWidth > 900 || !sidebar || sidebar.classList.contains('open') === false) {
        return;
    }

    const clickedInsideSidebar = sidebar.contains(event.target);
    const clickedMenuButton = menuBtn && menuBtn.contains(event.target);

    if (!clickedInsideSidebar && !clickedMenuButton) {
        closeMobileSidebar();
    }
});

// ============================================
// BLUR PROTECTION - Continuous monitoring
// ============================================
// Watch for any attempts to remove blur and restore it immediately
function initBlurProtection() {
    blurObserver = new MutationObserver(() => {
        ensureBlurRemains();
    });

    blurObserver.observe(document.body, {
        subtree: true,
        attributes: true,
        attributeFilter: ['style', 'class']
    });

    // Also run every 500ms as a safety net
    setInterval(ensureBlurRemains, 500);
}

// Initialize blur protection and photo protection when document loads
if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', () => {
        initBlurProtection();
        initPhotoProtection();
    });
} else {
    initBlurProtection();
    initPhotoProtection();
}

// ============================================
// PHOTO PRIVACY & BLUR TOGGLE (User Dashboard)
// ============================================
function togglePhotoBlur(explicitValue) {
    const csrfToken = getCookie('csrftoken');
    const payload = {};
    if (explicitValue !== undefined && explicitValue !== null) {
        payload.is_blurred = explicitValue;
    }
    
    const btns = document.querySelectorAll('#sidebarToggleBlurBtn, #btnTogglePhotoPrivacy, #sbPrivacyBtn');
    btns.forEach(b => { b.disabled = true; b.style.opacity = '0.6'; });
    
    fetch('/dashboard/toggle-photo-blur/', {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json',
            'X-CSRFToken': csrfToken
        },
        body: JSON.stringify(payload)
    })
    .then(res => res.json())
    .then(data => {
        btns.forEach(b => { b.disabled = false; b.style.opacity = '1'; });
        if (data.success) {
            const isBlurred = data.is_photo_blurred;
            if (typeof currentUser !== 'undefined') {
                currentUser.isPhotoBlurred = isBlurred;
                localStorage.setItem('convonentUser', JSON.stringify(currentUser));
            }
            updatePhotoBlurUI(isBlurred);
            if (typeof showToast === 'function') {
                showToast(data.message, isBlurred ? 'fa-eye-slash' : 'fa-eye');
            }
        } else {
            if (typeof showToast === 'function') {
                showToast(data.error || 'Failed to update photo privacy', 'fa-exclamation-triangle');
            }
        }
    })
    .catch(err => {
        btns.forEach(b => { b.disabled = false; b.style.opacity = '1'; });
        console.error('Error toggling photo blur:', err);
        if (typeof showToast === 'function') {
            showToast('Network error updating photo privacy', 'fa-exclamation-triangle');
        }
    });
}

function updatePhotoBlurUI(isBlurred) {
    // 1. Sidebar widget
    const sbBadge = document.getElementById('sbPrivacyBadge');
    const sbBtn = document.getElementById('sbPrivacyBtn');
    if (sbBadge) {
        sbBadge.textContent = isBlurred ? 'Blurred' : 'Visible';
        sbBadge.style.background = isBlurred ? '#fee2e2' : '#d1fae5';
        sbBadge.style.color = isBlurred ? '#991b1b' : '#065f46';
    }
    if (sbBtn) {
        sbBtn.innerHTML = `<i class="fas ${isBlurred ? 'fa-eye' : 'fa-eye-slash'}"></i> <span>${isBlurred ? 'Show Photo (Unblur)' : 'Blur My Photo'}</span>`;
    }
    
    // 2. Profile Page Card
    const privacyBadge = document.getElementById('privacyStatusBadge');
    const privacyDesc = document.getElementById('privacyStatusDescription');
    const toggleBtn = document.getElementById('btnTogglePhotoPrivacy');
    const selectEl = document.getElementById('i-isPhotoBlurred');
    
    if (privacyBadge) {
        privacyBadge.innerHTML = `<i class="fas ${isBlurred ? 'fa-eye-slash' : 'fa-eye'}" style="margin-right:4px;"></i> <span>${isBlurred ? 'Blurred to Others' : 'Visible / Unblurred (Default)'}</span>`;
        privacyBadge.style.background = isBlurred ? '#fee2e2' : '#d1fae5';
        privacyBadge.style.color = isBlurred ? '#991b1b' : '#065f46';
        privacyBadge.style.borderColor = isBlurred ? '#fecaca' : '#a7f3d0';
    }
    if (privacyDesc) {
        privacyDesc.innerHTML = isBlurred
            ? 'Your profile photo is currently <strong>blurred</strong> to other users searching for matches. Only mutual matches can view it unblurred.'
            : 'Your profile photo is currently <strong>visible (unblurred)</strong> to other members. This is the recommended default setting to attract more matches.';
    }
    if (toggleBtn) {
        toggleBtn.innerHTML = `<i class="fas ${isBlurred ? 'fa-eye' : 'fa-eye-slash'}"></i> <span id="btnTogglePhotoPrivacyText">${isBlurred ? 'Show Photo (Unblur)' : 'Blur My Profile Photo'}</span>`;
        if (isBlurred) {
            toggleBtn.style.background = 'var(--blue-600)';
            toggleBtn.style.color = 'white';
            toggleBtn.style.border = 'none';
        } else {
            toggleBtn.style.background = 'var(--white)';
            toggleBtn.style.color = 'var(--gray-800)';
            toggleBtn.style.border = '1px solid var(--gray-300)';
        }
    }
    if (selectEl) {
        selectEl.value = isBlurred ? 'True' : 'False';
    }
}

// ============================================
// PHOTO SECURITY & SCREENSHOT RESTRICTION
// ============================================
function initPhotoProtection() {
    // 1. Prevent right-click context menu on all profile photos & cards
    document.addEventListener('contextmenu', function(e) {
        const photoTarget = e.target.closest(
            '.profile-card-img, .profile-page-avatar, .photo-gallery, .gallery-img, .gallery-img-wrap, ' +
            '.featured-profile-img, .sidebar-avatar-lg, .topbar-avatar, img'
        );
        if (photoTarget) {
            e.preventDefault();
            e.stopPropagation();
            if (typeof showToast === 'function') {
                showToast('Right-click saving is disabled on profile photos.', 'fa-shield-halved');
            }
            return false;
        }
    }, true);

    // 2. Disable image dragging
    document.addEventListener('dragstart', function(e) {
        if (e.target.tagName === 'IMG' || e.target.closest('.profile-card-img, .profile-page-avatar, .photo-gallery, .gallery-img, .gallery-img-wrap, .featured-profile-img')) {
            e.preventDefault();
            return false;
        }
    }, true);

    // 3. Disable text / image selection on photo wrappers
    document.addEventListener('selectstart', function(e) {
        if (e.target.closest('.profile-card-img, .profile-page-avatar, .photo-gallery, .gallery-img, .gallery-img-wrap, .featured-profile-img')) {
            e.preventDefault();
            return false;
        }
    }, true);

    // 4. Restrict Screenshot & Screen Capture
    function triggerScreenshotProtection(reason) {
        // Overwrite / clear clipboard
        if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText('Covenant Matrimony: Screenshots of member profiles are restricted to protect privacy.').catch(() => {});
        }

        // Flash anti-screenshot protection overlay
        let shield = document.getElementById('cmScreenshotShield');
        if (!shield) {
            shield = document.createElement('div');
            shield.id = 'cmScreenshotShield';
            shield.className = 'cm-screenshot-shield';
            shield.innerHTML = `
                <div class="cm-shield-box">
                    <i class="fas fa-shield-halved cm-shield-icon"></i>
                    <h3>Screenshot Restricted</h3>
                    <p>To protect member privacy, screenshots and screen recording of photos are strictly prohibited on Covenant Matrimony.</p>
                </div>
            `;
            document.body.appendChild(shield);
        }
        shield.classList.add('active');
        setTimeout(() => {
            shield.classList.remove('active');
        }, 1600);

        if (typeof showToast === 'function') {
            showToast(reason || 'Screenshots are restricted to protect member privacy.', 'fa-shield-halved');
        }
    }

    // Listen for PrintScreen key and screenshot shortcuts
    window.addEventListener('keyup', function(e) {
        if (e.key === 'PrintScreen' || e.keyCode === 44 || e.code === 'PrintScreen') {
            triggerScreenshotProtection('Screenshots are restricted to protect member privacy.');
        }
    });

    window.addEventListener('keydown', function(e) {
        // PrintScreen keydown
        if (e.key === 'PrintScreen' || e.keyCode === 44 || e.code === 'PrintScreen') {
            triggerScreenshotProtection('Screenshots are restricted to protect member privacy.');
        }

        // Windows + Shift + S (Snipping Tool)
        if (e.shiftKey && (e.key === 'S' || e.key === 's') && (e.metaKey || e.ctrlKey)) {
            triggerScreenshotProtection('Snipping Tool / Screenshots are restricted.');
        }

        // Mac Cmd + Shift + 3 / 4 / 5 (Screenshot shortcuts)
        if (e.metaKey && e.shiftKey && ['3', '4', '5'].includes(e.key)) {
            e.preventDefault();
            triggerScreenshotProtection('Screenshots are restricted on macOS.');
        }

        // Ctrl + P or Cmd + P (Print / Save PDF)
        if ((e.ctrlKey || e.metaKey) && (e.key === 'p' || e.key === 'P')) {
            e.preventDefault();
            e.stopPropagation();
            if (typeof showToast === 'function') {
                showToast('Printing and saving as PDF are restricted to protect member privacy.', 'fa-shield-halved');
            }
            return false;
        }

        // Ctrl + S or Cmd + S (Save Page)
        if ((e.ctrlKey || e.metaKey) && (e.key === 's' || e.key === 'S')) {
            e.preventDefault();
            e.stopPropagation();
            if (typeof showToast === 'function') {
                showToast('Saving page content is disabled.', 'fa-shield-halved');
            }
            return false;
        }
    }, true);
}
