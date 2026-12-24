// Recolours the page the way the desktop recolours itself: the palette
// (palette.css) and the screenshots follow the chosen accent and theme.
const root = document.documentElement;
const picker = document.querySelector(".picker");
const desktops = document.querySelectorAll("[data-desktop]"); // the first is the whole screen, the rest are details of it
const boot = document.getElementById("boot");
let latest = 0;

const shots = ({ seed, mode }) => [`shots/desktop-${seed}-${mode}.webp`, `shots/boot-${seed}.webp`];

function show(look) {
  root.dataset.seed = look.seed;
  root.dataset.mode = look.mode;
  // phones tint the browser's own bar with it
  document.querySelector('meta[name="theme-color"]').content = getComputedStyle(root).getPropertyValue("--primary").trim();
  const [desktop, menu] = shots(look);
  for (const image of desktops) image.src = desktop;
  boot.src = menu;
  desktops[0].alt = `The AedwenOS desktop in ${look.seed}, ${look.mode}: the file manager, the Kate editor and the Appearance settings.`;
}

async function choose(event) {
  const look = Object.fromEntries(new FormData(picker));
  const turn = ++latest;
  try { localStorage.setItem("aedwen-look", JSON.stringify(look)); } catch { /* private window */ }

  // have the new screenshot ready first, so colours and picture change together
  const image = new Image();
  image.src = shots(look)[0];
  await Promise.race([image.decode().catch(() => {}), new Promise((done) => setTimeout(done, 1500))]);
  if (turn !== latest) return;

  if (!document.startViewTransition || matchMedia("(prefers-reduced-motion: reduce)").matches) return show(look);
  const box = event.target.parentElement.getBoundingClientRect();
  root.style.setProperty("--x", `${box.left + box.width / 2}px`);
  root.style.setProperty("--y", `${box.top + box.height / 2}px`);
  document.startViewTransition(() => show(look));
}

picker.elements.seed.value = root.dataset.seed;
picker.elements.mode.value = root.dataset.mode;
show({ ...root.dataset });
picker.addEventListener("change", choose);

for (const button of document.querySelectorAll(".code button")) {
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(button.previousElementSibling.textContent);
      button.textContent = "Copied";
    } catch {
      getSelection().selectAllChildren(button.previousElementSibling);
      button.textContent = "Press Ctrl+C";
    }
    setTimeout(() => { button.textContent = "Copy"; }, 2000);
  });
}
