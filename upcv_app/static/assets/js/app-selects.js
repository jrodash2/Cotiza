(function ($) {
  'use strict';
  if (!$.fn.select2) return;

  function initSearchableSelects(root) {
    $(root).find('select[name]').not('.select2-hidden-accessible').each(function () {
      const select = this;
      const label = select.labels?.[0] || select.parentElement.querySelector('label');
      const name = label?.textContent.trim() || select.getAttribute('aria-label') ||
        select.options[0]?.text || select.name;
      const field = $(select);
      field.select2({
        width: '100%',
        minimumResultsForSearch: 0,
        dropdownParent: $(select.closest('.modal') || document.body),
        language: {
          noResults: () => 'Sin coincidencias',
          searching: () => 'Buscando…'
        }
      });
      // Riho incluye Select2 4.0.3. Los navegadores recientes necesitan
      // enfocar explícitamente la búsqueda al abrir la lista.
      field.on('select2:open', function () {
        const input = document.querySelector('.select2-container--open .select2-search__field');
        if (!input) return;
        input.placeholder = 'Escribe para buscar…';
        input.setAttribute('aria-label', 'Buscar en ' + name);
        input.focus();
      });
    });
  }

  window.initSearchableSelects = initSearchableSelects;
  initSearchableSelects(document.querySelector('.page-body'));
})(jQuery);
