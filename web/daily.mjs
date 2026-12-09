const el = (id) => document.getElementById("night-" + id);
async function load() {
  const response = await fetch("./data/nightly.json");
  if (!response.ok) return;
  const days = await response.json();
  for (const date of Object.keys(days).sort().reverse())
    el("day").add(new Option(date, date));
  if (!el("day").value) return;
  function render() {
    const q = el("find").value.trim().toLowerCase();
    const rows = days[el("day").value].filter(([p, c, n]) =>
      (c + ", " + p + " AS" + n).toLowerCase().includes(q),
    );
    el("list").replaceChildren();
    el("count").textContent =
      rows.length + " matching groups, ordered by number of tests.";
    for (const [p, c, n, t, m] of rows) {
      const row = el("list").insertRow();
      for (const value of [
        c + ", " + p,
        "AS" + n,
        t.toLocaleString(),
        m.toFixed(1),
      ])
        row.insertCell().textContent = value;
    }
  }
  el("day").onchange = el("find").oninput = render;
  render();
  document.getElementById("night").hidden = false;
}
load().catch(() => {}); // The optional daily file must never interrupt monthly comparisons.
