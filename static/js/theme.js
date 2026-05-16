/**
 * BOLIVISIÓN — Theme Manager
 * Manages dark/light mode toggle with localStorage persistence.
 * Include this script at the TOP of <body> to prevent flash.
 */
(function () {
    'use strict';

    var STORAGE_KEY = 'bolvision_theme';

    // Apply theme immediately (before DOM render)
    function getStoredTheme() {
        try { return localStorage.getItem(STORAGE_KEY); } catch (e) { return null; }
    }

    function applyTheme(theme) {
        document.documentElement.setAttribute('data-theme', theme);
        try { localStorage.setItem(STORAGE_KEY, theme); } catch (e) { }
    }

    // Auto-apply on load
    var stored = getStoredTheme();
    if (stored === 'dark' || stored === 'light') {
        applyTheme(stored);
    } else {
        // Default to light
        applyTheme('light');
    }

    // Global toggle function
    window.toggleTheme = function () {
        var current = document.documentElement.getAttribute('data-theme') || 'light';
        var next = current === 'dark' ? 'light' : 'dark';
        applyTheme(next);
    };

    // Expose getter
    window.getCurrentTheme = function () {
        return document.documentElement.getAttribute('data-theme') || 'light';
    };
})();
