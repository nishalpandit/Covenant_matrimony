/**
 * Covenant Matrimony — Table Functionality
 * Sortable, filterable, paginated data tables
 */

document.addEventListener('DOMContentLoaded', function() {
  initDataTables();
});

// ===== INIT DATA TABLES =====
function initDataTables() {
  const tables = document.querySelectorAll('.data-table-wrapper');
  
  tables.forEach(wrapper => {
    const table = wrapper.querySelector('.data-table');
    const searchInput = wrapper.querySelector('.table-search');
    const filterSelects = wrapper.querySelectorAll('.table-filter');
    const paginationInfo = wrapper.querySelector('.pagination-info');
    const rowsPerPage = wrapper.dataset.rowsPerPage || 10;
    
    // Initialize search
    if (searchInput) {
      searchInput.addEventListener('input', function() {
        filterTable(wrapper, table, searchInput.value, filterSelects, rowsPerPage);
      });
    }
    
    // Initialize filters
    filterSelects.forEach(select => {
      select.addEventListener('change', function() {
        filterTable(wrapper, table, searchInput?.value || '', filterSelects, rowsPerPage);
      });
    });
    
    // Initialize sorting
    const headers = table.querySelectorAll('th[data-sort]');
    headers.forEach(header => {
      header.style.cursor = 'pointer';
      header.addEventListener('click', function() {
        sortTable(table, this, this.dataset.sort);
      });
    });
    
    // Initialize pagination
    initPagination(wrapper, table, rowsPerPage);
  });
}

// ===== FILTER TABLE =====
function filterTable(wrapper, table, searchTerm, filters, rowsPerPage) {
  const tbody = table.querySelector('tbody');
  const rows = tbody.querySelectorAll('tr');
  let visibleRows = [];
  
  rows.forEach(row => {
    let show = true;
    
    // Search filter
    if (searchTerm) {
      const text = row.textContent.toLowerCase();
      if (!text.includes(searchTerm.toLowerCase())) {
        show = false;
      }
    }
    
    // Dropdown filters
    filters.forEach(select => {
      const column = select.dataset.column;
      const value = select.value;
      
      if (value) {
        const cell = row.querySelector(`td:nth-child(${column})`);
        if (cell && !cell.textContent.includes(value)) {
          show = false;
        }
      }
    });
    
    if (show) {
      row.style.display = '';
      visibleRows.push(row);
    } else {
      row.style.display = 'none';
    }
  });
  
  // Update pagination
  updatePagination(wrapper, visibleRows, rowsPerPage);
}

// ===== SORT TABLE =====
function sortTable(table, header, column) {
  const tbody = table.querySelector('tbody');
  const rows = Array.from(tbody.querySelectorAll('tr'));
  const columnIndex = Array.from(table.querySelectorAll('th')).indexOf(header) + 1;
  
  // Toggle direction
  const currentDirection = header.dataset.direction || 'asc';
  const direction = currentDirection === 'asc' ? 'desc' : 'asc';
  header.dataset.direction = direction;
  
  // Remove sort indicators from other headers
  table.querySelectorAll('th').forEach(th => {
    if (th !== header) {
      delete th.dataset.direction;
      th.classList.remove('sort-asc', 'sort-desc');
    }
  });
  
  // Add sort indicator
  header.classList.remove('sort-asc', 'sort-desc');
  header.classList.add(direction === 'asc' ? 'sort-asc' : 'sort-desc');
  
  // Sort rows
  rows.sort((a, b) => {
    const aValue = a.querySelector(`td:nth-child(${columnIndex})`)?.textContent || '';
    const bValue = b.querySelector(`td:nth-child(${columnIndex})`)?.textContent || '';
    
    // Try numeric comparison
    const aNum = parseFloat(aValue);
    const bNum = parseFloat(bValue);
    
    if (!isNaN(aNum) && !isNaN(bNum)) {
      return direction === 'asc' ? aNum - bNum : bNum - aNum;
    }
    
    // String comparison
    return direction === 'asc' 
      ? aValue.localeCompare(bValue) 
      : bValue.localeCompare(aValue);
  });
  
  // Re-append rows
  rows.forEach(row => tbody.appendChild(row));
}

// ===== PAGINATION =====
function initPagination(wrapper, table, rowsPerPage) {
  const tbody = table.querySelector('tbody');
  const rows = tbody.querySelectorAll('tr');
  
  updatePagination(wrapper, Array.from(rows), rowsPerPage);
}

function updatePagination(wrapper, rows, rowsPerPage) {
  const totalPages = Math.ceil(rows.length / rowsPerPage) || 1;
  const paginationContainer = wrapper.querySelector('.pagination');
  const paginationInfo = wrapper.querySelector('.pagination-info');
  
  if (!paginationContainer) return;
  
  // Clear existing pagination
  paginationContainer.innerHTML = '';
  
  // Add previous button
  const prevBtn = document.createElement('button');
  prevBtn.className = 'pagination-btn';
  prevBtn.innerHTML = '<i class="fa-solid fa-chevron-left"></i>';
  prevBtn.disabled = true;
  prevBtn.dataset.page = 'prev';
  paginationContainer.appendChild(prevBtn);
  
  // Add page buttons
  for (let i = 1; i <= Math.min(totalPages, 5); i++) {
    const btn = document.createElement('button');
    btn.className = 'pagination-btn';
    btn.textContent = i;
    btn.dataset.page = i;
    if (i === 1) btn.classList.add('active');
    paginationContainer.appendChild(btn);
  }
  
  // Add next button
  const nextBtn = document.createElement('button');
  nextBtn.className = 'pagination-btn';
  nextBtn.innerHTML = '<i class="fa-solid fa-chevron-right"></i>';
  nextBtn.disabled = totalPages <= 1;
  nextBtn.dataset.page = 'next';
  paginationContainer.appendChild(nextBtn);
  
  // Add pagination events
  paginationContainer.querySelectorAll('.pagination-btn').forEach(btn => {
    btn.addEventListener('click', function() {
      const page = this.dataset.page;
      const currentPage = paginationContainer.querySelector('.pagination-btn.active')?.dataset.page || '1';
      let newPage = currentPage;
      
      if (page === 'prev' && currentPage > 1) {
        newPage = parseInt(currentPage) - 1;
      } else if (page === 'next' && currentPage < totalPages) {
        newPage = parseInt(currentPage) + 1;
      } else if (!isNaN(page)) {
        newPage = parseInt(page);
      }
      
      goToPage(wrapper, table, newPage, rowsPerPage, totalPages);
    });
  });
  
  // Show current page info
  if (paginationInfo) {
    const start = 1;
    const end = Math.min(rowsPerPage, rows.length);
    paginationInfo.textContent = `Showing ${start} to ${end} of ${rows.length} entries`;
  }
  
  // Show/hide rows based on current page
  goToPage(wrapper, table, 1, rowsPerPage, totalPages);
}

function goToPage(wrapper, table, page, rowsPerPage, totalPages) {
  const tbody = table.querySelector('tbody');
  const rows = tbody.querySelectorAll('tr');
  const start = (page - 1) * rowsPerPage;
  const end = start + rowsPerPage;
  
  rows.forEach((row, index) => {
    if (index >= start && index < end) {
      row.style.display = '';
    } else {
      row.style.display = 'none';
    }
  });
  
  // Update pagination buttons
  const paginationContainer = wrapper.querySelector('.pagination');
  paginationContainer.querySelectorAll('.pagination-btn').forEach(btn => {
    btn.classList.remove('active');
    if (parseInt(btn.dataset.page) === page) {
      btn.classList.add('active');
    }
  });
  
  // Update prev/next buttons
  const prevBtn = paginationContainer.querySelector('[data-page="prev"]');
  const nextBtn = paginationContainer.querySelector('[data-page="next"]');
  prevBtn.disabled = page <= 1;
  nextBtn.disabled = page >= totalPages;
  
  // Update info
  const paginationInfo = wrapper.querySelector('.pagination-info');
  if (paginationInfo) {
    const start = (page - 1) * rowsPerPage + 1;
    const end = Math.min(page * rowsPerPage, rows.length);
    paginationInfo.textContent = `Showing ${start} to ${end} of ${rows.length} entries`;
  }
}

// ===== BULK ACTIONS =====
function initBulkActions(wrapperId) {
  const wrapper = document.getElementById(wrapperId);
  if (!wrapper) return;
  
  const selectAll = wrapper.querySelector('.select-all');
  const rowCheckboxes = wrapper.querySelectorAll('.row-checkbox');
  const bulkActions = wrapper.querySelector('.bulk-actions');
  
  if (selectAll) {
    selectAll.addEventListener('change', function() {
      rowCheckboxes.forEach(cb => cb.checked = this.checked);
      updateBulkActionsVisibility(bulkActions, rowCheckboxes);
    });
  }
  
  rowCheckboxes.forEach(cb => {
    cb.addEventListener('change', function() {
      updateBulkActionsVisibility(bulkActions, rowCheckboxes);
    });
  });
}

function updateBulkActionsVisibility(bulkActions, checkboxes) {
  if (!bulkActions) return;
  
  const checkedCount = Array.from(checkboxes).filter(cb => cb.checked).length;
  
  if (checkedCount > 0) {
    bulkActions.classList.remove('hidden');
    const countEl = bulkActions.querySelector('.selected-count');
    if (countEl) countEl.textContent = checkedCount;
  } else {
    bulkActions.classList.add('hidden');
  }
}

function getSelectedRows(tableId) {
  const table = document.getElementById(tableId);
  if (!table) return [];
  
  const checked = table.querySelectorAll('.row-checkbox:checked');
  return Array.from(checked).map(cb => {
    return cb.closest('tr');
  });
}