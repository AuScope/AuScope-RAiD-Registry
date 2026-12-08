/* global ckan */
(function () {
  'use strict';

  function raid(value) {
    const match = value.match(/^(?:(?:https?:\/\/)?(?:www\.)?(?:raid\.org|doi\.org|dx\.doi\.org|(?:hdl\.)?handle\.net)\/)?(10\.\d+\/[a-z0-9]+)$/i);
    return match ? 'https://raid.org/' + match[1].toLowerCase() : '';
  }

  function input(row, name) {
    return row.querySelector('[data-composite-subfield="' + name + '"] :is(input, select)[name]');
  }

  function text(element, value) {
    if (element) element.textContent = value;
  }

  ckan.module('raid-relationships', function ($) {
    return {
      initialize: function () {
        this.root = this.el[0];
        this.layout = this.root.dataset.layout;
        this.state = new WeakMap();
        this.messages = this.root.dataset;
        this.group = this.root.closest('.auscope-core-form-group');
        if (this.group) {
          this.count = document.createElement('span');
          this.count.className = 'raid-relationships__count';
          this.group.querySelector('summary').append(this.count);
        }
        this.el.on('input.raidRelationships change.raidRelationships', '[data-composite-row] :input',
          (event) => this.changed(event.target, event.type));
        this.el.on('click.raidRelationships',
          '[data-raid-result], [data-composite-toggle]',
          (event) => this.clicked(event.currentTarget));
        this.el.on('auscope-pid:change.raidRelationships', () => this.refresh());
        this.el.on('keydown.raidRelationships', '[data-raid-search], [data-raid-result]',
          (event) => this.searchKeydown(event));
        this.el.on('auscope-composite:row-added.raidRelationships auscope-composite:rows-reindexed.raidRelationships', () => this.refresh());
        this.refresh();
      },

      teardown: function () {
        this.el.off('.raidRelationships');
        if (this.count) this.count.remove();
      },

      rowState: function (row) {
        if (!this.state.has(row)) this.state.set(row, {});
        return this.state.get(row);
      },

      changed: function (control, eventType) {
        const row = control.closest('[data-composite-row]');
        const state = this.rowState(row);
        if (control.matches('[data-raid-search]')) {
          if (eventType === 'input') {
            this.clearSearch(row, state);
            if (control.value.trim().length >= 2) {
              state.searchTimer = setTimeout(() => {
                if (row.isConnected) this.search(row);
              }, 300);
            }
          }
          return;
        }
        const scheme = input(row, 'scheme');
        if (control === scheme && eventType !== 'change') return;
        if (control === input(row, 'id') || control === scheme ||
            control === input(row, 'url')) {
          state.edited = true;
          const value = control.value.trim();
          if (this.layout === 'activity') {
            state.selected = null;
            state.hydrated = false;
            if (eventType === 'change' && raid(value)) control.value = raid(value);
          }
        }
        this.refresh();
      },

      refresh: function () {
        const rows = Array.from(this.root.querySelectorAll('[data-composite-rows] > [data-composite-row]'));
        if (this.count) this.count.textContent = ' (' + rows.length + ')';
        const seen = new Map();
        rows.forEach((row, index) => {
          const parsed = this.updateRow(row);
          let key = parsed.key;
          if (this.layout === 'activity' && !input(row, 'type').value) key = '';
          if (key && seen.has(key)) {
            text(row.querySelector('[data-raid-problem]'),
              this.messages.duplicate.replace('{row}', seen.get(key)));
          } else if (key) seen.set(key, index + 1);
        });
      },

      updateRow: function (row) {
        const state = this.rowState(row);
        const identifier = input(row, this.layout === 'website' ? 'url' : 'id');
        const value = identifier.value.trim();
        let href = '';
        let key = '';
        let problem = '';
        if (this.layout === 'resource') {
          const parsed = ckan.auscopePid.resource(value, input(row, 'scheme').value);
          href = parsed?.href || '';
          key = ckan.auscopePid.resourceKey(parsed);
          problem = this.messages.invalidResource;
        } else if (this.layout === 'website') {
          const parsed = ckan.auscopePid.website(value);
          href = parsed ? parsed.href : '';
          key = href;
          problem = this.messages.invalidWebsite;
        } else if (this.layout === 'activity') {
          href = raid(value);
          const relation = input(row, 'type');
          key = href ? JSON.stringify([href, relation.value]) : '';
          problem = this.messages.invalidRaid;
          if (href && href === raid(this.root.dataset.ownId || '')) {
            problem = this.messages.selfReference;
          }
          text(row.querySelector('[data-raid-direction]'), relation.selectedOptions[0]?.dataset.direction || '');
          const selected = row.querySelector('[data-raid-selected]');
          selected.hidden = !state.selected;
          text(selected, state.selected ? state.selected.title + ' · ' + state.selected.id : '');
        }
        const selfReference = problem === this.messages.selfReference;
        const invalid = state.edited && value && (!href || selfReference);
        identifier.setCustomValidity(invalid ? problem : '');
        if (invalid) identifier.setAttribute('aria-invalid', 'true');
        else identifier.removeAttribute('aria-invalid');
        text(row.querySelector('[data-raid-problem]'), invalid ? problem : '');
        const link = row.querySelector('[data-raid-external]');
        if (link) {
          link.hidden = !href;
          if (href) link.href = href;
          else link.removeAttribute('href');
        }
        const title = row.querySelector('[data-composite-row-title]');
        if (title) {
          const resourceTitle = input(row, 'title')?.value.trim();
          const displayTitle = resourceTitle || state.selected?.title;
          const type = input(row, 'type').selectedOptions[0];
          const details = [type?.value ? type.textContent : ''];
          if (this.layout === 'resource') {
            row.querySelectorAll('[data-composite-subfield="categories"] input:checked')
              .forEach((category) => details.push(category.nextElementSibling.textContent));
          }
          if (displayTitle && value) details.push(value);
          title.textContent = displayTitle || value ||
            this.root.querySelector('[data-module-field-label]').dataset.moduleFieldLabel + ' ' + row.dataset.rowIndex;
          text(row.querySelector('[data-raid-card-detail]'), details.filter(Boolean).join(' · '));
        }
        return {href, key};
      },

      clicked: function (button) {
        const row = button.closest('[data-composite-row]');
        const state = this.rowState(row);
        if (button.hasAttribute('data-raid-result')) {
          if (!button.dataset.id || button.disabled) return;
          this.selectActivity(row, {id: button.dataset.id, title: button.dataset.title});
          this.clearSearch(row, state);
          input(row, 'id').focus();
        }
        if (button.hasAttribute('data-composite-toggle') && this.layout === 'activity' &&
            button.getAttribute('aria-expanded') === 'true' && !state.hydrated) this.hydrate(row);
      },

      request: async function (endpoint, params) {
        const url = new URL(endpoint, window.location.origin);
        Object.entries(params).forEach(([key, value]) => url.searchParams.set(key, value));
        const response = await fetch(url, {headers: {'Accept': 'application/json'}});
        if (!response.ok) throw new Error(String(response.status));
        return response.json();
      },

      selectActivity: function (row, item) {
        const state = this.rowState(row);
        state.selected = item;
        state.edited = true;
        state.hydrated = true;
        input(row, 'id').value = item.id;
        this.refresh();
      },

      clearSearch: function (row, state) {
        clearTimeout(state.searchTimer);
        state.searchRequest = null;
        const results = row.querySelector('[data-raid-results]');
        results.replaceChildren();
        results.hidden = true;
        text(row.querySelector('[data-raid-search-status]'), '');
      },

      searchKeydown: function (event) {
        const row = event.target.closest('[data-composite-row]');
        const field = row.querySelector('[data-raid-search]');
        if (event.key === 'Escape') {
          event.preventDefault();
          this.clearSearch(row, this.rowState(row));
          field.focus();
        } else if (event.key === 'Enter' && event.target === field) {
          event.preventDefault();
          this.search(row);
        } else if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
          const options = Array.from(row.querySelectorAll('[data-raid-result]:enabled'));
          if (!options.length) return;
          event.preventDefault();
          const current = options.indexOf(event.target);
          if (event.key === 'ArrowDown') options[Math.min(current + 1, options.length - 1)].focus();
          else (options[current - 1] || field).focus();
        }
      },

      search: async function (row) {
        const state = this.rowState(row);
        this.clearSearch(row, state);
        const query = row.querySelector('[data-raid-search]').value.trim();
        const status = row.querySelector('[data-raid-search-status]');
        if (query.length < 2) {
          text(status, this.messages.shortQuery);
          return;
        }
        const request = {};
        state.searchRequest = request;
        text(status, this.messages.looking);
        try {
          const payload = await this.request(this.root.dataset.searchUrl, {q: query, package_id: this.root.dataset.packageId});
          if (state.searchRequest !== request) return;
          const list = row.querySelector('[data-raid-results]');
          payload.results.forEach((item) => {
            const li = document.createElement('li');
            const button = document.createElement('button');
            button.type = 'button';
            button.className = 'btn raid-activity-search__result';
            button.dataset.raidResult = '';
            button.disabled = item.registration_status !== 'registered' || !item.id ||
              item.id === raid((this.root.dataset.ownId || '').trim());
            button.dataset.id = item.id || '';
            button.dataset.title = item.title;
            const name = document.createElement('span');
            name.className = 'auscope-core-vocabulary-picker__result-name';
            name.textContent = item.title;
            const status = document.createElement('span');
            status.className = 'raid-activity-search__badge';
            status.textContent = item.registration_status === 'registered' ?
              this.messages.registered : this.messages.unregistered;
            button.setAttribute('aria-label', [item.title, status.textContent, item.id].filter(Boolean).join(', '));
            button.append(name, status);
            if (item.id) {
              const detail = document.createElement('span');
              detail.className = 'auscope-core-vocabulary-picker__result-detail';
              detail.textContent = item.id;
              button.append(detail);
            }
            li.append(button);
            list.append(li);
          });
          list.hidden = !list.children.length;
          text(status, list.hidden ? this.messages.noActivities : this.messages.found.replace('{count}', list.children.length));
        } catch (_) {
          if (state.searchRequest === request) text(status, this.messages.searchFailed);
        }
      },

      hydrate: async function (row) {
        const state = this.rowState(row);
        const value = raid(input(row, 'id').value.trim());
        if (!value) return;
        state.hydrated = true;
        try {
          const payload = await this.request(this.root.dataset.searchUrl, {q: value, package_id: this.root.dataset.packageId});
          if (!state.hydrated || state.selected || raid(input(row, 'id').value.trim()) !== value) return;
          state.selected = payload.results.find((item) =>
            item.id === value && item.registration_status === 'registered');
          this.refresh();
        } catch (_) {
          state.hydrated = false;
        }
      }
    };
  });
}());
