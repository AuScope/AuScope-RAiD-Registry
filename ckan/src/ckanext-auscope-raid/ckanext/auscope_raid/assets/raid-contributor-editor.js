this.ckan.module('raid-contributor-editor', function ($) {
  'use strict';
  let roleControlCount = 0;

  return {
    options: {
      leaderLabel: 'Leader', contactLabel: 'Contact', emailEndpoint: '', packageId: '',
      defaultOrcidHost: 'orcid.org', replaceMessage: ''
    },

    initialize: function () {
      this.composite = this.el.find('[data-module~="auscope-composite"]');
      this.el.on('auscope-composite:rows-reindexed.raidContributors', (_event, detail) => {
        this.rowsModule = detail.instance;
        this._refresh();
      });
      this.el.on('auscope-composite:row-added.raidContributors', (_event, detail) => {
        detail.row.find('[data-contributor-search] .select2-selection:visible').trigger('focus');
      });
      this.el.on('auscope-composite:row-removed.raidContributors', (_event, detail) => {
        const roles = detail.row.find('[data-contributor-roles]');
        if (roles.data('select2')) roles.select2('destroy');
      });
      this.el.on('auscope:contributor-name.raidContributors', (event, name) => {
        const row = $(event.target).closest('[data-composite-row]');
        row.data('researcherName', name);
        this._summarize(row);
      });
      this.el.on('auscope:contributor-before-change.raidContributors', (event, pid) => {
        const row = $(event.target).closest('[data-composite-row]');
        const previous = row.find('[data-raid-details-pid]').val();
        const hasDetails = this._personFields(row).get().some((field) => field.value.trim());
        if (previous && this._pidKey(previous) !== this._pidKey(pid) &&
            hasDetails && !window.confirm(this.options.replaceMessage)) {
          event.preventDefault();
        }
      });
      this.el.on('auscope:contributor-selected.raidContributors', (event, profile) => {
        const row = $(event.target).closest('[data-composite-row]');
        this._bindDetails(row);
        const name = row.find('[data-raid-contributor-name]');
        if (profile.name && !name.val()) {
          name.val(profile.name.slice(0, 200));
          this._setNameSource(row, 'orcid');
        }
        this._summarize(row);
      });
      this.el.on('change.raidContributors', '[data-contributor-input]', (event) => {
        this._bindDetails($(event.target).closest('[data-composite-row]'));
      });
      this.el.on('input.raidContributors', '[data-raid-contributor-name]', (event) => {
        const input = $(event.currentTarget);
        this._setNameSource(input.closest('[data-composite-row]'), input.val() ? 'manual' : '');
      });
      this.el.on('click.raidContributors', '[data-raid-import-email]', this._importEmail.bind(this));
      this.el.on('input.raidContributors change.raidContributors', ':input', (event) => {
        this._summarize($(event.target).closest('[data-composite-row]'));
      });
      this.el.on('click.raidContributors', '[data-position-add]', this._addPosition.bind(this));
      this.el.on('click.raidContributors', '[data-position-remove]', this._removePosition.bind(this));
      this.el.on('click.raidContributors', '[data-contributor-move]', this._moveContributor.bind(this));
      if (!this.composite.hasClass('has-error')) {
        this.composite.find('[data-composite-row]').each(function () {
          const row = $(this);
          row.find('[data-composite-toggle]').attr('aria-expanded', 'false');
          row.find('[data-composite-content]').prop('hidden', true);
        });
      }
      this._refresh();
    },

    teardown: function () {
      this.el.off('.raidContributors');
    },

    _pidKey: function (value) {
      const input = value.trim().toLowerCase().replace(/^https?:\/\//, '').replace(/\/$/, '');
      if (input.startsWith('isni.org/')) return input.replace('isni.org/isni/', 'isni.org/');
      return (input.includes('/') ? input : this.options.defaultOrcidHost + '/' + input)
        .replaceAll('-', '');
    },

    _setNameSource: function (row, source) {
      row.find('[data-raid-name-source]').val(source);
      const origin = row.find('[data-raid-name-origin]');
      origin.text(source ? origin.attr('data-' + source) : '');
    },

    _personFields: function (row) {
      return row.find('[data-raid-contributor-name], [data-raid-contributor-email], [name$="-contributor_honoury_title"]');
    },

    _bindDetails: function (row) {
      const marker = row.find('[data-raid-details-pid]');
      const pid = row.find('[data-contributor-input]').val() || '';
      if (marker.val() && this._pidKey(marker.val()) !== this._pidKey(pid)) {
        this._personFields(row).val('');
        this._setNameSource(row, '');
        row.find('[data-raid-email-status]').text('');
      }
      marker.val(pid);
      this._updateEmailAction(row, pid);
      this._summarize(row);
    },

    _updateEmailAction: function (row, pid) {
      const isOrcid = /^(?:https?:\/\/)?(?:(?:sandbox\.)?orcid\.org\/)?(?:\d{4}-?){3}\d{3}[\dx]\/?$/i.test(pid.trim());
      row.find('[data-raid-import-email]').prop('hidden', !isOrcid);
    },

    _importEmail: function (event) {
      const button = $(event.currentTarget);
      const row = button.closest('[data-composite-row]');
      const pidInput = row.find('[data-contributor-input]');
      const email = row.find('[data-raid-contributor-email]');
      const status = row.find('[data-raid-email-status]');
      const pid = pidInput.val();
      const prior = email.val();
      const owner = this.el.closest('form').find('[name="owner_org"]').val();
      button.prop('disabled', true);
      status.text(status.attr('data-loading'));
      $.getJSON(this.options.emailEndpoint, {
        id: pid, package_id: this.options.packageId, owner_org: owner
      }).done(function (result) {
        if (pidInput.val() !== pid || email.val() !== prior) return;
        if (result.email) email.val(result.email);
        status.text(status.attr(result.email ? 'data-imported' : 'data-missing'));
      }).fail(function () {
        if (pidInput.val() === pid) status.text(status.attr('data-unavailable'));
      }).always(function () {
        button.prop('disabled', false);
      });
    },

    _refresh: function () {
      const rows = this.composite.find('[data-composite-rows] > [data-composite-row]');
      rows.each((index, element) => {
        const row = $(element);
        const order = row.find('.raid-contributor-order');
        const remove = row.find('[data-composite-remove]');
        if (order.next()[0] !== remove[0]) order.insertBefore(remove);
        row.find('[data-contributor-move="up"]').prop('disabled', index === 0);
        row.find('[data-contributor-move="down"]').prop('disabled', index === rows.length - 1);
        this._mountRoles(row.find('[data-contributor-roles]'));
        this._updateEmailAction(row, row.find('[data-contributor-input]').val() || '');
        this._summarize(row);
      });
    },

    _mountRoles: function (roles) {
      if (!roles.length || !$.fn.select2) return;
      if (!roles.data('select2')) {
        // Select2's generated IDs stay unique when Composite reindexes the form.
        const inputId = roles.attr('id');
        roles.attr('id', 'raid-role-picker-' + (++roleControlCount));
        const compactForm = roles.closest('.auscope-core-form-compact');
        roles.select2({
          width: '100%',
          placeholder: roles.attr('data-placeholder'),
          dropdownParent: compactForm.length ? compactForm : undefined
        });
        roles.attr('id', inputId);
      }
      roles.next('.select2-container').find('.select2-selection, .select2-search__field')
        .attr('aria-labelledby', roles.attr('aria-labelledby'));
    },

    _summarize: function (row) {
      const title = row.find('[data-composite-row-title]');
      const pid = row.find('[data-contributor-input]').val();
      row.find('[data-raid-import-email]').prop('hidden', !this.options.emailEndpoint ||
        !pid || this._pidKey(pid).startsWith('isni.org/'));
      if (!pid) {
        const label = this.composite.attr('data-module-field-label');
        title.text(label + ' ' + (row.attr('data-row-index') || ''));
        return;
      }
      const now = new Date();
      const today = [now.getFullYear(), now.getMonth() + 1, now.getDate()]
        .map((part) => String(part).padStart(2, '0')).join('-');
      const positions = row.find('[data-position-row]').get().map((element) => {
        const position = $(element);
        return {
          label: position.find('[data-position-field="id"] option:selected[value!=""]').text().trim(),
          start: position.find('[data-position-field="startDate"]').val(),
          end: position.find('[data-position-field="endDate"]').val()
        };
      }).filter((position) => position.label && position.start <= today &&
        (!position.end || position.end >= today.slice(0, position.end.length)));
      positions.sort((first, second) => second.start.localeCompare(first.start));
      const leader = row.find('input[name$="-leader"]:checked').length && this.options.leaderLabel;
      const contact = row.find('input[name$="-contact"]:checked').length && this.options.contactLabel;
      const name = row.find('[data-raid-contributor-name]').val() || row.data('researcherName');
      const honorific = row.find('[name$="-contributor_honoury_title"]').val();
      const heading = [honorific, name].filter(Boolean).join(' ');
      const detail = [positions[0] && positions[0].label, leader, contact]
        .filter(Boolean).join(' · ');
      title.text(heading || pid);
      if (detail) {
        title.append(' ', $('<span class="raid-contributor-summary">').text(detail));
      }
    },

    _namePositions: function (editor) {
      const outer = editor.closest('[data-composite-row]').attr('data-row-index');
      const prefix = this.composite.attr('data-module-field-name') + '-' + outer + '-position';
      editor.find('[data-position-row]').each(function (index) {
        const position = $(this);
        position.find('[data-position-field]').each(function () {
          const name = prefix + '-' + (index + 1) + '-' + this.dataset.positionField;
          this.name = name;
          this.id = 'field-' + name;
          this.setAttribute('aria-describedby', 'field-' + prefix + '-help');
          position.find('[data-position-label="' + this.dataset.positionField + '"]').attr('for', this.id);
        });
      });
    },

    _addPosition: function (event) {
      const editor = $(event.currentTarget).closest('[data-position-editor]');
      const position = editor.find('template[data-position-template]')[0].content.firstElementChild.cloneNode(true);
      editor.find('[data-position-rows]').append(position);
      this._namePositions(editor);
      position.querySelector('select').focus();
    },

    _removePosition: function (event) {
      const editor = $(event.currentTarget).closest('[data-position-editor]');
      $(event.currentTarget).closest('[data-position-row]').remove();
      this._namePositions(editor);
      this._summarize(editor.closest('[data-composite-row]'));
      editor.find('[data-position-add]').trigger('focus');
    },

    _moveContributor: function (event) {
      if (!this.rowsModule) return;
      const button = $(event.currentTarget);
      const row = button.closest('[data-composite-row]');
      if (button.attr('data-contributor-move') === 'up') {
        row.insertBefore(row.prev());
      } else {
        row.insertAfter(row.next());
      }
      this.rowsModule._reindexRows();
      (button.prop('disabled') ? row.find('[data-composite-toggle]') : button).trigger('focus');
    }
  };
});
