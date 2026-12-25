/* Lesson player: shows a picture, code and caption one scene at a time.
   The lesson page holds all the content. On any element inside .player:
     data-show="2-5"  the scenes in which it is visible
     data-on="4"      the scenes in which it gets the class "on" (highlighted or solid)
   Each <li> in .captions is one scene. */

for (const player of document.querySelectorAll(".player")) {
  const captions = [...player.querySelectorAll(".captions li")];
  const parts = [...player.querySelectorAll("[data-show], [data-on]")];
  const bars = player.querySelector(".bars");
  const count = player.querySelector(".count");
  const [back, play, next] = ["back", "play", "next"].map(name => player.querySelector(`[data-do=${name}]`));
  const last = captions.length;
  let scene = 1;
  let timer = null;

  // "2-5" or "3" or "1-2,7"
  const includes = (ranges, n) => ranges.split(",").some(range => {
    const [from, to = from] = range.split("-").map(Number);
    return n >= from && n <= to;
  });

  function show(n) {
    scene = Math.min(Math.max(n, 1), last);
    for (const part of parts) {
      if (part.dataset.show) part.classList.toggle("off", !includes(part.dataset.show, scene));
      if (part.dataset.on) part.classList.toggle("on", includes(part.dataset.on, scene));
    }
    captions.forEach((caption, i) => caption.classList.toggle("off", i !== scene - 1));
    [...bars.children].forEach((bar, i) => bar.classList.toggle("on", i < scene));
    count.textContent = `${scene} of ${last}`;
    back.disabled = scene === 1;
    next.disabled = scene === last;
  }

  function stop() {
    clearTimeout(timer);
    timer = null;
    play.textContent = scene === last ? "Play again" : "Play";
  }

  // Longer captions stay longer, so there is time to read them and look at the code.
  function wait() {
    const words = captions[scene - 1].textContent.trim().split(/\s+/).length;
    timer = setTimeout(() => {
      show(scene + 1);
      if (scene === last) stop(); else wait();
    }, 2500 + words * 300);
  }

  function go(n) {
    show(n);
    stop();
  }

  captions.forEach(() => bars.append(document.createElement("span")));
  back.addEventListener("click", () => go(scene - 1));
  next.addEventListener("click", () => go(scene + 1));
  play.addEventListener("click", () => {
    if (timer) return stop();
    if (scene === last) show(1);
    play.textContent = "Pause";
    wait();
  });
  player.addEventListener("keydown", event => {
    if (event.key === "ArrowLeft") go(scene - 1);
    if (event.key === "ArrowRight") go(scene + 1);
  });

  player.classList.add("ready");
  go(1);
}
