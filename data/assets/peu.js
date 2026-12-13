/* Mostra a la barra superior quan es van actualitzar les dades del panell (si n'hi ha registre). */
(function () {
  const el = document.querySelector("[data-pe-upd]");
  const base = (document.querySelector('meta[name="dash-data"]') || {}).content;
  if (!el || !base) return;
  fetch(base + "actualitzacio.json", { cache: "no-cache" })
    .then((r) => (r.ok ? r.json() : null))
    .then((j) => {
      const rows = j && (j.rows || j);
      if (!Array.isArray(rows)) return;
      const ts = rows.map((r) => r.actualitzat || r.comprovat).filter(Boolean).sort();
      const last = ts[ts.length - 1];
      if (!last) return;
      const d = new Date(last.length <= 10 ? last + "T12:00:00" : last);
      if (isNaN(d)) return;
      el.textContent = "Dades revisades el " + d.toLocaleString("ca-ES", { day: "numeric", month: "long", year: "numeric", hour: last.length > 10 ? "2-digit" : undefined, minute: last.length > 10 ? "2-digit" : undefined });
    })
    .catch(() => {});
})();
