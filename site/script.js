// Theme menu, table values and scroll fades for the Facade site.
const root = document.documentElement;
const pick = document.getElementById("site-theme");

// The tables read their hex values from the stylesheet, so the colours live in one place.
function showHexes() {
  const style = getComputedStyle(root);
  for (const cell of document.querySelectorAll("[data-hex]")) {
    cell.textContent = style.getPropertyValue(`--${cell.dataset.hex}`).trim().toUpperCase();
  }
}

// Facade drew one set of state images for each theme.
function showStates() {
  const theme = root.dataset.theme || "felt";
  for (const image of document.querySelectorAll("img.state")) {
    image.src = image.src.replace(/states\/[a-z]+\//, `states/${theme}/`);
  }
}

pick.value = root.dataset.theme || "felt";
pick.addEventListener("change", () => {
  if (pick.value === "felt") delete root.dataset.theme;
  else root.dataset.theme = pick.value;
  try {
    localStorage.setItem("facade-theme", pick.value);
  } catch (error) {}
  showHexes();
  showStates();
});
showHexes();
showStates();

const sections = document.querySelectorAll(".reveal");
if ("IntersectionObserver" in window) {
  const observer = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      if (!entry.isIntersecting) continue;
      entry.target.classList.add("shown");
      observer.unobserve(entry.target);
    }
  }, { rootMargin: "0px 0px -10% 0px" });
  sections.forEach((section) => observer.observe(section));
} else {
  sections.forEach((section) => section.classList.add("shown"));
}
