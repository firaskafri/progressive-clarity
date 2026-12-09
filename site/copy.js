/**
 * Name: Local clipboard enhancement
 * Description: Copies visible prompts or commands without sending data anywhere.
 * Assumptions: Clipboard access requires a secure context and user interaction.
 * Expectations: Unsupported browsers retain readable text; failures invite selection.
 */
(() => {
  if (!navigator.clipboard?.writeText) return;

  document.querySelectorAll("[data-copy-target]").forEach((button) => {
    const target = document.getElementById(
      button.getAttribute("data-copy-target"),
    );
    if (!target) return;
    const label = button.textContent;
    let resetTimer;
    button.classList.add("is-ready");
    button.addEventListener("click", async () => {
      clearTimeout(resetTimer);
      button.disabled = true;
      try {
        await navigator.clipboard.writeText(target.textContent.trim());
        button.textContent = "Copied";
      } catch {
        button.textContent = "Select the text to copy";
      } finally {
        button.disabled = false;
        resetTimer = setTimeout(() => {
          button.textContent = label;
        }, 2500);
      }
    });
  });
})();
