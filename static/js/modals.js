/**
 * Covenant Matrimony — Modal Functionality
 * Open, close, confirm modal dialogs
 */

// Global modal state
let modalCount = 0;

// ===== OPEN MODAL =====
function openModal(modalId) {
  const modal = document.getElementById(modalId);
  if (!modal) {
    console.error(`Modal with id "${modalId}" not found`);
    return;
  }
  
  modal.classList.add('active');
  document.body.style.overflow = 'hidden';
  
  // Focus first focusable element
  const focusable = modal.querySelector('input, button, select, textarea');
  if (focusable) {
    setTimeout(() => focusable.focus(), 100);
  }
}

// ===== CLOSE MODAL =====
function closeModal(modalId) {
  const modal = document.getElementById(modalId);
  if (!modal) {
    // Try to close all modals if modalId not found
    document.querySelectorAll('.modal-overlay.active').forEach(m => {
      m.classList.remove('active');
    });
    document.body.style.overflow = '';
    return;
  }
  
  modal.classList.remove('active');
  
  // If no more modals open, restore scroll
  const activeModals = document.querySelectorAll('.modal-overlay.active');
  if (activeModals.length === 0) {
    document.body.style.overflow = '';
  }
}

// ===== CLOSE ALL MODALS =====
function closeAllModals() {
  document.querySelectorAll('.modal-overlay.active').forEach(modal => {
    modal.classList.remove('active');
  });
  document.body.style.overflow = '';
}

// ===== CONFIRM MODAL =====
function showConfirmModal(options) {
  const { 
    title = 'Confirm Action', 
    message = 'Are you sure you want to proceed?', 
    confirmText = 'Confirm', 
    cancelText = 'Cancel',
    confirmClass = 'btn-primary',
    onConfirm = () => {},
    onCancel = () => {}
  } = options;
  
  modalCount++;
  const modalId = `confirm-modal-${modalCount}`;
  
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay active';
  overlay.id = modalId;
  overlay.innerHTML = `
    <div class="modal modal-sm">
      <div class="modal-header">
        <h3>${title}</h3>
        <button class="modal-close" data-close-modal="${modalId}">&times;</button>
      </div>
      <div class="modal-body">
        <p>${message}</p>
      </div>
      <div class="modal-footer">
        <button class="btn btn-secondary" data-cancel-modal="${modalId}">${cancelText}</button>
        <button class="btn ${confirmClass}" data-confirm-modal="${modalId}">${confirmText}</button>
      </div>
    </div>
  `;
  
  document.body.appendChild(overlay);
  document.body.style.overflow = 'hidden';
  
  // Event handlers
  overlay.querySelector(`[data-close-modal="${modalId}"]`).addEventListener('click', () => {
    closeModal(modalId);
    onCancel();
  });
  
  overlay.querySelector(`[data-cancel-modal="${modalId}"]`).addEventListener('click', () => {
    closeModal(modalId);
    onCancel();
  });
  
  overlay.querySelector(`[data-confirm-modal="${modalId}"]`).addEventListener('click', () => {
    closeModal(modalId);
    onConfirm();
  });
  
  // Close on overlay click
  overlay.addEventListener('click', function(e) {
    if (e.target === overlay) {
      closeModal(modalId);
      onCancel();
    }
  });
}

// ===== ALERT MODAL =====
function showAlertModal(options) {
  const { 
    title = 'Notice', 
    message = '', 
    type = 'info' // info, success, warning, error
  } = options;
  
  modalCount++;
  const modalId = `alert-modal-${modalCount}`;
  
  const icons = {
    info: 'fa-info-circle',
    success: 'fa-check-circle',
    warning: 'fa-exclamation-triangle',
    error: 'fa-times-circle'
  };
  
  const colors = {
    info: 'var(--primary-blue)',
    success: 'var(--success)',
    warning: 'var(--warning)',
    error: 'var(--danger)'
  };
  
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay active';
  overlay.id = modalId;
  overlay.innerHTML = `
    <div class="modal modal-sm">
      <div class="modal-header" style="border-left: 4px solid ${colors[type]}">
        <h3>${title}</h3>
        <button class="modal-close" data-close-modal="${modalId}">&times;</button>
      </div>
      <div class="modal-body">
        <div style="display: flex; align-items: flex-start; gap: 1rem;">
          <i class="fa-solid ${icons[type]}" style="font-size: 1.5rem; color: ${colors[type]};"></i>
          <p style="margin: 0;">${message}</p>
        </div>
      </div>
      <div class="modal-footer">
        <button class="btn btn-primary" data-close-modal="${modalId}">OK</button>
      </div>
    </div>
  `;
  
  document.body.appendChild(overlay);
  document.body.style.overflow = 'hidden';
  
  overlay.querySelector(`[data-close-modal="${modalId}"]`).addEventListener('click', () => {
    closeModal(modalId);
  });
  
  overlay.addEventListener('click', function(e) {
    if (e.target === overlay) {
      closeModal(modalId);
    }
  });
}

// ===== FORM MODAL =====
function showFormModal(options) {
  const {
    title = 'Form',
    content = '',
    onSubmit = () => {},
    submitText = 'Submit',
    cancelText = 'Cancel',
    size = 'modal-sm'
  } = options;
  
  modalCount++;
  const modalId = `form-modal-${modalCount}`;
  
  const overlay = document.createElement('div');
  overlay.className = 'modal-overlay active';
  overlay.id = modalId;
  overlay.innerHTML = `
    <div class="modal ${size}">
      <div class="modal-header">
        <h3>${title}</h3>
        <button class="modal-close" data-close-modal="${modalId}">&times;</button>
      </div>
      <form id="${modalId}-form">
        <div class="modal-body">
          ${content}
        </div>
        <div class="modal-footer">
          <button type="button" class="btn btn-secondary" data-close-modal="${modalId}">${cancelText}</button>
          <button type="submit" class="btn btn-primary">${submitText}</button>
        </div>
      </form>
    </div>
  `;
  
  document.body.appendChild(overlay);
  document.body.style.overflow = 'hidden';
  
  // Close handlers
  overlay.querySelector(`[data-close-modal="${modalId}"]`).addEventListener('click', () => {
    closeModal(modalId);
  });
  
  overlay.addEventListener('click', function(e) {
    if (e.target === overlay) {
      closeModal(modalId);
    }
  });
  
  // Form submit
  overlay.querySelector(`#${modalId}-form`).addEventListener('submit', function(e) {
    e.preventDefault();
    closeModal(modalId);
    onSubmit(new FormData(this));
  });
}

// ===== SUCCESS/ERROR TOAST AFTER MODAL =====
function showSuccessToast(message) {
  showToast(message, 'success');
}

function showErrorToast(message) {
  showToast(message, 'error');
}

// Initialize modal close handlers
document.addEventListener('DOMContentLoaded', function() {
  // Close on escape key
  document.addEventListener('keydown', function(e) {
    if (e.key === 'Escape') {
      closeAllModals();
    }
  });
  
  // Close on button with data-close-modal
  document.querySelectorAll('[data-close-modal]').forEach(btn => {
    btn.addEventListener('click', function() {
      const modalId = this.dataset.closeModal;
      if (modalId) closeModal(modalId);
    });
  });
  
  // Close on overlay click
  document.querySelectorAll('.modal-overlay').forEach(overlay => {
    overlay.addEventListener('click', function(e) {
      if (e.target === overlay) {
        closeModal(overlay.id);
      }
    });
  });
});