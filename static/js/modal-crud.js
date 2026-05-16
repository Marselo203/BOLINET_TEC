/**
 * Modal CRUD Component
 * Handles modal dialogs for creating/editing records
 */

class ModalCRUD {
    constructor() {
        this.modal = null;
        this.currentCallback = null;
        this.init();
    }

    init() {
        // Create modal container if it doesn't exist
        if (!document.getElementById('modal-crud-container')) {
            this.createModalContainer();
        } else {
            this.modal = document.getElementById('modal-crud-container');
        }

        this.attachEvents();
    }

    createModalContainer() {
        const modalHTML = `
            <div id="modal-crud-container" class="modal-crud" style="display: none;">
                <div class="modal-crud-overlay"></div>
                <div class="modal-crud-dialog">
                    <div class="modal-crud-header">
                        <h3 id="modal-crud-title">Modal</h3>
                        <button type="button" class="modal-crud-close" aria-label="Cerrar">
                            <span aria-hidden="true">&times;</span>
                        </button>
                    </div>
                    <div class="modal-crud-body" id="modal-crud-body">
                        <!-- Content loaded here -->
                    </div>
                    <div class="modal-crud-footer" id="modal-crud-footer" style="display: none;">
                        <button type="button" class="btn btn-secondary modal-crud-cancel">Cancelar</button>
                        <button type="button" class="btn btn-primary modal-crud-submit">Guardar</button>
                    </div>
                </div>
            </div>
        `;

        document.body.insertAdjacentHTML('beforeend', modalHTML);
        this.modal = document.getElementById('modal-crud-container');
    }

    attachEvents() {
        // Close button
        this.modal.querySelector('.modal-crud-close').addEventListener('click', () => {
            this.close();
        });

        // Cancel button
        this.modal.querySelector('.modal-crud-cancel').addEventListener('click', () => {
            this.close();
        });

        // Overlay click
        this.modal.querySelector('.modal-crud-overlay').addEventListener('click', () => {
            this.close();
        });

        // Escape key
        document.addEventListener('keydown', (e) => {
            if (e.key === 'Escape' && this.isOpen()) {
                this.close();
            }
        });
    }

    open(url, title, onSuccess = null, options = {}) {
        this.currentCallback = onSuccess;

        // Set title
        document.getElementById('modal-crud-title').textContent = title;

        // Show loading
        this.showLoading();

        // Show modal
        this.modal.style.display = 'block';
        document.body.style.overflow = 'hidden';

        // Load content
        this.loadContent(url, options);
    }

    loadContent(url, options = {}) {
        const fetchOptions = {
            method: 'GET',
            headers: {
                'X-Requested-With': 'XMLHttpRequest'
            }
        };

        fetch(url, fetchOptions)
            .then(response => {
                if (!response.ok) {
                    throw new Error(`HTTP error! status: ${response.status}`);
                }
                return response.text();
            })
            .then(html => {
                this.renderContent(html);
            })
            .catch(error => {
                console.error('Error loading modal content:', error);
                this.showError('Error al cargar el formulario. Por favor, intente nuevamente.');
            });
    }

    renderContent(html) {
        const body = document.getElementById('modal-crud-body');
        body.innerHTML = html;

        // Find form in content
        const form = body.querySelector('form');
        if (form) {
            this.attachFormEvents(form);
        }
    }

    attachFormEvents(form) {
        form.addEventListener('submit', (e) => {
            e.preventDefault();
            this.submitForm(form);
        });

        // Auto-focus first input
        const firstInput = form.querySelector('input:not([type="hidden"]), select, textarea');
        if (firstInput) {
            setTimeout(() => firstInput.focus(), 100);
        }
    }

    submitForm(form) {
        // Show loading
        this.showLoading('Guardando...');

        const formData = new FormData(form);
        const url = form.action || form.dataset.action;

        fetch(url, {
            method: 'POST',
            body: formData,
            headers: {
                'X-Requested-With': 'XMLHttpRequest',
                'X-CSRFToken': this.getCSRFToken()
            }
        })
            .then(response => response.json())
            .then(data => {
                if (data.success) {
                    this.handleSuccess(data);
                } else {
                    this.handleErrors(data.errors || {}, data.message);
                }
            })
            .catch(error => {
                console.error('Form submission error:', error);
                this.showError('Error al guardar. Por favor, intente nuevamente.');
            });
    }

    handleSuccess(data) {
        // Show success message
        this.showMessage(data.message || 'Guardado exitosamente', 'success');

        // Call callback if provided
        if (this.currentCallback) {
            this.currentCallback(data);
        }

        // Close modal after short delay
        setTimeout(() => {
            this.close();
        }, 800);
    }

    handleErrors(errors, message = null) {
        const body = document.getElementById('modal-crud-body');

        // Clear previous errors
        body.querySelectorAll('.error-message').forEach(el => el.remove());
        body.querySelectorAll('.is-invalid').forEach(el => el.classList.remove('is-invalid'));

        // Show general error message
        if (message) {
            this.showMessage(message, 'error');
        }

        // Show field-specific errors
        Object.keys(errors).forEach(fieldName => {
            const field = body.querySelector(`[name="${fieldName}"]`);
            if (field) {
                field.classList.add('is-invalid');

                const errorDiv = document.createElement('div');
                errorDiv.className = 'error-message text-danger';
                errorDiv.textContent = Array.isArray(errors[fieldName])
                    ? errors[fieldName].join(', ')
                    : errors[fieldName];

                field.parentNode.appendChild(errorDiv);
            }
        });
    }

    showLoading(message = 'Cargando...') {
        const body = document.getElementById('modal-crud-body');
        body.innerHTML = `
            <div class="modal-loading">
                <div class="spinner"></div>
                <p>${message}</p>
            </div>
        `;
    }

    showError(message) {
        const body = document.getElementById('modal-crud-body');
        body.innerHTML = `
            <div class="alert alert-danger">
                <strong>Error:</strong> ${message}
            </div>
        `;
    }

    showMessage(message, type = 'info') {
        const body = document.getElementById('modal-crud-body');
        const alertDiv = document.createElement('div');
        alertDiv.className = `alert alert-${type === 'success' ? 'success' : 'danger'} modal-message`;
        alertDiv.textContent = message;

        body.insertBefore(alertDiv, body.firstChild);

        // Auto-remove after 3 seconds
        setTimeout(() => {
            alertDiv.remove();
        }, 3000);
    }

    close() {
        this.modal.style.display = 'none';
        document.body.style.overflow = '';
        this.currentCallback = null;

        // Clear content
        setTimeout(() => {
            document.getElementById('modal-crud-body').innerHTML = '';
        }, 300);
    }

    isOpen() {
        return this.modal.style.display === 'block';
    }

    getCSRFToken() {
        const token = document.querySelector('[name=csrfmiddlewaretoken]');
        return token ? token.value : '';
    }
}

// Create global instance
window.ModalCRUD = new ModalCRUD();

// Helper function for easy access
window.openModal = (url, title, onSuccess) => {
    window.ModalCRUD.open(url, title, onSuccess);
};

// Export for use in modules
if (typeof module !== 'undefined' && module.exports) {
    module.exports = ModalCRUD;
}
