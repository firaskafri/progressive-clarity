/**
 * Name: Progressive Clarity perspective demo
 * Description: Enhances in-page perspective links into an accessible tab set.
 * Assumptions: Every perspective link targets one complete, server-rendered panel.
 * Expectations: Everyday is selected on each load; pointer and keyboard selection
 *   update one panel without persistence, network requests, or live announcements.
 */
(() => {
  const demo = document.querySelector("[data-perspective-demo]");
  const tablist = demo?.querySelector("[data-perspective-tabs]");

  if (!demo || !tablist) {
    return;
  }

  const tabs = [...tablist.querySelectorAll("[data-perspective-tab]")];
  const entries = tabs.map((tab) => {
    const targetId = tab.getAttribute("href")?.replace(/^#/, "");
    const panel = targetId ? document.getElementById(targetId) : null;
    const headingId = panel?.getAttribute("aria-labelledby");
    const heading = headingId ? document.getElementById(headingId) : null;

    return { tab, panel, heading };
  });

  if (
    !entries.length ||
    entries.some(
      ({ tab, panel, heading }) =>
        !tab.id ||
        !panel ||
        !demo.contains(panel) ||
        !heading ||
        !panel.contains(heading),
    ) ||
    new Set(entries.map(({ tab }) => tab.id)).size !== entries.length ||
    new Set(entries.map(({ panel }) => panel)).size !== entries.length
  ) {
    return;
  }

  tablist.setAttribute("role", "tablist");
  tablist.setAttribute("aria-orientation", "horizontal");
  demo.addEventListener("animationend", (event) => {
    if (
      event.animationName === "perspective-panel-in" &&
      event.target?.classList.contains("is-entering")
    ) {
      event.target.classList.remove("is-entering");
    }
  });

  entries.forEach(({ tab, panel, heading }) => {
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panel.id);

    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", `${tab.id} ${heading.id}`);
  });

  function selectPerspective(index) {
    const selectedEntry = entries[index];

    if (!selectedEntry) {
      return null;
    }

    entries.forEach(({ tab, panel }, entryIndex) => {
      const selected = entryIndex === index;

      tab.setAttribute("aria-selected", String(selected));
      tab.tabIndex = selected ? 0 : -1;
      panel.hidden = !selected;
      panel.tabIndex = selected ? 0 : -1;
      panel.classList.remove("is-entering");
    });

    return selectedEntry;
  }

  function activate(index) {
    const selectedEntry = selectPerspective(index);

    if (!selectedEntry) {
      return;
    }

    selectedEntry.panel.classList.add("is-entering");
  }

  selectPerspective(0);

  entries.forEach(({ tab }, index) => {
    tab.addEventListener("click", (event) => {
      event.preventDefault();
      activate(index);
    });

    tab.addEventListener("keydown", (event) => {
      if (event.altKey || event.ctrlKey || event.metaKey) {
        return;
      }

      let targetIndex;

      switch (event.key) {
        case "ArrowLeft":
          targetIndex = (index - 1 + entries.length) % entries.length;
          break;
        case "ArrowRight":
          targetIndex = (index + 1) % entries.length;
          break;
        case "Home":
          targetIndex = 0;
          break;
        case "End":
          targetIndex = entries.length - 1;
          break;
        case " ":
          event.preventDefault();
          activate(index);
          return;
        default:
          return;
      }

      event.preventDefault();
      activate(targetIndex);
      entries[targetIndex].tab.focus();
    });
  });

  demo.classList.add("is-enhanced");
})();
