/* Compta alguns clics amb GoatCounter (assets/count.js), una vegada per càrrega de pàgina:
   - instagram: enllaços al perfil d'Ecour
   - font-<pàgina>: enllaços externs a les fonts
   - usa-<pàgina>: filtres, cercador i botons dels gràfics
   Només s'envia el nom del clic; mai el que s'escriu o es tria. */
(function () {
  const s = document.currentScript;
  const pagina = s && s.dataset.pagina;
  if (!pagina) return;
  const fets = new Set();
  function compta(nom, titol) {
    if (fets.has(nom) || !window.goatcounter || !window.goatcounter.count) return;
    fets.add(nom);
    window.goatcounter.count({ path: nom, title: titol, event: true });
  }
  function enllac(ev) {
    const a = ev.target.closest && ev.target.closest("a[href]");
    if (!a || !/^https?:$/.test(a.protocol) || a.hostname === location.hostname) return;
    if (/(^|\.)instagram\.com$/.test(a.hostname)) return compta("instagram", "Va a l'Instagram d'Ecour");
    if (pagina === "portada" || pagina === "guia" || /(^|\.)(creativecommons\.org|goatcounter\.com)$/.test(a.hostname)) return;
    compta("font-" + pagina, "Consulta una font: " + pagina);
  }
  function control(ev) {
    if (!ev.isTrusted || pagina === "portada" || pagina === "guia") return;
    const c = ev.target.closest && ev.target.closest(ev.type === "click" ? "button" : "input,select");
    if (c && !c.matches(".en-menubtn,.en-cat")) compta("usa-" + pagina, "Fa servir filtres o controls: " + pagina);
  }
  document.addEventListener("click", enllac, true);
  document.addEventListener("auxclick", (ev) => { if (ev.button === 1) enllac(ev); }, true);
  document.addEventListener("click", control, true);
  document.addEventListener("input", control, true);
})();
