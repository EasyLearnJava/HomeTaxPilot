// Builds the "On this page" list on lesson pages from the section headings,
// and highlights the section being read. Without JavaScript the page still works.
(() => {
  const sections = [...document.querySelectorAll(".lesson main section[id]")];
  if (sections.length < 3) return;

  const aside = document.createElement("aside");
  aside.className = "toc";
  aside.innerHTML = '<nav aria-label="On this page"><p>On this page</p><ul></ul></nav>';
  const links = sections.map((section) => {
    const item = document.createElement("li");
    const link = document.createElement("a");
    link.href = "#" + section.id;
    link.textContent = section.querySelector("h2").textContent.replace(/^Task (\d+): /, "$1. ");
    item.append(link);
    aside.querySelector("ul").append(item);
    return link;
  });
  document.querySelector("main").after(aside);

  function highlight() {
    const top = (section) => section.getBoundingClientRect().top;
    let current = sections.filter((section) => top(section) <= 100).pop() || sections[0];

    // The last sections can't reach the top of the screen, so at the end of the
    // page use the one that was clicked, or the very last one.
    if (scrollY > 0 && innerHeight + scrollY >= document.documentElement.scrollHeight - 2) {
      const clicked = sections.find((section) => "#" + section.id === location.hash);
      current = clicked && top(clicked) >= 0 ? clicked : sections[sections.length - 1];
    }
    links.forEach((link, i) => {
      if (sections[i] === current) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    });
  }
  for (const event of ["scroll", "resize", "hashchange"]) addEventListener(event, highlight, { passive: true });
  highlight();
})();
