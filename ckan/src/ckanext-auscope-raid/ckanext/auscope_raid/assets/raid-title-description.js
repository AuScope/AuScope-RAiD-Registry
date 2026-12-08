ckan.module('raid-title-description', function () {
  // Match the whitespace accepted by Python's str.strip(), including NEL.
  const trimMetadata = (value) => value.replace(/^[\p{White_Space}\u001c-\u001f]+|[\p{White_Space}\u001c-\u001f]+$/gu, '');

  return {
    initialize() {
      const root = this.el[0];
      const summary = root.querySelector('#field-notes');
      const summaryLabel = summary && root.querySelector('label[for="field-notes"]');
      if (summaryLabel) {
        const indicator = document.createElement('span');
        indicator.className = 'control-required raid-summary-required';
        indicator.textContent = ' *';
        indicator.setAttribute('aria-hidden', 'true');
        summaryLabel.append(indicator);
      }
      const primaryTitle = root.querySelector('#field-title');
      if (primaryTitle) {
        primaryTitle.required = true;
        primaryTitle.after(root.querySelector('#field-title-count'), root.querySelector('#field-title-client-error'));
      }

      const reveal = (control) => {
        for (let panel = control.closest('details'); panel; panel = panel.parentElement.closest('details')) {
          panel.open = true;
        }
      };

      const refresh = () => {
        const hasDescriptions = Array.from(root.querySelectorAll('[data-raid-row-text]'))
          .some((control) => trimMetadata(control.value));
        if (summary) summary.required = hasDescriptions;

        root.querySelectorAll('[data-count-for]').forEach((counter) => {
          const control = document.getElementById(counter.dataset.countFor);
          const error = document.getElementById(control.id + '-client-error');
          const descriptions = new Set((control.getAttribute('aria-describedby') || '').split(/\s+/).filter(Boolean));
          const limit = Number(counter.dataset.limit);
          const length = Array.from(trimMetadata(control.value)).length;
          let message = '';
          if (length > limit) {
            message = root.dataset.limitMessage.replace('{limit}', limit.toLocaleString('en-US'));
          } else if (control === summary && hasDescriptions && !length) {
            message = root.dataset.primaryMessage;
          } else if (control.required && !length && (control.value || control.dataset.raidChecked)) {
            message = root.dataset.requiredMessage;
          }
          control.setCustomValidity(message);
          if (message) {
            descriptions.add(error.id);
            control.setAttribute('aria-invalid', 'true');
            control.dataset.raidClientInvalid = 'true';
          } else if (control.dataset.raidClientInvalid) {
            descriptions.delete(error.id);
            control.removeAttribute('aria-invalid');
            delete control.dataset.raidClientInvalid;
          }
          descriptions.add(counter.id);
          control.setAttribute('aria-describedby', Array.from(descriptions).join(' '));
          counter.textContent = length.toLocaleString('en-US') +
            ' / ' + limit.toLocaleString('en-US');
          error.textContent = message;
          error.hidden = !message;
        });

        root.querySelectorAll('[data-raid-card]').forEach((card) => {
          const label = card.querySelector('[data-raid-card-label]');
          const select = card.querySelector('[data-raid-card-type]');
          const text = trimMetadata(card.querySelector('[data-raid-row-text]').value);
          const name = summary ? select?.selectedOptions[0]?.textContent.trim() : text;
          label.textContent = (summary && !select?.value ? '' : name) || label.dataset.emptyLabel;
        });

        const acronymDates = root.querySelector('[data-raid-acronym-dates]');
        if (acronymDates) acronymDates.hidden = !trimMetadata(root.querySelector('[data-raid-row-text]').value);
      };

      root.addEventListener('input', refresh);
      root.addEventListener('change', refresh);
      root.addEventListener('invalid', (event) => {
        event.target.dataset.raidChecked = 'true';
        refresh();
        reveal(event.target);
      }, true);
      root.addEventListener('click', (event) => {
        const add = event.target.closest('[data-raid-add]');
        if (add) {
          const group = add.closest('[data-next-index]');
          const list = add.closest('.raid-metadata-list');
          const cards = list.querySelector('[data-raid-cards]');
          const index = Number(group.dataset.nextIndex);
          group.dataset.nextIndex = index + 1;
          const template = list.querySelector(':scope > template');
          cards.insertAdjacentHTML('beforeend', template.innerHTML.replace(/__index__/g, index));
          refresh();
          cards.lastElementChild.querySelector('.raid-metadata-card__body input:not([type="hidden"]), select').focus();
        }
        const remove = event.target.closest('[data-raid-remove]');
        if (remove) {
          const card = remove.closest('[data-raid-card]');
          const adjacent = card.nextElementSibling || card.previousElementSibling;
          const focus = adjacent?.querySelector('summary') || card.closest('.raid-metadata-list').querySelector('[data-raid-add]');
          card.remove();
          refresh();
          focus.focus();
        }
      });
      refresh();
      root.querySelectorAll('[data-raid-client-invalid]').forEach(reveal);
    },
  };
});
