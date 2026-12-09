const el = (id) => document.getElementById("night-" + id);
async function data(file) {
  const r = await fetch(new URL("./data/" + file, import.meta.url));
  if (!r.ok) throw Error("Unavailable edition");
  return r.json();
}
async function load() {
  if (!el("day")) return;
  const days = await data("nightly.json");
  const dates = Object.keys(days).sort().reverse();
  for (const date of dates) el("day").add(new Option(date, date));
  if (!dates.length) return;
  const coverage = el("coverage");
  coverage.textContent =
    dates.length === 1
      ? "One date saved so far. A previous speed will appear once the same group has a second sample."
      : dates.length +
        " sampled dates from " +
        dates.at(-1) +
        " to " +
        dates[0] +
        ". Compare each group with its previous available sample.";
  data("daily-check.json")
    .then((check) => {
      if (
        check.day === dates[0] &&
        Number.isFinite(Date.parse(check.retrieved))
      ) {
        coverage.append(
          " Latest test date " +
            dates[0] +
            ", collected " +
            new Date(check.retrieved).toISOString().slice(0, 10) +
            " UTC.",
        );
      }
    })
    .catch(() => {}); // A missing receipt must never hide a valid comparison.
  const names = new Map();
  function render() {
    const words = el("find").value.trim().toLowerCase().split(/\s+/);
    const rows = days[el("day").value].filter(([p, c, n]) => {
      const haystack = [c, p, "AS" + n, names.get(n)].join(" ").toLowerCase();
      return words.every((w) => haystack.includes(w.replace(/,$/, "")));
    });
    el("list").replaceChildren();
    const top = Math.max(1, ...rows.map((r) => r[4]));
    const tests = rows.reduce((sum, r) => sum + r[3], 0);
    el("count").textContent = rows.length
      ? rows.length.toLocaleString() +
        " matching " +
        (rows.length === 1 ? "group" : "groups") +
        " covering " +
        tests.toLocaleString() +
        " tests. Busiest first. Bars start at zero and scale to the fastest median shown."
      : "No matching groups for this date. Try a wider area or a different day.";
    const earlier = new Map();
    const key = (p, c, n) => JSON.stringify([p, c, n]);
    for (const date of dates.filter((d) => d < el("day").value)) {
      for (const [p, c, n, , m] of days[date]) {
        const id = key(p, c, n);
        if (!earlier.has(id)) earlier.set(id, { date, m });
      }
    }
    const csv = el("csv");
    csv.disabled = !rows.length;
    csv.onclick = () => {
      const date = el("day").value;
      const quote = (v) =>
        '"' +
        String(v)
          .replace(/^(\s*[=+@-])/, "'$1")
          .replaceAll('"', '""') +
        '"';
      const lines = [
        [
          "date_utc",
          "province",
          "city",
          "asn",
          "tests",
          "median_mbps",
          "p25_mbps",
          "p75_mbps",
          "timed_tests",
          "median_min_rtt_ms",
        ],
        ...rows.map(
          ([p, c, n, t, m, lo = "", hi = "", timed = "", ms = ""]) => [
            date,
            p,
            c,
            n,
            t,
            m,
            lo,
            hi,
            timed,
            ms,
          ],
        ),
      ];
      const a = document.createElement("a");
      a.href = URL.createObjectURL(
        new Blob(
          [
            lines.map((line) => line.map(quote).join(",")).join("\r\n") +
              "\r\n",
          ],
          { type: "text/csv;charset=utf-8" },
        ),
      );
      a.download = "mlab-canada-" + date + ".csv";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 30000);
    };
    for (const [p, c, n, t, m, lo, hi, timed, ms] of rows) {
      const row = el("list").insertRow();
      row.insertCell().textContent = c + ", " + p;
      row.insertCell().textContent =
        (names.get(n) ? names.get(n) + " · " : "") + "AS" + n;
      row.insertCell().textContent = t.toLocaleString();
      const speed = row.insertCell();
      const number = document.createElement("span");
      number.className = "speed-value";
      number.textContent = m.toFixed(2);
      speed.append(number);
      const bar = document.createElement("span");
      bar.className = "speedbar";
      bar.style.width = (100 * m) / top + "%";
      bar.setAttribute("aria-hidden", "true");
      speed.append(bar);
      const spread = document.createElement("small");
      spread.className = "earlier";
      spread.textContent =
        Number.isFinite(lo) && Number.isFinite(hi)
          ? "Middle half · " + lo.toFixed(2) + " to " + hi.toFixed(2) + " Mbps"
          : "Middle half unavailable for this date";
      speed.append(spread);
      if (Number.isFinite(ms)) {
        const delay = document.createElement("small");
        delay.className = "earlier";
        delay.textContent =
          "Typical shortest round trip · " +
          ms.toFixed(1) +
          " ms across " +
          timed.toLocaleString() +
          " tests";
        speed.append(delay);
      }
      const previous = earlier.get(key(p, c, n));
      if (previous) {
        const note = document.createElement("small");
        note.className = "earlier";
        note.textContent =
          "Previous sample on " +
          previous.date +
          " · " +
          previous.m.toFixed(2) +
          " Mbps";
        speed.append(note);
      }
    }
  }
  el("day").onchange = el("find").oninput = render;
  render();
  const panel = document.getElementById("night");
  panel.hidden = false;
  if (el("jump")) el("jump").hidden = false;
  if (location.hash === "#night") panel.scrollIntoView();
  // A name comes only from the monthly edition. An unfamiliar network keeps its AS number.
  try {
    const month = (await data("status.json")).months[0].month;
    for (const [, , asn, name] of await data(month + "-download.json"))
      if (name && name !== "AS" + asn) names.set(asn, name);
    el("names").textContent =
      "Network names come from the " +
      month +
      " monthly download file. Names can change and one network can serve several brands. Use the AS number to match networks.";
    render();
  } catch {
    el("names").textContent = "Only network numbers are available right now.";
  }
}
load().catch(() => {
  const jump = el("jump");
  if (jump) {
    jump.hidden = false;
    jump.textContent =
      "The separate daily sample could not load. Try reloading the page.";
  }
});
