/**
 * Covenant Matrimony — Profile Photo Security & Privacy Protection
 * - Restrict screenshots & screen capture
 * - Disable image dragging and selection
 * - Prevent right-click saving
 * - Disable context menu on profile photos
 */

(function () {
    'use strict';

    function initPhotoSecurity() {
        // 1. Prevent right-click context menu on profile photos and containers
        document.addEventListener('contextmenu', function (e) {
            const target = e.target;
            const photoEl = target.closest(
                '.profile-card-img, .profile-page-avatar, .photo-gallery, .gallery-img, ' +
                '.gallery-img-wrap, .featured-profile-img, .profile-img-container, ' +
                '.sidebar-avatar-lg, .topbar-avatar, img'
            );
            if (photoEl) {
                e.preventDefault();
                e.stopPropagation();
                if (typeof showToast === 'function') {
                    showToast('Right-click saving is disabled on profile photos.', 'fa-shield-halved');
                }
                return false;
            }
        }, true);

        // 2. Disable image dragging
        document.addEventListener('dragstart', function (e) {
            const target = e.target;
            if (target.tagName === 'IMG' || target.closest('.profile-card-img, .profile-page-avatar, .photo-gallery, .gallery-img, .gallery-img-wrap, .featured-profile-img, .profile-img-container')) {
                e.preventDefault();
                return false;
            }
        }, true);

        // 3. Disable selection on photo elements
        document.addEventListener('selectstart', function (e) {
            const target = e.target;
            if (target.closest('.profile-card-img, .profile-page-avatar, .photo-gallery, .gallery-img, .gallery-img-wrap, .featured-profile-img, .profile-img-container')) {
                e.preventDefault();
                return false;
            }
        }, true);

        // 4. Screenshot & Screen Grab Restriction
        function triggerScreenshotRestriction(message) {
            // Overwrite/clear clipboard
            if (navigator.clipboard && navigator.clipboard.writeText) {
                navigator.clipboard.writeText('Covenant Matrimony: Screenshots of member profiles are restricted to protect member privacy.').catch(() => {});
            }

            // Create or show anti-screenshot overlay shield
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
                showToast(message || 'Screenshots are restricted to protect member privacy.', 'fa-shield-halved');
            }
        }

        // Listen for PrintScreen and screenshot shortcut keys
        window.addEventListener('keyup', function (e) {
            if (e.key === 'PrintScreen' || e.keyCode === 44 || e.code === 'PrintScreen') {
                triggerScreenshotRestriction('Screenshots are restricted to protect member privacy.');
            }
        });

        window.addEventListener('keydown', function (e) {
            // PrintScreen
            if (e.key === 'PrintScreen' || e.keyCode === 44 || e.code === 'PrintScreen') {
                triggerScreenshotRestriction('Screenshots are restricted to protect member privacy.');
            }

            // Windows + Shift + S (Snipping Tool)
            if (e.shiftKey && (e.key === 'S' || e.key === 's') && (e.metaKey || e.ctrlKey)) {
                triggerScreenshotRestriction('Snipping Tool / Screenshots are restricted.');
            }

            // macOS Cmd + Shift + 3, 4, 5
            if (e.metaKey && e.shiftKey && ['3', '4', '5'].includes(e.key)) {
                e.preventDefault();
                triggerScreenshotRestriction('Screenshots are restricted on macOS.');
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

    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', initPhotoSecurity);
    } else {
        initPhotoSecurity();
    }
})();
