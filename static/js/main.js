/**
 * Covenant Matrimony — Main JavaScript
 * Global functionality: sidebar toggle, dropdowns, notifications
 */

document.addEventListener('DOMContentLoaded', function() {
  // Initialize all components
  initPreloader();
  initSidebar();
  initDropdowns();
  initNotifications();
  initPasswordToggles();
  initTabs();
  initTooltips();
  initCounters();
  initHeroSlider();
  initStoriesSlider();
  
  // Initialize AOS
  if (typeof AOS !== 'undefined') {
    AOS.init({
      duration: 800,
      easing: 'ease-in-out',
      once: false,
      mirror: true
    });
  }
});

// ===== HERO SLIDER =====
function initHeroSlider() {
  const slides = document.querySelectorAll('.hero-slide');
  const dots = document.querySelectorAll('.slider-dot');
  if (slides.length === 0) return;

  let currentSlide = 0;
  let slideInterval;

  function showSlide(index) {
    slides.forEach(slide => slide.classList.remove('active'));
    dots.forEach(dot => dot.classList.remove('active'));
    
    slides[index].classList.add('active');
    dots[index].classList.add('active');
    currentSlide = index;

    // Toggle hero text visibility (only show on first slide)
    const heroText = document.querySelector('.hero-text-right');
    if (heroText) {
      if (index === 0) {
        heroText.classList.remove('hidden-text');
      } else {
        heroText.classList.add('hidden-text');
      }
    }
  }

  function nextSlide() {
    // Disable sliding on mobile view
    if (window.innerWidth <= 768) return;
    
    let next = (currentSlide + 1) % slides.length;
    showSlide(next);
  }

  function startAutoPlay() {
    stopAutoPlay();
    slideInterval = setInterval(nextSlide, 5000);
  }

  function stopAutoPlay() {
    if (slideInterval) clearInterval(slideInterval);
  }

  // Dot clicks
  dots.forEach((dot, index) => {
    dot.addEventListener('click', () => {
      if (window.innerWidth <= 768) return; // Disable clicks on mobile
      showSlide(index);
      startAutoPlay(); // Reset timer
    });
  });

  // Pause on hover or focus of registration card
  const regCard = document.querySelector('.reg-card-white') || document.querySelector('.floating-reg-card');
  if (regCard) {
    regCard.addEventListener('mouseenter', stopAutoPlay);
    regCard.addEventListener('mouseleave', startAutoPlay);
    
    // Also pause when any input inside is focused
    const inputs = regCard.querySelectorAll('input');
    inputs.forEach(input => {
      input.addEventListener('focus', stopAutoPlay);
      input.addEventListener('blur', startAutoPlay);
    });
  }

  // Start the slider
  startAutoPlay();
}

// ===== STORIES SLIDER =====
function initStoriesSlider() {
  const track = document.getElementById('storiesTrack');
  if (!track) return;

  const cards = track.querySelectorAll('.story-card');
  if (cards.length <= 1) return;

  let index = 0;
  
  function scrollStories() {
    index = (index + 1) % cards.length;
    const cardWidth = cards[0].offsetWidth + 24; // Width + gap
    track.style.transform = `translateX(-${index * cardWidth}px)`;
    
    // Reset to start if at end
    if (index === 0) {
        track.style.transition = 'none';
        track.style.transform = 'translateX(0)';
        setTimeout(() => track.style.transition = 'transform .5s ease', 50);
    }
  }

  setInterval(scrollStories, 4000);
}

// ===== COUNTER ANIMATION =====
function initCounters() {
  const counters = document.querySelectorAll('.counter');
  const speed = 200;

  const animate = (counter) => {
    const target = +counter.getAttribute('data-target');
    const count = +counter.innerText;
    const inc = target / speed;

    if (count < target) {
      counter.innerText = Math.ceil(count + inc);
      setTimeout(() => animate(counter), 1);
    } else {
      counter.innerText = target;
    }
  };

  const observerOptions = {
    threshold: 0.5
  };

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        animate(entry.target);
        observer.unobserve(entry.target);
      }
    });
  }, observerOptions);

  counters.forEach(counter => observer.observe(counter));
}

// ===== PRELOADER =====
function initPreloader() {
  const preloader = document.getElementById('preloader');
  if (!preloader) return;

  const hidePreloader = () => {
    if (preloader.classList.contains('hide')) return;
    
    setTimeout(() => {
      preloader.classList.add('hide');
      setTimeout(() => {
        preloader.style.display = 'none';
      }, 500);
    }, 300);
  };

  // Check if window is already loaded
  if (document.readyState === 'complete') {
    hidePreloader();
  } else {
    window.addEventListener('load', hidePreloader);
  }
  
  // Safety timeout: hide anyway after 5 seconds
  setTimeout(hidePreloader, 5000);
}


// ===== SIDEBAR TOGGLE =====
function initSidebar() {
  const toggle = document.querySelector('.sidebar-toggle');
  const sidebar = document.querySelector('.sidebar');
  const overlay = document.querySelector('.sidebar-overlay');
  
  if (!toggle || !sidebar) return;
  
  toggle.addEventListener('click', function() {
    sidebar.classList.toggle('active');
    if (overlay) overlay.classList.toggle('active');
  });
  
  if (overlay) {
    overlay.addEventListener('click', function() {
      sidebar.classList.remove('active');
      overlay.classList.remove('active');
    });
  }
  
  // Close sidebar on escape key
  document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape' && sidebar.classList.contains('active')) {
      sidebar.classList.remove('active');
      if (overlay) overlay.classList.remove('active');
    }
  });
}

// ===== DROPDOWNS =====
function initDropdowns() {
  const dropdowns = document.querySelectorAll('.dropdown');
  
  dropdowns.forEach(dropdown => {
    const trigger = dropdown.querySelector('[data-dropdown-trigger]');
    if (!trigger) return;
    
    trigger.addEventListener('click', function(e) {
      e.stopPropagation();
      closeAllDropdowns();
      dropdown.classList.toggle('active');
    });
  });
  
  // Close on outside click
  document.addEventListener('click', function() {
    closeAllDropdowns();
  });
}

function closeAllDropdowns() {
  document.querySelectorAll('.dropdown.active').forEach(d => {
    d.classList.remove('active');
  });
}

// ===== NOTIFICATIONS =====
function initNotifications() {
  const trigger = document.querySelector('[data-notification-trigger]');
  const panel = document.querySelector('.notification-panel');
  
  if (!trigger || !panel) return;
  
  trigger.addEventListener('click', function(e) {
    e.stopPropagation();
    panel.classList.toggle('active');
  });
  
  document.addEventListener('click', function(e) {
    if (!panel.contains(e.target) && !trigger.contains(e.target)) {
      panel.classList.remove('active');
    }
  });
}

// ===== PASSWORD TOGGLE =====
function togglePasswordVisibility(btn) {
  const container = btn.parentElement || btn.closest('div');
  if (!container) return;
  const input = container.querySelector('input:not([type="hidden"])');
  if (!input) return;
  
  const type = input.getAttribute('type') === 'password' ? 'text' : 'password';
  input.setAttribute('type', type);
  
  const icon = btn.querySelector('i') || (btn.tagName === 'I' ? btn : null);
  if (icon) {
    if (type === 'text') {
      icon.classList.remove('fa-eye');
      icon.classList.add('fa-eye-slash', 'text-brand-gold', 'text-amber-500');
    } else {
      icon.classList.remove('fa-eye-slash', 'text-brand-gold', 'text-amber-500');
      icon.classList.add('fa-eye');
    }
  }
}

function initPasswordToggles() {
  const toggles = document.querySelectorAll('.toggle-password');
  toggles.forEach(toggle => {
    if (!toggle.hasAttribute('onclick')) {
      toggle.addEventListener('click', function(e) {
        e.preventDefault();
        togglePasswordVisibility(this);
      });
    }
  });
}

// ===== TABS =====
function initTabs() {
  const tabContainers = document.querySelectorAll('.tabs');
  
  tabContainers.forEach(container => {
    const tabs = container.querySelectorAll('.tab');
    const parent = container.parentElement;
    const contents = parent.querySelectorAll('.tab-content');
    
    tabs.forEach(tab => {
      tab.addEventListener('click', function() {
        const target = this.dataset.tab;
        
        // Update active tab
        tabs.forEach(t => t.classList.remove('active'));
        this.classList.add('active');
        
        // Update content
        contents.forEach(c => {
          c.classList.remove('active');
          if (c.id === target) {
            c.classList.add('active');
          }
        });
      });
    });
  });
}

// ===== TOOLTIPS =====
function initTooltips() {
  const elements = document.querySelectorAll('[data-tooltip]');
  
  elements.forEach(el => {
    el.addEventListener('mouseenter', function() {
      // Tooltip is handled via CSS
    });
  });
}

// ===== TOAST NOTIFICATIONS =====
function showToast(message, type = 'success', duration = 3000) {
  let container = document.querySelector('.toast-container');
  if (!container) {
    container = document.createElement('div');
    container.className = 'toast-container';
    document.body.appendChild(container);
  }
  
  const icons = {
    success: 'fa-check-circle',
    error: 'fa-times-circle',
    warning: 'fa-exclamation-triangle',
    info: 'fa-info-circle'
  };
  
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  toast.innerHTML = `
    <div class="toast-icon">
      <i class="fa-solid ${icons[type] || icons.info}"></i>
    </div>
    <div class="toast-content">
      <p class="toast-message">${message}</p>
    </div>
    <button class="toast-close" onclick="this.parentElement.remove()">
      <i class="fa-solid fa-times"></i>
    </button>
  `;
  
  container.appendChild(toast);
  
  setTimeout(() => {
    toast.style.animation = 'fadeOut 0.3s ease forwards';
    setTimeout(() => toast.remove(), 300);
  }, duration);
}

// ===== ACTIVE NAV LINK =====
function setActiveNavLink() {
  const currentPath = window.location.pathname;
  const navLinks = document.querySelectorAll('.nav-item');
  
  navLinks.forEach(link => {
    const href = link.getAttribute('href');
    if (href && currentPath.includes(href)) {
      link.classList.add('active');
    }
  });
}

// ===== CONFIRM DIALOG =====
function confirmAction(message, onConfirm) {
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay active';
  overlay.innerHTML = `
    <div class="modal modal-sm">
      <div class="modal-header">
        <h3>Confirm Action</h3>
        <button class="modal-close" onclick="closeModal('confirm-overlay')">&times;</button>
      </div>
      <div class="modal-body">
        <p>${message}</p>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" onclick="closeModal('confirm-overlay')">Cancel</button>
        <button class="btn btn-primary" id="confirmBtn">Confirm</button>
      </div>
    </div>
  `;
  overlay.id = 'confirm-overlay';
  document.body.appendChild(overlay);
  
  overlay.querySelector('#confirmBtn').addEventListener('click', function() {
    onConfirm();
    closeModal('confirm-overlay');
  });
  
  overlay.addEventListener('click', function(e) {
    if (e.target === overlay) {
      closeModal('confirm-overlay');
    }
  });
}

// ===== PRINT FUNCTION =====
function printReport() {
  window.print();
}

// ===== EXPORT TO CSV =====
function exportTableToCSV(tableId, filename = 'export.csv') {
  const table = document.getElementById(tableId);
  if (!table) return;
  
  const rows = table.querySelectorAll('tr');
  let csv = [];
  
  rows.forEach(row => {
    const cols = row.querySelectorAll('td, th');
    const rowData = [];
    cols.forEach(col => {
      // Skip action columns and checkboxes
      if (!col.classList.contains('actions-cell') && !col.classList.contains('checkbox-cell')) {
        let text = col.innerText.replace(/"/g, '""');
        rowData.push(`"${text}"`);
      }
    });
    csv.push(rowData.join(','));
  });
  
  const csvContent = csv.join('\n');
  const blob = new Blob([csvContent], { type: 'text/csv' });
  const url = URL.createObjectURL(blob);
  
  const link = document.createElement('a');
  link.href = url;
  link.download = filename;
  link.click();
  
  URL.revokeObjectURL(url);
}

// Initialize active nav on load
setActiveNavLink();