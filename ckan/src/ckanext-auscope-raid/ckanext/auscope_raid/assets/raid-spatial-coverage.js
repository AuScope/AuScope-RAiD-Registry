this.ckan.module('raid-spatial-coverage', function ($) {
  'use strict';

  return {
    initialize: function () {
      this.el.on('auscope-composite:rows-reindexed.raidSpatial', (_event, detail) => {
        this.composite = detail.instance;
        detail.row.each((_index, element) => this._refresh($(element)));
      });
      this.el.on('click.raidSpatial', '[data-location-move]', (event) => this._move($(event.currentTarget)));
      this.el.on('click.raidSpatial', '[data-place-add]', (event) => this._addPlace($(event.currentTarget)));
      this.el.on('click.raidSpatial', '[data-place-remove]', (event) => {
        const button = $(event.currentTarget);
        const editor = button.closest('[data-place-editor]');
        button.closest('[data-place-row]').remove();
        editor.find('[data-place-add]').trigger('focus');
      });
      this.el.on('change.raidSpatial', '[data-location-value]', (event) => {
        const picker = $(event.target).closest('.auscope-core-geographic-location-picker');
        const output = (key) => picker.find(`[data-location-output="${key}"]`);
        const label = output('label');
        const context = [label.val(), output('region').val(), output('country').val()];
        label.val([...new Set(context.filter(Boolean))].join(', '));
        label.trigger('change');
      });
    },

    teardown: function () {
      this.el.off('.raidSpatial');
    },

    _refresh: function (row) {
      const order = row.find('[data-location-order]');
      order.insertBefore(row.find('[data-composite-remove]').first());
      order.find('[data-location-move="up"]').prop('disabled', !row.prev().length);
      order.find('[data-location-move="down"]').prop('disabled', !row.next().length);
    },

    _move: function (button) {
      if (!this.composite) return;
      const row = button.closest('[data-composite-row]');
      if (button.attr('data-location-move') === 'up') {
        row.insertBefore(row.prev());
      } else {
        row.insertAfter(row.next());
      }
      this.composite._reindexRows();
      (button.prop('disabled') ? row.find('[data-composite-toggle]') : button).trigger('focus');
    },

    _addPlace: function (button) {
      const editor = button.closest('[data-place-editor]');
      const marker = editor.find('[data-place-marker]').attr('name');
      const prefix = marker.slice(0, -'0-text'.length);
      const rows = editor.find('[data-place-rows]');
      const indices = rows.find('[data-place-text]').map((_index, input) => (
        Number(input.name.slice(prefix.length, -'-text'.length))
      )).get();
      const index = Math.max(0, ...indices) + 1;
      const place = $(editor.find('[data-place-template]').html().replace(/__place__/g, index));
      // Composite reindexes live inputs, so a moved row's template can still
      // carry its original index. Use the current marker to name new inputs.
      const name = `${prefix}${index}-text`;
      place.find('[data-place-text]').attr({name, id: `field-${name}`});
      place.find('label').attr('for', `field-${name}`);
      rows.append(place);
      place.find('[data-place-text]').trigger('focus');
    }
  };
});
