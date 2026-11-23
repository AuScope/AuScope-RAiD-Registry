ckan.module("raid-access", function () {
  return {
    initialize: function () {
      const access = this.el[0].querySelector('[name="raid_access_type"]');
      const embargo = this.el[0].querySelector("[data-raid-embargo]");
      const controls = embargo.querySelectorAll("input, textarea");
      const update = () => {
        const applies = access.value === this.options.embargoValue;
        embargo.hidden = !applies;
        controls.forEach((control) => {
          control.disabled = !applies;
        });
      };

      access.addEventListener("change", update);
      update();
    },
  };
});
