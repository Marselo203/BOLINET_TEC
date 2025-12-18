/**
 * Advanced Select Component
 * Provides searchable dropdown with AJAX support and create new option
 */

class AdvancedSelect {
    constructor(element, options = {}) {
        this.element = element;
        this.options = {
            searchUrl: element.dataset.searchUrl || null,
            createUrl: element.dataset.createUrl || null,
            placeholder: element.dataset.placeholder || 'Buscar...',
            minChars: 1,
            debounceDelay: 300,
            ...options
        };

        this.isOpen = false;
        this.selectedIndex = -1;
        this.searchTimeout = null;
        this.cache = new Map();

        this.init();
    }

    init() {
        // Hide original select
        this.element.style.display = 'none';

        // Create custom dropdown
        this.createDropdown();

        // Attach event listeners
        this.attachEvents();

        // Set initial value
        this.updateDisplay();
    }

    createDropdown() {
        const wrapper = document.createElement('div');
        wrapper.className = 'advanced-select-wrapper';

        // Display box
        const display = document.createElement('div');
        display.className = 'advanced-select-display';
        display.innerHTML = `
            <span class="advanced-select-value">${this.getSelectedText()}</span>
            <span class="advanced-select-arrow">▼</span>
        `;

        // Dropdown container
        const dropdown = document.createElement('div');
        dropdown.className = 'advanced-select-dropdown';
        dropdown.style.display = 'none';

        // Search input
        const searchBox = document.createElement('div');
        searchBox.className = 'advanced-select-search';
        searchBox.innerHTML = `
            <input type="text" 
                   class="advanced-select-search-input" 
                   placeholder="${this.options.placeholder}"
                   autocomplete="off">
        `;

        // Results container
        const results = document.createElement('div');
        results.className = 'advanced-select-results';

        // Create new button (if createUrl provided)
        if (this.options.createUrl) {
            const createBtn = document.createElement('button');
            createBtn.type = 'button';
            createBtn.className = 'advanced-select-create-btn';
            createBtn.innerHTML = '<span class="icon">+</span> Crear nuevo';
            searchBox.appendChild(createBtn);
            this.createBtn = createBtn;
        }

        dropdown.appendChild(searchBox);
        dropdown.appendChild(results);

        wrapper.appendChild(display);
        wrapper.appendChild(dropdown);

        // Insert after original select
        this.element.parentNode.insertBefore(wrapper, this.element.nextSibling);

        // Store references
        this.wrapper = wrapper;
        this.display = display;
        this.dropdown = dropdown;
        this.searchInput = searchBox.querySelector('.advanced-select-search-input');
        this.resultsContainer = results;
    }

    attachEvents() {
        // Toggle dropdown
        this.display.addEventListener('click', () => this.toggle());

        // Search input
        this.searchInput.addEventListener('input', (e) => {
            this.handleSearch(e.target.value);
        });

        // Keyboard navigation
        this.searchInput.addEventListener('keydown', (e) => {
            this.handleKeyboard(e);
        });

        // Create new button
        if (this.createBtn) {
            this.createBtn.addEventListener('click', () => {
                this.openCreateModal();
            });
        }

        // Click outside to close
        document.addEventListener('click', (e) => {
            if (!this.wrapper.contains(e.target)) {
                this.close();
            }
        });
    }

    toggle() {
        if (this.isOpen) {
            this.close();
        } else {
            this.open();
        }
    }

    open() {
        this.isOpen = true;
        this.dropdown.style.display = 'block';
        this.searchInput.focus();
        this.loadOptions();
    }

    close() {
        this.isOpen = false;
        this.dropdown.style.display = 'none';
        this.searchInput.value = '';
        this.selectedIndex = -1;
    }

    loadOptions(query = '') {
        if (this.options.searchUrl && query.length >= this.options.minChars) {
            // AJAX search
            this.searchAjax(query);
        } else {
            // Load from original select options
            this.renderLocalOptions(query);
        }
    }

    renderLocalOptions(query = '') {
        const options = Array.from(this.element.options);
        const filtered = options.filter(opt => {
            if (!opt.value) return false; // Skip empty option
            const text = opt.textContent.toLowerCase();
            return text.includes(query.toLowerCase());
        });

        this.renderResults(filtered.map(opt => ({
            id: opt.value,
            text: opt.textContent
        })));
    }

    searchAjax(query) {
        // Check cache first
        if (this.cache.has(query)) {
            this.renderResults(this.cache.get(query));
            return;
        }

        // Show loading
        this.resultsContainer.innerHTML = '<div class="advanced-select-loading">Buscando...</div>';

        // Fetch results
        const url = `${this.options.searchUrl}?q=${encodeURIComponent(query)}`;
        fetch(url)
            .then(response => response.json())
            .then(data => {
                this.cache.set(query, data.results || data);
                this.renderResults(data.results || data);
            })
            .catch(error => {
                console.error('Search error:', error);
                this.resultsContainer.innerHTML = '<div class="advanced-select-error">Error al buscar</div>';
            });
    }

    renderResults(results) {
        if (results.length === 0) {
            this.resultsContainer.innerHTML = '<div class="advanced-select-empty">No se encontraron resultados</div>';
            return;
        }

        const html = results.map((item, index) => `
            <div class="advanced-select-option" 
                 data-value="${item.id}" 
                 data-index="${index}">
                ${item.text}
            </div>
        `).join('');

        this.resultsContainer.innerHTML = html;

        // Attach click events
        this.resultsContainer.querySelectorAll('.advanced-select-option').forEach(opt => {
            opt.addEventListener('click', () => {
                this.selectOption(opt.dataset.value, opt.textContent);
            });

            opt.addEventListener('mouseenter', () => {
                this.highlightOption(parseInt(opt.dataset.index));
            });
        });
    }

    selectOption(value, text) {
        this.element.value = value;
        this.element.dispatchEvent(new Event('change', { bubbles: true }));
        this.updateDisplay(text);
        this.close();
    }

    updateDisplay(text = null) {
        const displayText = text || this.getSelectedText();
        this.display.querySelector('.advanced-select-value').textContent = displayText;
    }

    getSelectedText() {
        const selected = this.element.options[this.element.selectedIndex];
        return selected ? selected.textContent : this.options.placeholder;
    }

    handleSearch(query) {
        clearTimeout(this.searchTimeout);
        this.searchTimeout = setTimeout(() => {
            this.loadOptions(query);
        }, this.options.debounceDelay);
    }

    handleKeyboard(e) {
        const options = this.resultsContainer.querySelectorAll('.advanced-select-option');

        switch (e.key) {
            case 'ArrowDown':
                e.preventDefault();
                this.selectedIndex = Math.min(this.selectedIndex + 1, options.length - 1);
                this.highlightOption(this.selectedIndex);
                break;

            case 'ArrowUp':
                e.preventDefault();
                this.selectedIndex = Math.max(this.selectedIndex - 1, 0);
                this.highlightOption(this.selectedIndex);
                break;

            case 'Enter':
                e.preventDefault();
                if (this.selectedIndex >= 0 && options[this.selectedIndex]) {
                    const opt = options[this.selectedIndex];
                    this.selectOption(opt.dataset.value, opt.textContent);
                }
                break;

            case 'Escape':
                e.preventDefault();
                this.close();
                break;
        }
    }

    highlightOption(index) {
        const options = this.resultsContainer.querySelectorAll('.advanced-select-option');
        options.forEach((opt, i) => {
            opt.classList.toggle('highlighted', i === index);
        });

        // Scroll into view
        if (options[index]) {
            options[index].scrollIntoView({ block: 'nearest' });
        }
    }

    openCreateModal() {
        if (!this.options.createUrl) return;

        window.ModalCRUD.open(
            this.options.createUrl,
            'Crear Nuevo',
            (data) => {
                // Add new option to select
                const option = new Option(data.text, data.id, true, true);
                this.element.add(option);
                this.updateDisplay(data.text);

                // Clear cache
                this.cache.clear();
            }
        );
    }

    // Public method to refresh options
    refresh() {
        this.cache.clear();
        this.loadOptions();
    }

    // Public method to set value
    setValue(value, text) {
        this.selectOption(value, text);
    }
}

// Auto-initialize all advanced selects
document.addEventListener('DOMContentLoaded', () => {
    document.querySelectorAll('.advanced-select').forEach(select => {
        new AdvancedSelect(select);
    });
});

// Export for use in modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = AdvancedSelect;
}
