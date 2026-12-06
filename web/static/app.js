"use strict";
// PMU Tracker — appli mobile (sans framework). État minimal en mémoire + ticket dans localStorage.

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (p) => (p == null ? "–" : p > 0 && p < 0.001 ? "< 0,1 %"
  : (p * 100).toFixed(p < 0.01 ? 2 : p < 0.1 ? 1 : 0).replace(".", ",") + " %");
const euros = (x) => (x == null ? "–" : (x >= 0 ? "+" : "") + x.toFixed(2) + " €");
const pc = (t) => (t == null ? "–" : `${Math.round(t * 100)} %`);                       // 0.343 → « 34 % »
const roiCourt = (r) => (r == null ? "–" : `${r >= 0 ? "+" : ""}${Math.round(r * 100)} %`); // -0.082 → « -8 % »
// Verdict appli contre favori sur le % de gagnants (la question de l'onglet Bilan)
const verdictPc = (a, f) => (a == null || f == null ? ["", ""] : a - f > 0.01 ? ["🟢", "mieux que le favori"]
  : a - f < -0.01 ? ["🔴", "moins bien que le favori"] : ["🟡", "pareil que le favori"]);
const roiTxt = (r) => (r == null ? "–" : `<span class="${r >= 0 ? "pos" : "neg"}">${r >= 0 ? "+" : ""}${(r * 100).toFixed(1)} %</span>`);
const todayISO = () => new Date(Date.now() - new Date().getTimezoneOffset() * 60000).toISOString().slice(0, 10);

const st = { tab: "courses", jour: todayISO(), reunion: null, courseId: null, open: new Set(), lastProg: null, lastCourse: null };

// ---------------------------------------------------------------- réseau
async function getJSON(url) {
  const r = await fetch(url, { headers: { Accept: "application/json" } });
  const fromCache = r.headers.get("x-from-cache");
  $("#offline").hidden = !fromCache;
  if (fromCache) $("#offline-time").textContent = new Date(+fromCache).toLocaleTimeString("fr-FR");
  const data = await r.json();
  if (!r.ok) throw new Error(data.erreur || (typeof data.detail === "string" ? data.detail : "") || "Erreur " + r.status);
  return data;
}
const loading = (box = $("#view")) => (box.innerHTML = '<div class="spinner"></div>');
const showError = (e, box = $("#view")) => (box.innerHTML = `<div class="banner bad">${esc(e.message || e)}</div>`);

// ---------------------------------------------------------------- téléphone / ordinateur
// Ordinateur = écran large + souris : menu à gauche, contenu en colonnes, Courses en deux volets (liste | course).
// Téléphone (ou tablette tactile) : écran unique et barre d'onglets en bas, au pouce. Rien d'autre ne change.
const BUREAU = matchMedia("(min-width: 1024px) and (hover: hover) and (pointer: fine)");
const enBureau = () => BUREAU.matches;
function zone(quoi) {                     // "liste" ou "detail" de l'onglet Courses
  if (!enBureau()) return $("#view");
  if (!$("#split")) {
    $("#view").innerHTML = `<div id="split" class="split"><section id="liste"></section>
      <section id="detail"></section></div>`;
    videDetail();
  }
  return $(quoi === "liste" ? "#liste" : "#detail");
}
function videDetail() {
  if ($("#detail")) $("#detail").innerHTML = `<div class="card vide"><div style="font-size:40px">🏇</div>
    <b>Choisissez une course dans la liste</b><div class="muted">Elle s’affiche ici : chevaux, chances, sélections,
    historique. La liste reste visible pour passer d’une course à l’autre.</div></div>`;
}
BUREAU.addEventListener("change", () => selectTab(st.tab));   // fenêtre agrandie / réduite : on remet en page

// ---------------------------------------------------------------- ticket (localStorage)
const TYPES = { // code PMU : [libellé, nb mini, nb maxi de chevaux]
  SIMPLE_GAGNANT: ["Simple gagnant", 1, 1], SIMPLE_PLACE: ["Simple placé", 1, 1],
  COUPLE_GAGNANT: ["Couplé gagnant", 2, 8], COUPLE_PLACE: ["Couplé placé", 2, 8], COUPLE_ORDRE: ["Couplé ordre", 2, 8],
  DEUX_SUR_QUATRE: ["2 sur 4", 2, 8], TRIO: ["Trio", 3, 8], TRIO_ORDRE: ["Trio ordre", 3, 8], TIERCE: ["Tiercé", 3, 8],
  QUARTE_PLUS: ["Quarté+", 4, 8], QUINTE_PLUS: ["Quinté+", 5, 8], MULTI: ["Multi", 4, 7], MINI_MULTI: ["Mini Multi", 4, 6],
  SUPER_QUATRE: ["Super 4", 4, 8],
};
const ANCIENS = { SG: "SIMPLE_GAGNANT", SP: "SIMPLE_PLACE", CG: "COUPLE_GAGNANT", CP: "COUPLE_PLACE", CO: "COUPLE_ORDRE",
  DSQ: "DEUX_SUR_QUATRE", QUARTE: "QUARTE_PLUS", QUINTE: "QUINTE_PLUS", SUPER4: "SUPER_QUATRE" };
const typesDe = (t) => (t.paris && t.paris.length ? t.paris.filter((k) => TYPES[k]) : Object.keys(TYPES));

const tickets = () => JSON.parse(localStorage.getItem("tickets") || "{}");
function saveTickets(t) { localStorage.setItem("tickets", JSON.stringify(t)); updateBadge(); }
function updateBadge() {
  const n = Object.values(tickets()).filter((t) => t.nums.length).length;
  $("#ticket-count").hidden = !n; $("#ticket-count").textContent = n;
}
function toggleNum(course, num) {
  const t = tickets();
  const k = course.course_id;
  const paris = course.paris_proposes || [];
  t[k] = t[k] || { course_id: k, label: `R${course.reunion} C${course.course}`, hippo: course.hippodrome,
                   libelle: course.libelle, heure: course.heure, paris,
                   type: paris.length && !paris.includes("SIMPLE_PLACE") ? paris[0] : "SIMPLE_PLACE", mise: 2, nums: [] };
  const i = t[k].nums.indexOf(num);
  if (i >= 0) t[k].nums.splice(i, 1); else t[k].nums.push(num);
  if (!t[k].nums.length) delete t[k];
  saveTickets(t);
}

// ---------------------------------------------------------------- écran : courses du jour
async function renderProgramme() {
  if (!enBureau() || !st.courseId) setHeader(enBureau() ? "Courses" : "PMU Tracker", false);
  const box = zone("liste");
  loading(box);
  let p;
  try { p = await getJSON(`/api/programme?jour=${st.jour}`); } catch (e) { return showError(e, box); }
  st.lastProg = p;
  const reus = p.reunions;
  if (!st.reunion || !reus.find((r) => r.reunion === st.reunion)) st.reunion = reus[0]?.reunion;
  const r = reus.find((x) => x.reunion === st.reunion);
  const now = Date.now();
  box.innerHTML = `
    <div class="datebar">
      <button id="d-prev" aria-label="Jour précédent">‹</button>
      <input type="date" id="d-pick" value="${st.jour}">
      <button id="d-next" aria-label="Jour suivant">›</button>
    </div>
    ${p.erreur ? `<div class="banner bad">${esc(p.erreur)}</div>` : ""}
    ${reus.flatMap((x) => x.courses.filter((c) => c.quinte).map((c) => ({ ...c, hippo: x.hippodrome, reunion: x.reunion })))
      .map((q) => `<button class="card course-item row quinte-du-jour" data-c="${q.course_id}">
        <div class="hour">${esc(q.heure)}</div>
        <div style="flex:1;min-width:0"><div class="name">⭐ Quinté+ du jour · R${q.reunion} C${q.course}</div>
          <div class="muted">${esc(q.hippo)} · ${esc(q.libelle)}</div></div>
        <div style="font-size:22px">›</div></button>`).join("")}
    <div class="chips">${reus.map((x) => `<button class="chip ${x.reunion === st.reunion ? "active" : ""}" data-r="${x.reunion}">
      R${x.reunion} · ${esc(x.hippodrome)}${x.pays && x.pays !== "FRA" ? " (" + esc(x.pays) + ")" : ""}</button>`).join("")}</div>
    ${!r ? '<div class="card muted">Aucune réunion ce jour.</div>' : r.courses.map((c) => {
      const mins = c.depart_ts ? Math.round((c.depart_ts - now) / 60000) : null;
      const etat = c.terminee ? '<span class="tag">Arrivée</span>'
        : mins != null && mins >= 0 && mins <= 60 ? `<span class="tag gold">Dans ${mins} min</span>`
        : mins != null && mins < 0 ? '<span class="tag">En cours / attente</span>' : "";
      const pt = c.potentiel || {};
      return `<button class="card course-item row ${c.quinte ? "quinte" : ""}" data-c="${c.course_id}">
        <div class="hour">${esc(c.heure)}<div class="voyant" title="${esc(pt.label || "")}">${pt.voyant || ""}</div></div>
        <div style="flex:1;min-width:0"><div class="name">C${c.course} · ${esc(c.libelle)}</div>
          <div class="muted">${esc(c.discipline)} · ${c.distance} m · ${c.partants} partants</div>
          <div>${c.quinte ? '<span class="tag quinte">⭐ QUINTÉ+</span>' : ""}<span class="tag">${pt.voyant || ""} ${esc(pt.label || "")}</span>${etat}</div></div>
        <div style="font-size:22px;color:var(--muted)">›</div></button>`;
    }).join("")}`;
  $("#d-prev").onclick = () => shiftDay(-1);
  $("#d-next").onclick = () => shiftDay(1);
  $("#d-pick").onchange = (e) => { st.jour = e.target.value; renderProgramme(); };
  document.querySelectorAll("[data-r]").forEach((b) => (b.onclick = () => { st.reunion = +b.dataset.r; renderProgramme(); }));
  document.querySelectorAll("[data-c]").forEach((b) => (b.onclick = () => openCourse(b.dataset.c)));
  marquerCourse();
}
function marquerCourse() {                 // bureau : la course affichée à droite est surlignée dans la liste
  document.querySelectorAll("#liste [data-c]").forEach((b) => b.classList.toggle("choisie", b.dataset.c === st.courseId));
}
function shiftDay(n) {
  const d = new Date(st.jour + "T12:00:00"); d.setDate(d.getDate() + n);
  st.jour = d.toISOString().slice(0, 10); renderProgramme();
}

// ---------------------------------------------------------------- écran : une course
function openCourse(id) {
  st.courseId = id; st.open.clear(); st.panneaux = new Set();
  if (enBureau()) { marquerCourse(); window.scrollTo(0, 0); } else history.pushState({ c: id }, "");
  renderCourse();
}

// silencieux : actualisation sur place (auto ou bouton) — garde les panneaux ouverts et la position, sans écran de chargement
// Les 4 premiers selon les parieurs, l'appli et l'historique : ce qui diffère de la foule saute aux yeux.
function troisClassements(v, c) {
  const act = v.partants.filter((p) => !p.non_partant);
  const fav = act.filter((p) => p.cote).sort((a, b) => a.cote - b.cote || a.num - b.num).slice(0, 4).map((p) => p.num);
  const app = act.filter((p) => p.proba).sort((a, b) => b.proba - a.proba || a.num - b.num).slice(0, 4).map((p) => p.num);
  const his = act.filter((p) => p.rang_historique).sort((a, b) => a.rang_historique - b.rang_historique).slice(0, 4).map((p) => p.num);
  if (!his.length && !fav.length) return "";
  const top3 = c.terminee ? (c.arrivee || []).slice(0, 3) : [];
  const badge = (n, hors) => `<button class="cl-n${hors ? " hors" : ""}${top3.includes(n) ? " arr" : ""}" data-va="${n}"
    aria-label="Voir le cheval ${n}">${n}</button>`;
  const ligne = (titre, nums, comparer) => `<div class="cl-l"><span class="cl-t">${titre}</span><span class="cl-nums">${nums.length
    ? nums.map((n) => badge(n, comparer && fav.length && !fav.includes(n))).join("")
    : '<span class="muted">cotes pas encore publiées</span>'}</span></div>`;
  const horsHis = fav.length ? his.filter((n) => !fav.includes(n)) : [];
  const pareil = app.length && app.join() === fav.join();
  const notes = [];
  if (pareil) notes.push("🎯 Ici, l’appli classe comme les parieurs.");
  else if (app.some((n) => !fav.includes(n))) notes.push("🎯 L’appli remonte un cheval absent des 4 favoris (entouré).");
  if (horsHis.length) notes.push(`📚 L’historique remonte ${horsHis.length > 1 ? "les n°" : "le n°"} ${horsHis.join(", ")} :
    absent${horsHis.length > 1 ? "s" : ""} des 4 favoris, l’avis qui diffère de la foule.`);
  else if (fav.length && his.length) notes.push("📚 L’historique est d’accord avec la foule sur les 4 premiers.");
  if (top3.length) notes.push("Fond vert : arrivé dans les 3 premiers.");
  return `<div class="card classements"><b>Les 4 premiers selon…</b>
    ${ligne("⭐ Favoris", fav, false)}${ligne("🎯 Appli", app, true)}${ligne("📚 Historique", his, true)}
    <div class="muted" style="margin-top:6px">${notes.join(" ")} Touchez un numéro pour voir le cheval.</div></div>`;
}

async function renderCourse(refresh = false, silencieux = false) {
  const id = st.courseId;
  const box = zone("detail");
  if (!silencieux) loading(box);
  let v;
  try { v = await getJSON(`/api/course/${id}${refresh ? "?refresh=1" : ""}`); }
  catch (e) { return silencieux ? undefined : showError(e, box); }  // échec d'une actualisation : on garde l'écran actuel
  if (st.courseId !== id) return;                                     // l'utilisateur a changé de page entre-temps
  st.lastCourse = v;
  const c = v.course;
  setHeader(`R${c.reunion} C${c.course} · ${c.hippodrome || ""}`, !enBureau());
  const t = tickets()[c.course_id];
  const mins = c.depart_ts ? Math.round((c.depart_ts - Date.now()) / 60000) : null;
  const ordre = c.arrivee || [];
  box.innerHTML = `
    <div class="card">
      <div style="font-weight:800;font-size:18px">${esc(c.libelle)}</div>
      <div class="muted">${esc(c.heure)} · ${esc(c.discipline)} · ${c.distance} m${c.terrain ? " · Terrain : " + esc(c.terrain) : ""}
        ${c.depart_type ? " · " + esc(c.depart_type.toLowerCase()) : ""} · ${(c.allocation || 0).toLocaleString("fr-FR")} €</div>
      ${c.quinte ? '<div class="banner quinte" style="margin:8px 0 0">⭐ COURSE ÉVÉNEMENT DU QUINTÉ+ DE CE JOUR</div>' : ""}
      ${c.difficulte ? `<div class="difficulte">${c.difficulte.voyant} <b>Degré de confiance : ${esc(c.difficulte.label)}</b>
        <div class="muted">${esc(c.difficulte.commentaire)}</div></div>` : ""}
      ${v.conseil && !v.sans_cotes ? `<div class="conseil">💡 ${esc(v.conseil.texte)}</div>` : ""}
      ${v.pari_conseille ? `<div class="conseil">🎯 ${esc(v.pari_conseille.texte)}</div>` : ""}
      ${c.potentiel ? `<div class="muted" style="margin-top:6px">Indicateur de potentiel de la course : ${c.potentiel.voyant}
        <b>${esc(c.potentiel.label.toUpperCase())}</b> (score ${c.potentiel.score}/100 · ${esc(c.potentiel.motifs)})</div>` : ""}
      <div style="margin-top:6px">
        ${c.terminee ? `<span class="tag">Arrivée : ${ordre.slice(0, 5).join(" - ")}</span>`
          : mins != null && mins >= 0 ? `<span class="tag gold">Départ dans ${mins} min</span>` : ""}
        ${v.cotes_mises_a_jour ? `<span class="tag">Cotes de ${esc(v.cotes_mises_a_jour)}</span>` : ""}</div>
    </div>
    ${v.erreur ? `<div class="banner bad">${esc(v.erreur)}</div>` : ""}
    ${v.sans_cotes ? `<div class="banner warn" style="margin:0 0 10px">⏳ Cotes pas encore publiées : pas de chances de gain ni de sélections pour l’instant.
      Les chevaux sont classés d’après leur historique seulement. Revenez le jour de la course.</div>`
      : `<div class="banner info" style="margin:0 0 10px">${esc(v.modele.message)}</div>`}
    ${troisClassements(v, c)}
    <button class="btn ghost" id="btn-sel" style="margin:0 0 10px" ${v.sans_cotes ? "hidden" : ""}>🎯 Sélections par pari</button><div id="sel"></div>
    <button class="btn ghost" id="btn-marche" style="margin:0 0 10px">💡 Favoris & mouvements du marché</button><div id="marche"></div>
    <button class="btn ghost" id="btn-histo" style="margin:0 0 10px">📚 Ce que dit l’historique</button><div id="histo"></div>
    ${v.partants.map((p) => horseCard(p, c, t)).join("")}
    <p class="muted">« Gagnant » : chance de victoire estimée ; « Placé » : chance de finir dans les places payées. « Sous-coté » : proba × cote ≥ 1,15 (le cheval rapporterait
      plus que son risque, d'après le modèle). Aucun pronostic n'est une garantie : jouez de façon responsable.</p>`;
  st.panneaux ??= new Set();
  if ($("#btn-sel")) $("#btn-sel").onclick = () => { st.panneaux.add("sel"); renderSelections(c); };
  $("#btn-marche").onclick = () => { st.panneaux.add("marche"); renderMarche(v); };
  $("#btn-histo").onclick = () => { st.panneaux.has("histo") ? st.panneaux.delete("histo") : st.panneaux.add("histo"); renderHistorique(v); };
  if (st.panneaux.has("marche")) renderMarche(v);
  if (st.panneaux.has("histo")) renderHistorique(v);
  if (st.panneaux.has("sel")) await renderSelections(c);
  document.querySelectorAll("[data-h]").forEach((el) => (el.onclick = (e) => {
    if (e.target.closest(".add")) return;
    const n = +el.dataset.h; st.open.has(n) ? st.open.delete(n) : st.open.add(n); renderCourseCached();
  }));
  document.querySelectorAll(".add").forEach((b) => (b.onclick = () => { toggleNum(c, +b.dataset.n); renderCourseCached(); }));
  document.querySelectorAll("[data-va]").forEach((b) => (b.onclick = () => {
    const el = document.querySelector(`[data-h="${b.dataset.va}"]`);
    if (!el) return;
    el.scrollIntoView({ behavior: "smooth", block: "center" });
    el.classList.remove("flash"); void el.offsetWidth; el.classList.add("flash");
  }));
}
function renderCourseCached() { // re-rendu sans réseau
  const v = st.lastCourse; if (!v) return;
  const scroll = window.scrollY;
  const c = v.course; const t = tickets()[c.course_id];
  const items = document.querySelectorAll("[data-h]");
  items.forEach((el) => {
    const p = v.partants.find((x) => x.num === +el.dataset.h);
    const tmp = document.createElement("div"); tmp.innerHTML = horseCard(p, c, t); el.replaceWith(tmp.firstElementChild);
  });
  document.querySelectorAll("[data-h]").forEach((el) => (el.onclick = (e) => {
    if (e.target.closest(".add")) return;
    const n = +el.dataset.h; st.open.has(n) ? st.open.delete(n) : st.open.add(n); renderCourseCached();
  }));
  document.querySelectorAll(".add").forEach((b) => (b.onclick = () => { toggleNum(c, +b.dataset.n); renderCourseCached(); }));
  window.scrollTo(0, scroll);
}

function renderHistorique(v) {
  const box = $("#histo");
  if (box.innerHTML) { box.innerHTML = ""; return; }
  const h = v.historique;
  const act = v.partants.filter((p) => !p.non_partant && p.p_historique != null)
    .sort((a, b) => a.rang_historique - b.rang_historique);
  if (!h || !act.length) {
    box.innerHTML = `<div class="card"><div class="muted">Note historique pas encore disponible pour cette discipline
      (elle est calculée au prochain entraînement, avec assez de courses connues).</div></div>`;
    return;
  }
  const hf = h.hors_favoris || {};
  box.innerHTML = `<div class="card">
    <b>📚 Classement selon l’historique seul</b>
    <div class="muted">Calculé <b>sans regarder la cote</b> : forme, régularité, carrière, jockey et entraîneur sur 90 jours,
      ferrure, distance, hippodrome, repos, musique. Un avis à comparer à celui du marché, pas une certitude.</div>
    ${act.slice(0, 6).map((p) => `<div class="marche-ligne"><b>${p.rang_historique}.</b> n°${p.num} ${esc(p.nom)}
      · historique <b>${pct(p.p_historique)}</b> · cote ${p.cote ? p.cote.toFixed(1) : "–"}${p.rang_marche ? ` (${p.rang_marche}${p.rang_marche === 1 ? "er" : "e"} du marché)` : ""}
      ${p.delaisse ? ' <span class="tag good">Délaissé par les parieurs</span>' : ""}</div>`).join("")}
    <div class="banner info" style="margin:10px 0 0">Fiabilité mesurée sur ${h.courses_test} courses récentes jamais vues
      (${esc(h.test || "")}) : le n°1 de l’historique a gagné <b>${pct(h.gagnant_historique)}</b> des courses
      (favori du marché : ${pct(h.gagnant_favori)})${h.place_historique != null ? `, et fini dans les 3 premiers <b>${pct(h.place_historique)}</b>
      (favori : ${pct(h.place_favori)})` : ""}.${hf.courses ? ` Quand il n’était pas parmi les 3 favoris (${hf.courses} courses), il a gagné
      ${pct(hf.gagnant)}${hf.place != null ? ` et fini dans les 3 premiers ${pct(hf.place)}` : ""}.` : ""}</div>
  </div>`;
}

// Sur la carte : un seul ⚠️ pour les pièges (le détail est dans la fiche), un 🔎 par signal favorable
function tagsReperes(rs) {
  const propres = rs.filter((r) => r.type === "piege" && r.carte);          // ex. : 2ᵉ ligne à l'autostart
  const pieges = rs.filter((r) => r.type === "piege" && !r.carte), signaux = rs.filter((r) => r.type === "signal");
  return propres.map((r) => `<span class="tag piege" title="${esc(r.texte)}">⚠️ ${esc(r.court)}</span>`).join("") + (pieges.length ? `<span class="tag piege" title="${esc(pieges.map((r) => r.texte).join(" "))}">⚠️ ${
    pieges.some((r) => r.court.startsWith("Tocard")) ? "Tocard surjoué" : "Souvent surjoué"}</span>` : "")
    + signaux.map((r) => `<span class="tag signal" title="${esc(r.texte)}">🔎 ${esc(r.court)}</span>`).join("");
}

function horseCard(p, c, t) {
  const sel = t && t.nums.includes(p.num);
  const value = p.esperance != null && p.esperance >= 1.15 && (p.p_modele || 0) >= 0.05 ? '<span class="tag good">Sous-coté</span>'
    : p.esperance != null && p.esperance <= 0.8 ? '<span class="tag bad">Surcoté</span>' : "";
  const evo = p.evolution_pct == null ? "" : p.evolution_pct <= -15 ? `<span class="tag good">▼ ${-p.evolution_pct} %</span>`
    : p.evolution_pct >= 25 ? `<span class="tag bad">▲ ${p.evolution_pct} %</span>` : "";
  const res = p.position ? `<span class="tag gold">${p.position === 1 ? "1er" : p.position + "e"}</span>` : "";
  const ex = p.explications;
  const open = st.open.has(p.num);
  return `<div class="card horse ${p.non_partant ? "np" : ""}" data-h="${p.num}">
    <div class="row">
      <div class="num">${p.num}</div>
      <div class="main">
        <div class="nom">${esc(p.nom)} ${p.non_partant ? '<span class="tag bad">Non partant</span>' : ""}</div>
        ${p.role ? `<div class="role">${esc(p.role)}</div>` : ""}
        <div class="muted">${esc(p.jockey || "")}${p.ferrure ? " · " + esc(p.ferrure) : ""}${p.poids ? " · " + p.poids + " kg" : ""}${p.corde && c.groupe === "PLAT" ? " · corde " + p.corde : ""}${p.corde && c.groupe === "TROT" && c.depart_type === "AUTOSTART" ? " · autostart n°" + p.corde : ""}</div>
        ${p.non_partant ? "" : `<div class="bar"><i style="width:${Math.min(100, (p.proba || 0) * 100 * 2)}%"></i></div>
        <div class="muted">Gagnant <b>${pct(p.proba)}</b> · Placé <b>${pct(p.p_place)}</b>${p.p_modele != null ? ` · marché ${pct(p.p_marche)}` : ""} ${value} ${evo} ${res}</div>
        ${(p.reperes || []).length ? `<div class="reperes">${tagsReperes(p.reperes)}</div>` : ""}
        ${p.p_historique != null ? `<div class="muted">📚 Historique <b>${pct(p.p_historique)}</b> (${p.rang_historique}${p.rang_historique === 1 ? "er" : "e"})${p.delaisse ? ' <span class="tag good">Délaissé par les parieurs</span>' : ""}</div>` : ""}`}
      </div>
      <div class="cote"><b>${p.cote ? p.cote.toFixed(1) : "–"}</b><span class="muted">${p.cote_tabac ? "tabac " + p.cote_tabac.toFixed(1) : ""}</span></div>
      ${p.non_partant ? "" : `<button class="add ${sel ? "on" : ""}" data-n="${p.num}" aria-label="Ajouter au ticket">${sel ? "✓" : "+"}</button>`}
    </div>
    ${open && ex ? `<div class="details">
      ${ex.points.length ? `<b>Points forts</b><ul>${ex.points.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      ${(p.reperes || []).length ? `<b>Repères</b> <span class="muted">(tirés de l’historique, sans promesse de gain)</span>
        <ul>${p.reperes.map((r) => `<li>${r.type === "signal" ? "🔎" : "⚠️"} ${esc(r.texte)}</li>`).join("")}</ul>` : ""}
      ${ex.alertes.length ? `<b>Vigilance</b><ul>${ex.alertes.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>` : ""}
      <b>Musique</b> <span class="muted">${esc(p.musique || "–")}</span>
      <ul>${p.musique_decodee.slice(0, 6).map((x) => `<li>${esc(x)}</li>`).join("")}</ul>
      ${ex.historique.dernieres.length ? `<b>Dernières courses connues</b><ul>${ex.historique.dernieres.map((r) =>
        `<li>${esc(r.jour)} · ${r.gagne ? "1er" : r.incident ? "non classé" : r.top3 ? "podium" : "placé " + Math.round(r.score * 100) + "/100"} · ${r.distance} m · ${esc(r.hippodrome || "")}</li>`).join("")}</ul>` : ""}
      <div class="muted">Entraîneur : ${esc(p.entraineur || "–")} · ${p.age || "?"} ans ${esc(p.sexe || "")}</div>
    </div>` : ""}
  </div>`;
}

// ---------------------------------------------------------------- favoris & mouvements du marché (comme l'appli d'origine)
function renderMarche(v) {
  const act = v.partants.filter((p) => !p.non_partant);
  const fmt = (x) => (x == null ? "-" : x.toFixed(1));
  const infos = (p) => `<div class="muted">S/A : ${esc(p.sexe || "-")} (${p.age || "-"} ans)${p.poids ? ` · Poids : ${p.poids.toFixed(1)} kg` : ""}
      · Driver : ${esc(p.jockey || "-")} · Musique : ${esc(p.musique || "-")}${p.ferrure ? " · Ferrure : " + esc(p.ferrure) : ""}</div>`;
  const favoris = act.filter((p) => p.cote != null).sort((a, b) => a.cote - b.cote).slice(0, 3);
  const baisse = act.filter((p) => p.cote != null && p.cote_reference != null && p.cote < p.cote_reference)
    .map((p) => ({ ...p, evo: p.cote - p.cote_reference })).sort((a, b) => a.evo - b.evo).slice(0, 3);
  $("#btn-marche").hidden = true;
  $("#marche").innerHTML = `
    <div class="card"><b>🥇 Top 3 favoris (cote la plus basse)</b>
      ${favoris.length ? favoris.map((p, i) => `<div class="marche-ligne"><b>${["🥇", "🥈", "🥉"][i]} N°${p.num} - ${esc(p.nom)}</b>
        <div>Cote PMU.fr : <b>${fmt(p.cote)}</b> · Cote tabac : <b>${fmt(p.cote_tabac)}</b></div>${infos(p)}</div>`).join("")
        : '<div class="muted">Aucune cote directe disponible pour le moment.</div>'}</div>
    <div class="card"><b>📉 Les chevaux soutenus (baisse de cote)</b>
      ${baisse.length ? baisse.map((p) => `<div class="marche-ligne"><div class="banner ok" style="margin:0 0 4px">N°${p.num} - ${esc(p.nom)} :
        cote passée de <b>${fmt(p.cote_reference)}</b> à <b>${fmt(p.cote)}</b> (${p.evo.toFixed(1)})</div>${infos(p)}</div>`).join("")
        : '<div class="muted">Aucun mouvement significatif à la baisse détecté.</div>'}</div>`;
}

// ---------------------------------------------------------------- sélections par pari (comme l'appli d'origine)
async function renderSelections(c) {
  const box = $("#sel");
  box.innerHTML = '<div class="spinner"></div>';
  let d;
  try { d = await getJSON(`/api/course/${c.course_id}/selections`); } catch (e) { box.innerHTML = `<div class="banner bad">${esc(e.message)}</div>`; return; }
  $("#btn-sel").hidden = true;
  if (!d.selections.length) { box.innerHTML = '<div class="card muted">Pas de sélection : les cotes de cette course ne sont pas encore publiées.</div>'; return; }
  box.innerHTML = d.selections.map((x, i) => `<div class="card selection">
      <div style="font-weight:800">${esc(x.titre)}</div>
      <div class="nums-mini">${x.nums.map((n, j) => `<span class="${x.champ_reduit && j < 2 ? "base" : ""}">${n}</span>`).join("")}</div>
      ${x.champ_reduit ? `<div class="muted">Champ réduit : bases <b>${x.champ_reduit.bases.join(" - ")}</b> · associés
        <b>${x.champ_reduit.associes.join(" - ")}</b> (${x.champ_reduit.combinaisons_champ_reduit} combinaisons)</div>` : ""}
      ${x.aide ? `<div class="muted">${esc(x.aide)}</div>` : ""}
      ${x.proba != null ? `<div class="muted">Chance d'obtenir un rapport : <b>${pct(x.proba)}</b>${x.detail.length > 1
        ? " (" + x.detail.map((y) => esc(y.gain) + " " + pct(y.proba)).join(" · ") + ")" : ""}</div>` : ""}
      ${x.type ? `<button class="btn" data-sel="${i}" style="min-height:44px;font-size:15px">→ Mettre dans mon ticket</button>` : ""}
    </div>`).join("") + `<p class="muted">Classement d'après les ${esc(d.source)}. Seuls les paris proposés sur cette course sont listés.</p>`;
  box.querySelectorAll("[data-sel]").forEach((b) => (b.onclick = () => {
    const x = d.selections[+b.dataset.sel];
    const t = tickets();
    t[c.course_id] = { course_id: c.course_id, label: `R${c.reunion} C${c.course}`, hippo: c.hippodrome, libelle: c.libelle,
      heure: c.heure, paris: c.paris_proposes || [], type: x.type, mise: (t[c.course_id] || {}).mise || 2, nums: x.nums.slice() };
    saveTickets(t);
    b.textContent = "✓ Dans le ticket"; b.disabled = true;
  }));
}

// ---------------------------------------------------------------- écran : ticket
function renderTicket() {
  setHeader("Mon ticket", false);
  const t0 = tickets();
  for (const t of Object.values(t0)) {               // tickets créés avec les anciens codes
    if (ANCIENS[t.type]) t.type = ANCIENS[t.type];
    if (!TYPES[t.type]) t.type = "SIMPLE_PLACE";
  }
  localStorage.setItem("tickets", JSON.stringify(t0));
  const all = Object.values(t0);
  if (!all.length) {
    $("#view").innerHTML = '<div class="card muted">Aucun ticket. Ouvrez une course et touchez <b>+</b> à côté des chevaux à jouer.</div>';
    return;
  }
  $("#view").innerHTML = '<div class="grille">' + all.map((t) => {
    const [lib, min, max] = TYPES[t.type];
    const ok = t.nums.length >= min && t.nums.length <= max;
    const types = typesDe(t);
    const nonPropose = t.paris && t.paris.length && !t.paris.includes(t.type);
    return `<div class="card ticket" data-t="${esc(t.course_id)}">
      <div class="big">${esc(t.label)}</div>
      <div style="font-weight:700">${esc(t.hippo || "")} · ${esc(t.heure || "")}</div>
      <div class="muted">${esc(t.libelle || "")}</div>
      <div style="margin-top:10px"><select data-type>${types.concat(types.includes(t.type) ? [] : [t.type]).map((k) =>
        `<option value="${k}" ${k === t.type ? "selected" : ""}>${TYPES[k][0]}</option>`).join("")}</select></div>
      ${nonPropose ? `<div class="banner bad" style="margin:8px 0 0">Ce pari n'est pas proposé sur cette course.</div>` : ""}
      <div class="big" style="margin-top:12px;font-size:24px">${esc(lib.toUpperCase())}</div>
      <div class="nums">${t.nums.map((n) => `<span>${n}</span>`).join("")}</div>
      ${ok ? "" : `<div class="banner warn" style="margin:0">Ce pari se joue avec ${min === max ? min : min + " à " + max} cheval(aux).</div>`}
      <div data-proba class="muted"></div>
      <label class="muted">Mise de base (€)</label><input type="number" min="0.5" step="0.5" value="${t.mise}" data-mise>
      <button class="btn ghost" data-open>Voir la course</button>
      <button class="btn ghost" data-del>Supprimer ce ticket</button>
    </div>`;
  }).join("") + '</div><p class="muted">Affichez cet écran au comptoir ou recopiez-le sur votre fiche. Le ticket est gardé sur ce téléphone.</p>';
  document.querySelectorAll("[data-t]").forEach((el) => {
    const id = el.dataset.t;
    el.querySelector("[data-type]").onchange = (e) => { const t = tickets(); t[id].type = e.target.value; saveTickets(t); renderTicket(); };
    el.querySelector("[data-mise]").onchange = (e) => { const t = tickets(); t[id].mise = +e.target.value; saveTickets(t); };
    el.querySelector("[data-del]").onclick = () => { const t = tickets(); delete t[id]; saveTickets(t); renderTicket(); };
    el.querySelector("[data-open]").onclick = () => { selectTab("courses", false); if (enBureau()) renderProgramme(); openCourse(id); };
    remplirProbaTicket(el, tickets()[id]);
  });
}

async function remplirProbaTicket(el, t) {
  const [, min, max] = TYPES[t.type];
  if (t.nums.length < min || t.nums.length > max) return;
  try {
    const r = await fetch("/api/ticket/proba", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ course_id: t.course_id, type: t.type, nums: t.nums }) });
    const d = await r.json();
    if (!r.ok || d.proba == null) { el.querySelector("[data-proba]").textContent = d.message || ""; return; }
    el.querySelector("[data-proba]").innerHTML = `<div class="stat" style="margin:6px 0;text-align:left">
        Chance d'obtenir un rapport : <b>${pct(d.proba)}</b>
        ${d.detail.length > 1 ? `<ul style="margin:4px 0 0;padding-left:18px">${d.detail.map((x) => `<li>${esc(x.gain)} : ${pct(x.proba)}</li>`).join("")}</ul>` : ""}
        <div class="muted">${d.combinaisons > 1 ? d.combinaisons + " combinaisons · " : ""}Estimation d'après les ${esc(d.source)}.</div></div>`;
  } catch (e) { /* hors ligne : on affiche le ticket sans les chances */ }
}

// ---------------------------------------------------------------- écran : bilan
const DISC_COURT = { TROT: "Trot", PLAT: "Plat", OBSTACLE: "Obstacle" };

function carteExamen(m) {
  const g = Object.entries((m && m.groupes) || {}).filter(([, v]) => v.gagnant_modele != null && v.courses);
  if (!g.length) return `<div class="card large"><b>📚 L’examen sur l’historique</b><div class="muted" style="margin-top:4px">
    Pas encore fait : il a lieu après le téléchargement de l’historique, puis chaque lundi.</div></div>`;
  const n = g.reduce((t, [, v]) => t + v.courses, 0);
  const moy = (k) => g.reduce((t, [, v]) => t + (typeof v[k] === "object" ? v[k]?.roi ?? 0 : v[k]) * v.courses, 0) / n;
  const lignes = [...g.map(([k, v]) => [DISC_COURT[k] || k, v.courses, v.gagnant_modele, v.gagnant_favori,
    v.roi_sg_modele?.roi, v.roi_sg_favori?.roi]),
    ["Toutes", n, moy("gagnant_modele"), moy("gagnant_favori"), moy("roi_sg_modele"), moy("roi_sg_favori")]];
  const tot = lignes[lignes.length - 1], [voy, txt] = verdictPc(tot[2], tot[3]);
  const periode = (g[0][1].test || "").split(" (")[0].split(" → ").map(jourFr).join(" au ");
  return `<div class="card large"><b>📚 L’examen sur l’historique</b>
    <div class="muted" style="margin-top:4px">On a caché à l’appli les derniers mois de l’historique téléchargé (du ${esc(periode)}),
      puis on lui a demandé de pronostiquer ces ${n.toLocaleString("fr-FR")} courses sans connaître les résultats. Refait chaque lundi.</div>
    <div class="gros-verdict">${voy} Son n°1 a gagné <b>${pc(tot[2])}</b> des courses, le favori <b>${pc(tot[3])}</b> : ${txt}.</div>
    <table><tr><th></th><th>Courses</th><th>N°1 appli gagne</th><th>Favori gagne</th><th>Verdict</th></tr>
      ${lignes.map((l, i) => `<tr${i === lignes.length - 1 ? ' class="total"' : ""}><td>${esc(l[0])}</td><td>${l[1].toLocaleString("fr-FR")}</td>
        <td>${pc(l[2])}</td><td>${pc(l[3])}</td><td>${verdictPc(l[2], l[3])[0]}</td></tr>`).join("")}</table>
    <div class="muted" style="margin-top:6px">Rendement en misant 1 € gagnant à chaque course : appli ${roiCourt(tot[4])}, favori ${roiCourt(tot[5])}
      (négatif presque toujours : le PMU garde 15 à 30 % des mises).</div></div>`;
}

function carteDirect(b, jours) {
  const a = b.strategies.modele, f = b.strategies.favori, n = a.mises;
  const [voy, txt] = verdictPc(a.taux_gagnant, f.taux_gagnant);
  return `<div class="card large"><b>📅 Les vrais pronostics, depuis l’installation</b>
    <div class="muted" style="margin-top:4px">Notés 3 minutes avant chaque départ, sans pouvoir être changés, puis comparés à l’arrivée.
      C’est la preuve la plus sûre, mais elle se remplit petit à petit : quelques dizaines de courses par jour.</div>
    <div class="chips" style="margin-top:8px">${[[7, "7 jours"], [30, "30 jours"], [90, "90 jours"], [0, "Tout"]].map(([j, l]) =>
      `<button class="chip ${j === jours ? "active" : ""}" data-j="${j}">${l}</button>`).join("")}</div>
    ${!n ? `<div class="muted">Aucune course terminée sur cette période.</div>` : `
    <div class="gros-verdict">${n < 300 ? "⏳" : voy} Son n°1 a gagné <b>${pc(a.taux_gagnant)}</b> des courses, le favori <b>${pc(f.taux_gagnant)}</b>${n < 300 ? "." : ` : ${txt}.`}</div>
    ${n < 300 ? `<div class="muted">${n} course${n > 1 ? "s" : ""} sur les 300 nécessaires pour conclure : trop tôt, le hasard pèse encore trop.
      En attendant, fiez-vous à l’examen ci-dessus.</div><div class="jauge"><i style="width:${Math.round(n / 3)}%"></i></div>` : ""}
    <div class="muted" style="margin-top:6px">Rendement en misant 1 € gagnant : appli ${roiCourt(a.roi_simple_gagnant)}, favori ${roiCourt(f.roi_simple_gagnant)}.
      ${b.courses_evaluees} course(s) comptée(s)${b.en_attente ? `, ${b.en_attente} en attente d’arrivée` : ""}.</div>`}</div>`;
}

// ---------------------------------------------------------------- piste à l'essai : le mérite délaissé
// 📚 Historique n°1 hors des 3 favoris, 1 € gagnant. Suivi sur les vrais pronostics, PAS intégré aux sélections :
// n'y entrera que si la fourchette à 95 % reste au-dessus de zéro (règle de la plus-value prouvée).
function carteEssai(b) {
  const s = b.strategies.historique;
  if (!s) return "";
  const n = s.mises, ic = s.ic95_roi_sg;
  const verdict = n < 300 ? `⏳ Trop tôt : <b>${n}</b> course${n > 1 ? "s" : ""} jouée${n > 1 ? "s" : ""} sur les 300 nécessaires.`
    : ic && ic[0] > 0 ? "✅ Plus-value prouvée : même le bas de la fourchette est positif."
    : ic && ic[1] < 0 ? "❌ À abandonner : même le haut de la fourchette est négatif."
    : "🤔 Pas encore tranché : la fourchette passe par zéro.";
  return `<div class="card large"><b>🔬 Piste à l’essai : le mérite délaissé</b>
    <div class="muted" style="margin-top:4px">1 € gagnant sur le <b>n°1 de 📚 Historique</b>, seulement quand les parieurs ne le mettent
      <b>pas dans leurs 3 favoris</b>. Suivi pour savoir s’il mérite d’entrer dans les sélections : <b>pas encore conseillé</b>.</div>
    <div class="grid3" style="margin-top:8px">
      <div class="stat"><b>${n}</b>courses jouées</div>
      <div class="stat"><b>${pc(s.taux_gagnant)}</b>gagnées</div>
      <div class="stat"><b>${roiTxt(s.roi_simple_gagnant)}</b>rendement</div></div>
    <div class="gros-verdict" style="margin-top:8px">${verdict}</div>
    ${n < 300 ? `<div class="jauge"><i style="width:${Math.min(100, Math.round(n / 3))}%"></i></div>` : ""}
    <div class="muted" style="margin-top:6px">${ic ? `Fourchette du rendement : ${roiCourt(ic[0])} à ${roiCourt(ic[1])}. ` : ""}Placé :
      ${pc(s.taux_place)}, rendement placé ${roiCourt(s.roi_simple_place)}. Retenu dans ${s.mises} des ${s.courses_suivies || 0} courses notées.</div>
    <details class="aide"><summary>Pourquoi cette piste ?</summary>
      <p>Étude sur l’historique (5 876 courses jamais vues, décembre 2026) : ce cheval était retenu dans 18 % des courses,
        gagnait 1 fois sur 10 et rapportait <b>+26 %</b> en simple gagnant… mais avec une fourchette de −5 % à +66 % :
        le hasard ne peut pas être écarté. C’est le seul filtre positif sur les deux périodes testées.</p>
      <p>Il gagne rarement : de longues séries sans gain sont normales, le rendement vient de quelques grosses cotes.
        Compté seulement sur les pronostics notés depuis la version 2.0.40.</p></details></div>`;
}

// ---------------------------------------------------------------- les 4 premiers du classement, rang par rang
// Examen (courses jamais vues, refait chaque lundi) ou vrais pronostics figés ; appli / favoris / 📚 Historique.
function rangsExamen(m, disc) {
  const G = Object.entries((m && m.groupes) || {}).filter(([g, v]) => v.rangs_modele && (disc === "TOUTES" || g === disc));
  if (!G.length) return null;
  const H = (m.historique && m.historique.groupes) || {};
  const fusion = (liste) => {                       // moyenne pondérée par le nombre de courses, rang par rang
    const L = liste.filter(Boolean);
    if (!L.length) return null;
    const rg = [1, 2, 3, 4].map((k) => {
      const xs = L.map((x) => x.rangs.find((r) => r.rang === k)).filter((r) => r && r.courses);
      const n = xs.reduce((t, r) => t + r.courses, 0);
      const moy = (c) => (n ? xs.reduce((t, r) => t + (r[c] ?? 0) * r.courses, 0) / n : null);
      return { rang: k, courses: n, gagnant: moy("gagnant"), place: moy("place") };
    });
    const n = L.reduce((t, x) => t + x.courses, 0);
    const moy = (c) => L.reduce((t, x) => t + (x[c] ?? 0) * x.courses, 0) / n;
    return { rangs: rg, courses: n, hasard_gagnant: moy("hasard_gagnant"), hasard_place: moy("hasard_place") };
  };
  return { appli: fusion(G.map(([, v]) => v.rangs_modele)), favori: fusion(G.map(([, v]) => v.rangs_favori)),
           historique: fusion(G.map(([g]) => H[g] && H[g].rangs_historique)) };
}

function carteRangs(m, b) {
  st.rg = st.rg || { source: "examen", disc: "TOUTES", mesure: "place" };
  const o = st.rg;
  let d, n, hasard = null;
  if (o.source === "examen") {
    d = rangsExamen(m, o.disc);
    n = d && d.appli ? d.appli.courses : 0;
    if (d && d.appli) hasard = o.mesure === "place" ? d.appli.hasard_place : d.appli.hasard_gagnant;
  } else {
    const r = (b.rangs || {})[o.disc] || {};
    d = r.appli ? { appli: { rangs: r.appli }, favori: { rangs: r.favori } } : null;
    n = r.appli ? r.appli[0].courses : 0;
  }
  const chips = (cle, choix) => `<div class="chips">${choix.map(([v, l]) =>
    `<button class="chip ${o[cle] === v ? "active" : ""}" data-rg="${cle}:${v}">${l}</button>`).join("")}</div>`;
  const col = [["appli", "🎯 Appli"], ["favori", "⭐ Favoris"]].concat(o.source === "examen" ? [["historique", "📚 Historique"]] : []);
  let corps;
  if (!d || !d.appli) {
    corps = `<div class="muted" style="margin-top:6px">${o.source === "examen"
      ? "Disponible après le prochain examen (chaque lundi, ou après le téléchargement de l’historique)."
      : "Aucune course terminée pour l’instant : les vrais pronostics se remplissent chaque jour."}</div>`;
  } else {
    const val = (src, k) => { const r = d[src] && d[src].rangs.find((x) => x.rang === k); return r ? r[o.mesure] : null; };
    const lignes = [1, 2, 3, 4].map((k) => {
      const vs = col.map(([src]) => val(src, k));
      const tri = vs.filter((v) => v != null).sort((x, y) => y - x);
      const max = tri.length > 1 && tri[0] - tri[1] >= 0.01 ? tri[0] : null;   // en vert seulement s'il devance d'1 point
      return `<tr><td class="rg-n">n°${k}</td>${vs.map((v) => `<td><span class="${v != null && v === max ? "rg-top" : ""}">${pc(v)}</span>
        <i class="rg-barre" style="width:${v == null ? 0 : Math.round(v * 100)}%"></i></td>`).join("")}</tr>`;
    }).join("");
    const ecart = [1, 2, 3, 4].reduce((t, k) => t + ((val("appli", k) ?? 0) - (val("favori", k) ?? 0)), 0) / 4;
    const verdict = n < 300 ? `⏳ ${n} course${n > 1 ? "s" : ""} : trop peu pour conclure, le hasard pèse encore.`
      : Math.abs(ecart) < 0.01 ? "🟡 Le classement de l’appli fait <b>comme celui des parieurs</b>, rang par rang."
      : ecart > 0 ? "🟢 En moyenne sur les 4 rangs, l’appli fait <b>un peu mieux</b> que le classement des parieurs."
      : "🔴 En moyenne sur les 4 rangs, l’appli fait <b>un peu moins bien</b> que le classement des parieurs.";
    corps = `<table class="rangs"><tr><th></th>${col.map(([, l]) => `<th>${l}</th>`).join("")}</tr>${lignes}</table>
      <div class="gros-verdict" style="font-size:15px">${verdict}</div>
      <div class="muted">${o.mesure === "place" ? "% de courses où ce cheval finit dans les 3 premiers." : "% de courses où ce cheval gagne."}
        ${hasard != null ? `Au hasard, un cheval ${o.mesure === "place" ? "finit dans les 3 premiers" : "gagne"} ${pc(hasard)} des fois.` : ""}
        ${n ? `${n.toLocaleString("fr-FR")} courses.` : ""}</div>`;
  }
  const parCotes = Object.entries((m && m.groupes) || {}).filter(([, v]) => v.statut === "non_adopte").map(([g]) => DISC_COURT[g] || g);
  corps += `<details class="aide" style="margin-top:8px"><summary>Que veulent dire Appli, Favoris, Historique ?</summary>
    <p><b>🎯 Appli</b> : chevaux classés par la chance de gagner affichée dans la fiche de course (« Gagnant x % »),
      qui mélange la cote et la valeur du cheval (forme, jockey, ferrure…).</p>
    <p><b>⭐ Favoris</b> : chevaux classés par la cote, la plus petite d’abord : ce que jouent les parieurs.</p>
    <p><b>📚 Historique</b> : chevaux classés par la note 📚 Historique de la fiche, la valeur des chevaux seule
      (forme, carrière, régularité, jockey et entraîneur, chronos au trot…), <b>sans jamais regarder la cote</b>.</p>
    ${parCotes.length ? `<p>⚠️ ${parCotes.join(", ")} : la formule de l’appli n’a pas encore prouvé qu’elle faisait mieux que les cotes ;
      la fiche affiche donc les chances tirées des cotes et son classement est celui des favoris. Dans <b>📚 Examen</b>, la colonne
      Appli mesure quand même sa formule (pour voir si elle progresse) ; dans <b>📅 Vrais pronostics</b>, elle montre ce qui était
      affiché à l’écran.</p>` : ""}</details>`;
  return `<div class="card large" id="rangs"><b>🔢 Les 4 premiers du classement : gagnent-ils, se placent-ils ?</b>
    <div class="muted" style="margin-top:4px">Pour le n°1, le n°2, le n°3 et le n°4 de l’appli, comparés au 1er, 2ᵉ, 3ᵉ et 4ᵉ favori
      des parieurs (et au classement 📚 Historique).</div>
    <div style="margin-top:8px">${chips("source", [["examen", "📚 Examen"], ["direct", "📅 Vrais pronostics"]])}
    ${chips("disc", [["TOUTES", "Toutes"], ["TROT", "Trot"], ["PLAT", "Plat"], ["OBSTACLE", "Obstacle"]])}
    ${chips("mesure", [["place", "Placé (3 premiers)"], ["gagnant", "Gagnant"]])}</div>${corps}</div>`;
}

function brancherRangs(m, b) {
  document.querySelectorAll("[data-rg]").forEach((x) => (x.onclick = () => {
    const [cle, v] = x.dataset.rg.split(":");
    st.rg[cle] = v;
    $("#rangs").outerHTML = carteRangs(m, b);
    brancherRangs(m, b);
  }));
}

async function renderBilan(jours = st.bilanJours ?? 0) {
  st.bilanJours = jours;
  setHeader("Bilan : l’appli tombe-t-elle juste ?", false);
  loading();
  let b, m;
  try { [b, m] = await Promise.all([getJSON(`/api/bilan${jours ? "?jours=" + jours : ""}`), getJSON("/api/modele")]); }
  catch (e) { return showError(e); }
  const S = b.strategies;
  const bloc = (k, titre, aide) => {
    const s = S[k];
    return `<div class="card"><div style="font-weight:800">${titre}</div><div class="muted">${aide}</div>
      <div class="grid3" style="margin-top:8px">
        <div class="stat"><b>${s.mises}</b>courses</div>
        <div class="stat"><b>${pc(s.taux_gagnant)}</b>gagnées</div>
        <div class="stat"><b>${roiTxt(s.roi_simple_gagnant)}</b>rendement</div></div>
      <div class="muted" style="margin-top:6px">Placé : ${pc(s.taux_place)} des courses, rendement ${roiCourt(s.roi_simple_place)}.</div></div>`;
  };
  const vert = (n, d) => (n != null && d.arrivee[0] === n ? ` class="pos"` : "");
  $("#view").innerHTML = `
    <details class="aide"><summary>Comment lire cette page ?</summary>
      <p>Une seule question : <b>si je suivais le n°1 de l’appli, gagnerais-je plus souvent qu’en jouant le favori du PMU</b>
        (la plus petite cote) ? Cette page ne parle pas de la course du jour : c’est le carnet de notes de l’appli.</p>
      <p><b>📚 L’examen</b> utilise l’année d’historique téléchargée : des milliers de courses, réponse immédiate.
        <b>📅 Les vrais pronostics</b> sont ceux notés avant chaque départ depuis l’installation : moins nombreux au début,
        mais impossibles à arranger.</p>
      <p><b>Rendement</b> : ce qu’on aurait gagné ou perdu en misant 1 € à chaque course. -8 % = 8 % des mises perdues.
        Il est presque toujours négatif, car le PMU garde sa part : comparez-le à celui du favori.</p></details>
    <div class="grille">
    ${carteExamen(m)}
    ${carteDirect(b, jours)}
    ${carteRangs(m, b)}
    ${carteEssai(b)}
    </div>
    <details class="aide"><summary>Voir le détail des vrais pronostics</summary>
      <div class="grille trois" style="margin-top:8px">
      ${bloc("modele", "🎯 Le n°1 de l’appli", "On mise sur le cheval que l’appli classe premier.")}
      ${bloc("favori", "⭐ Le favori du PMU", "On mise sur la plus petite cote, au même moment.")}
      ${bloc("value", "💎 Les chevaux sous-cotés", "On ne mise que si la cote paie nettement plus que la chance estimée par l’appli.")}
      </div>
      <div class="card"><b>Dernières courses</b> <span class="muted">(en vert : il a gagné)</span>
        <table><tr><th>Course</th><th>N°1 appli</th><th>Favori</th><th>Arrivée</th></tr>
        ${b.detail.slice(0, 40).map((d) => `<tr><td>${esc(d.jour.slice(5))} ${esc(d.course)}</td><td${vert(d.modele, d)}>${d.modele ?? "–"}</td>
          <td${vert(d.favori, d)}>${d.favori ?? "–"}</td><td>${d.arrivee.join("-")}</td></tr>`).join("")}</table></div></details>
    <div id="suivi"></div>`;
  document.querySelectorAll("[data-j]").forEach((x) => (x.onclick = () => renderBilan(+x.dataset.j || 0)));
  brancherRangs(m, b);
  renderSuivi();
}

// ---------------------------------------------------------------- suivi de fiabilité des sélections par pari
function courbeSVG(pts) {
  if (!pts || pts.length < 2) return "";
  const W = 320, H = 110, ys = pts.map((p) => p[1]);
  const lo = Math.min(0, ...ys), hi = Math.max(0, ...ys), sp = hi - lo || 1;
  const X = (i) => (i / (pts.length - 1)) * W, Y = (y) => H - ((y - lo) / sp) * H;
  const d = pts.map((p, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(p[1]).toFixed(1)}`).join("");
  const fin = ys[ys.length - 1];
  return `<svg class="courbe" viewBox="-2 -4 ${W + 4} ${H + 8}" preserveAspectRatio="none" role="img"
      aria-label="Résultat cumulé : ${euros(fin)}">
    <line x1="0" x2="${W}" y1="${Y(0)}" y2="${Y(0)}" class="zero"/>
    <path d="${d}" class="${fin >= 0 ? "up" : "down"}"/></svg>
    <div class="muted" style="display:flex;justify-content:space-between"><span>${esc(pts[0][0])}</span>
      <span>${euros(fin)}</span><span>${esc(pts[pts.length - 1][0])}</span></div>`;
}

async function renderSuivi(reutiliser = false) {
  const box = $("#suivi"); if (!box) return;
  st.suiviSource ??= "reconstitue"; st.suiviGroupe ??= "";   // l’examen sur l’historique d’abord, comme en haut de page
  let s = reutiliser ? st.lastSuivi : null;
  if (!s) {
    box.innerHTML = '<div class="card muted">Calcul du suivi des sélections…</div>';
    const j = st.bilanJours || 0;
    try { s = await getJSON(`/api/suivi?source=${st.suiviSource}&jours=${j}&groupe=${st.suiviGroupe}`); }
    catch (e) { box.innerHTML = `<div class="banner bad">${esc(e.message)}</div>`; return; }
    st.lastSuivi = s;
  }
  const rc = s.reconstitution;
  const chips = (k, items) => `<div class="chips">${items.map(([v, l]) =>
    `<button class="chip ${st[k] === v ? "active" : ""}" data-${k}="${v}">${l}</button>`).join("")}</div>`;
  const ligne = (x) => {
    const f = x.favoris, open = st.suiviOpen === x.titre;
    return `<div class="card suivi ${open ? "large" : ""}" data-titre="${esc(x.titre)}">
      <div style="font-weight:800">${esc(x.titre)}</div>
      <div class="grid3" style="margin-top:8px">
        <div class="stat"><b>${x.courses}</b>courses</div>
        <div class="stat"><b>${pct(x.taux)}</b>touchées</div>
        <div class="stat"><b>${roiTxt(x.rendement)}</b>rendement</div></div>
      <div class="muted" style="margin-top:6px">Le même pari avec les favoris : touché ${pct(f.taux)}, rendement ${roiCourt(f.rendement)}.
        ${x.rendement != null && f.rendement != null ? (roiCourt(x.rendement) === roiCourt(f.rendement) ? "<b>Pareil que les favoris.</b>"
          : x.rendement > f.rendement ? "<b>Mieux que les favoris.</b>" : "<b>Moins bien que les favoris.</b>") : ""}</div>
      ${open ? `<div class="details">
        ${courbeSVG(x.courbe)}
        <div class="muted">Courbe : ce que vous auriez gagné ou perdu au total, course après course, en misant 1 € par combinaison.</div>
        <b>Selon le degré de confiance de la course</b><table><tr><th></th><th>Courses</th><th>Touchées</th><th>Rendement</th></tr>
          ${Object.entries(x.par_voyant).map(([v, r]) => `<tr><td>${esc(v)}</td><td>${r.courses}</td><td>${pct(r.taux)}</td><td>${roiTxt(r.rendement)}</td></tr>`).join("")}</table>
        ${Object.keys(x.niveaux).length ? `<b>Ce qui a été touché</b><ul>${Object.entries(x.niveaux).map(([k, n]) =>
          `<li>${esc(k)} : ${n} fois</li>`).join("")}</ul>` : ""}
        ${x.ic95_rendement ? `<div class="muted">${x.ic95_rendement[0] > 0 ? "✅ Gagnant de façon sûre sur cette période (pas seulement de la chance)."
          : x.ic95_rendement[1] < 0 ? "❌ Perdant de façon sûre sur cette période."
          : "❔ Impossible de trancher : avec ce nombre de courses, le hasard peut suffire à expliquer le résultat."}
          (Rendement probable entre ${roiCourt(x.ic95_rendement[0])} et ${roiCourt(x.ic95_rendement[1])}.)</div>` : ""}
      </div>` : '<div class="muted" style="margin-top:4px">Toucher pour voir la courbe et le détail</div>'}
    </div>`;
  };
  box.innerHTML = `
    <h3 style="margin:16px 4px 6px">🎯 Et les sélections par pari (Quinté+, Tiercé, Couplé…) ?</h3>
    ${chips("suiviSource", [["reconstitue", "📚 Examen sur l’historique"], ["direct", "📅 Vrais pronostics"]])}
    ${chips("suiviGroupe", [["", "Toutes"], ["TROT", "Trot"], ["PLAT", "Plat"], ["OBSTACLE", "Obstacle"]])}
    <div class="banner info" style="margin:0 0 10px">${st.suiviSource === "direct"
      ? "Les vrais pronostics : sélections notées 3 min avant chaque départ depuis l’installation, puis comparées à l’arrivée et aux vrais rapports."
      : `L’examen sur l’historique : sélections refaites sur des courses passées que l’appli n’avait jamais vues${rc ? ` (depuis le ${esc(jourFr(rc.debut))}, ${rc.courses} courses)` : ""},
         sans connaître la suite.`}
      Rendement : comme si on misait 1 € par combinaison, sans aucun jeu réel. ${s.courses_evaluees} course(s) évaluée(s)${s.du ? ` du ${esc(jourFr(s.du))} au ${esc(jourFr(s.au))}` : ""}${s.en_attente ? `, ${s.en_attente} en attente d’arrivée` : ""}.</div>
    ${s.avertissement ? `<div class="banner warn" style="margin:0 0 10px">${esc(s.avertissement)}</div>` : ""}
    ${s.selections.length ? `<div class="grille">${s.selections.map(ligne).join("")}</div>` : `<div class="card muted">${st.suiviSource === "direct"
      ? "Pas encore de sélection figée avec son arrivée : le suivi en direct démarre avec le collecteur. Voir « 📚 Examen sur l’historique »."
      : "Pas encore de reconstitution : elle est calculée après chaque entraînement du modèle."}</div>`}`;
  box.querySelectorAll("[data-suiviSource]").forEach((b) => (b.onclick = () => { st.suiviSource = b.dataset.suivisource; renderSuivi(); }));
  box.querySelectorAll("[data-suiviGroupe]").forEach((b) => (b.onclick = () => { st.suiviGroupe = b.dataset.suivigroupe; renderSuivi(); }));
  box.querySelectorAll("[data-titre]").forEach((c) => (c.onclick = () => {
    st.suiviOpen = st.suiviOpen === c.dataset.titre ? null : c.dataset.titre; const y = window.scrollY; renderSuivi(true).then(() => window.scrollTo(0, y));
  }));
}

// ---------------------------------------------------------------- écran : santé
const dureeTxt = (sec) => (sec < 120 ? `${sec} s` : sec < 7200 ? `${Math.round(sec / 60)} min`
  : sec < 172800 ? `${Math.round(sec / 3600)} h` : `${Math.round(sec / 86400)} jours`);
const bandeauxRattrapage = (s) => `
  ${s.restauration && s.restauration.etat === "a_rattraper" ? `<div class="banner info" style="margin:8px 0 0">♻️ Sauvegarde
    restaurée : le collecteur lance le rattrapage des jours manquants dans la minute.</div>` : ""}
  ${s.historique && s.historique.etat === "en_cours" ? (s.historique.motif === "restauration"
    ? `<div class="banner info" style="margin:8px 0 0">♻️ Rattrapage après restauration : ${esc(s.historique.progression || "")}
      jours rechargés. Le modèle sera ensuite réentraîné et le suivi reconstitué (quelques minutes).</div>`
    : `<div class="banner info" style="margin:8px 0 0">⏳ Téléchargement de
    l’historique en cours : ${esc(s.historique.progression || "")} jours. L’appli fonctionne déjà (probabilités du marché) ;
    le modèle sera entraîné automatiquement à la fin.</div>`) : ""}`;

const DISCIPLINE = { TROT: "Trot", PLAT: "Plat", OBSTACLE: "Obstacle (haies, steeple, cross)" };
function modeleGroupe(k, v, h) {
  const etat = v.statut === "adopte" ? "✅ L’appli calcule ses propres chances"
    : v.statut === "non_adopte" ? "📊 Chances tirées des cotes (la formule n’a pas prouvé qu’elle faisait mieux)"
    : v.statut === "donnees_insuffisantes" ? "📊 Chances tirées des cotes (pas encore assez de courses pour tester)" : esc(v.statut);
  let n1 = "";
  if (v.gagnant_modele != null) {
    const mieux = v.gagnant_modele > v.gagnant_favori + 0.005, pire = v.gagnant_modele < v.gagnant_favori - 0.005;
    n1 = `<div class="muted">Sur ${v.courses ? v.courses.toLocaleString("fr-FR") + " " : ""}courses récentes : le n°1 de l’appli a gagné
      <b>${pc(v.gagnant_modele)}</b> des courses, le favori <b>${pc(v.gagnant_favori)}</b>.
      Rendement en misant 1 € gagnant : appli ${roiCourt(v.roi_sg_modele?.roi)}, favori ${roiCourt(v.roi_sg_favori?.roi)}.</div>
      ${v.statut === "adopte" && !mieux ? `<div class="muted">👉 Ses chances sont plus justes pour l’ensemble des chevaux, mais son n°1 ne
        gagne ${pire ? "pas aussi souvent" : "pas plus souvent"} que le favori.</div>` : ""}
      ${v.statut !== "adopte" && mieux ? `<div class="muted">👉 Son n°1 a un peu mieux fait que le favori, mais l’écart reste trop faible
        pour être sûr que ce n’est pas de la chance.</div>` : ""}
      <details style="margin-top:2px"><summary class="muted" style="cursor:pointer">Détails techniques</summary>
        <div class="muted">Test du ${esc(v.test || "")} : gagnant ${(v.gagnant_modele * 100).toFixed(1)} % (favori ${(v.gagnant_favori * 100).toFixed(1)} %),
          rendement ${roiTxt(v.roi_sg_modele?.roi)} (favori ${roiTxt(v.roi_sg_favori?.roi)}).</div></details>`;
  }
  const LIB = { vitesse: "⏱️ Chronos du trot", corde: "🏁 Place à l’autostart", ferrure: "🔧 Regarni et déferrage jour J" };
  const vit = (v.variantes || (v.variante ? [v.variante] : [])).filter((va) => LIB[va.nom]).map((va) =>
    `<div class="muted">${LIB[va.nom]} : ${va.retenue ? "<b>pris en compte</b> dans le calcul des chances (gain sûr sur les courses récentes)"
      : "testé à chaque réentraînement, <b>pas encore pris en compte</b> (pas de gain prouvé ; reste dans la note 📚 Historique)"}.</div>`).join("");
  const LIB_H = { sexe: "♀️ Femelle face aux mâles" };
  const hv = ((h && h.variantes) || []).filter((va) => LIB_H[va.nom]).map((va) =>
    `<div class="muted">${LIB_H[va.nom]} : ${va.retenue ? "<b>prise en compte</b> dans la note 📚 Historique (plus-value sûre sur les courses récentes)"
      : "testée à chaque réentraînement, <b>pas prise en compte</b> dans la note 📚 Historique (pas de plus-value prouvée)"}.</div>`).join("");
  return `<div style="margin-top:10px"><b>${esc(DISCIPLINE[k] || k)}</b> : ${etat}${n1}${vit}${hv}</div>`;
}

// ---------------------------------------------------------------- écran : santé (ce qu'on regarde)
async function renderSante() {
  setHeader("Santé de l'appli", false);
  loading();
  let s, m;
  try { [s, m] = await Promise.all([getJSON("/api/sante"), getJSON("/api/modele")]); } catch (e) { return showError(e); }
  const g = m.groupes || {};
  $("#version").textContent = "Version " + s.version;
  $("#view").innerHTML = `<div class="grille">
    <div class="card"><b>Collecteur automatique</b><div class="${s.collecteur.ok ? "pos" : "neg"}" style="margin-top:4px">
      ${s.collecteur.ok ? "✅ En marche" : "⚠️ Arrêté ou en retard"} ${s.collecteur.dernier_signe_de_vie_s != null ? `(dernier signe de vie il y a ${dureeTxt(s.collecteur.dernier_signe_de_vie_s)})` : ""}</div>
      <div class="muted">Relève les cotes, fige les pronostics 3 min avant chaque départ, récupère les arrivées.</div>
      ${bandeauxRattrapage(s)}</div>
    <div class="card"><b>Base de données</b>
      <div class="grid3" style="margin-top:8px">
        <div class="stat"><b>${(s.base.courses_terminees || 0).toLocaleString("fr-FR")}</b>courses</div>
        <div class="stat"><b>${(s.base.predictions_figees || 0).toLocaleString("fr-FR")}</b>pronostics figés</div>
        <div class="stat"><b>${s.base.du ? jourFr(s.base.du).slice(0, 5) + "→" + jourFr(s.base.au).slice(0, 5) : "–"}</b>période</div></div>
      <div class="muted" style="margin-top:6px">${s.base.du ? `Du ${jourFr(s.base.du)} au ${jourFr(s.base.au)}. ` : ""}Rien n’est jamais
        effacé : l’historique grandit d’environ 350 Mo par an. Sauvegardes : onglet 💾 Sauvegarde.</div></div>
    <div class="card"><b>Le calcul des chances (modèle)</b>
      <div class="muted" style="margin-top:4px">La formule de l’appli mélange la cote, la forme, le jockey, la ferrure… Chaque lundi,
        elle est retestée sur les 3 derniers mois de courses (qu’elle n’a pas apprises). Elle n’est utilisée que si ses chances
        sont plus justes que celles des cotes ; sinon l’appli affiche les chances des cotes.</div>
      ${m.statut === "absent" ? '<div class="muted" style="margin-top:6px">Pas encore de formule : les chances affichées viennent des cotes. Le collecteur la calcule automatiquement.</div>' : ""}
      ${Object.entries(g).map(([k, v]) => modeleGroupe(k, v, (m.historique?.groupes || {})[k])).join("")}
      ${m.version ? `<div class="muted" style="margin-top:8px">Dernier test : ${esc(m.version.slice(6, 8) + "/" + m.version.slice(4, 6) + " à " + m.version.slice(9, 11) + "h" + m.version.slice(11, 13))}.</div>` : ""}
    </div>
    <div class="card large"><b>Journal</b><table class="journal">${(s.journal || []).map((j) =>
      `<tr><td>${new Date(j.ts).toLocaleString("fr-FR")}</td><td>${esc(j.niveau)}</td><td>${esc(j.message)}</td></tr>`).join("") || "<tr><td>Rien à signaler</td></tr>"}</table></div>
    </div>
    <p class="muted mobile-seul">Version ${esc(s.version)}</p>`;
}

// ---------------------------------------------------------------- écran : sauvegarde (ce qu'on fait)
async function renderSauvegarde() {
  setHeader("Sauvegardes", false);
  loading();
  let e, s;
  try { [e, s] = await Promise.all([getJSON("/api/sauvegarde/etat"), getJSON("/api/sante")]); } catch (x) { return showError(x); }
  $("#version").textContent = "Version " + s.version;
  const nc = e.nextcloud;
  const ncOk = nc.dernier_resultat && nc.dernier_resultat.startsWith("OK");
  const dateFr = (d) => (d ? new Date(d.replace(" ", "T")).toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "short" }) : "–");
  const etat = e.derniere == null
    ? '<div class="banner info" style="margin:8px 0 0">ℹ️ Pas encore de copie : la première est faite automatiquement cette nuit à 3 h. Vous pouvez en télécharger une dès maintenant.</div>'
    : e.a_jour ? `<div class="banner ok" style="margin:8px 0 0">✅ Sauvegardé : dernière copie le ${dateFr(e.derniere)}</div>`
      : `<div class="banner bad" style="margin:8px 0 0">⚠️ Aucune nouvelle copie depuis le ${dateFr(e.derniere)} : vérifiez l’onglet Santé (collecteur).</div>`;
  $("#view").innerHTML = `<div class="grille">
    <div class="card large"><b>État des sauvegardes</b>${etat}
      <div class="grid3" style="margin-top:10px">
        <div class="stat"><b>${e.volume.copies}/${e.volume.garder}</b>sur le serveur<div class="muted">chaque nuit à 3 h${e.volume.taille ? " · " + tailleTxt(e.volume.taille) + " chacune" : ""}</div></div>
        <div class="stat"><b>${e.externe.visible ? `${e.externe.copies}/${e.externe.garder}` : "–"}</b>dossier externe<div class="muted">${e.externe.visible ? "chaque nuit à 3 h" : "non visible ici"}</div></div>
        <div class="stat"><b>${nc.actif ? (ncOk ? "✅" : nc.dernier_envoi ? "❌" : "⏳") : "Off"}</b>Nextcloud<div class="muted">${nc.actif
          ? `${nc.garder} copies${nc.prochain ? ` · prochain ${nc.prochain.slice(8, 10)}/${nc.prochain.slice(5, 7)} ${nc.prochain.slice(11)}` : ""}` : "désactivé"}</div></div>
      </div>
      <div class="muted" style="margin-top:6px">« ${e.volume.copies}/${e.volume.garder} » = copies présentes / copies gardées. Serveur et dossier externe : une copie par nuit,
        les plus anciennes effacées au-delà. Nextcloud : réglé plus bas (jours, heure, copies gardées).</div>
      ${e.securite ? `<div class="muted" style="margin-top:6px">${e.securite} copie(s) de sécurité d’avant restauration (pour annuler une restauration).</div>` : ""}
      ${bandeauxRattrapage(s)}
    </div>
    <div class="card" id="dl"></div>
    <div class="card" id="rs"></div>
    <div class="card large" id="nc"></div>
  </div>`;
  renderSauvegardeLocale();
  renderRestauration();
  renderNextcloud();
}

// ---------------------------------------------------------------- sauvegarde sur cet appareil
function renderSauvegardeLocale() {
  $("#dl").innerHTML = `
    <b>Sauvegarde sur cet appareil</b>
    <div class="muted">Enregistre tout de suite une copie à jour de la base (tout l'historique, les sélections figées
      et le suivi) sur l'ordinateur ou le téléphone, dans vos Téléchargements. Fichier compressé d'environ 55 Mo par
      année d'historique ; la préparation prend quelques secondes.</div>
    <a class="btn" id="dl-btn" href="/api/sauvegarde/telecharger" download
      style="display:flex;align-items:center;justify-content:center;text-align:center;text-decoration:none;margin-top:10px">⬇️ Télécharger une sauvegarde maintenant</a>
    <div id="dl-msg" style="margin-top:8px"></div>`;
  $("#dl-btn").onclick = () => {
    $("#dl-msg").innerHTML = '<div class="banner info" style="margin:0">⏳ Préparation de la copie… le téléchargement ' +
      "démarre tout seul dans quelques secondes. Ne lancez pas une deuxième fois.</div>";
    setTimeout(() => { if ($("#dl-msg")) $("#dl-msg").innerHTML = ""; }, 30000);
  };
}

// ---------------------------------------------------------------- restauration d'une sauvegarde
const tailleTxt = (o) => (o >= 1e9 ? (o / 1e9).toFixed(1) + " Go" : Math.max(1, Math.round(o / 1e6)) + " Mo");
const jourFr = (j) => (j ? new Date(j + "T12:00").toLocaleDateString("fr-FR") : "?");
const rsMsg = (t, genre) => ($("#rs-msg").innerHTML = t ? `<div class="banner ${genre}" style="margin:8px 0 0">${
  genre === "info" ? "⏳" : genre === "ok" ? "✅" : "❌"} ${esc(t)}</div>` : "");
async function rsPost(url, body) {
  const resp = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) throw new Error(typeof data.detail === "string" ? data.detail : "Erreur " + resp.status);
  return data;
}
function renderRestauration() {
  $("#rs").innerHTML = `<details id="rs-det"><summary style="cursor:pointer"><b>♻️ Restaurer une sauvegarde</b></summary>
    <div id="rs-corps"></div><div id="rs-msg"></div></details>`;
  $("#rs-det").ontoggle = () => { if ($("#rs-det").open) chargerRestauration(); };
}
async function chargerRestauration() {
  $("#rs-corps").innerHTML = '<div class="spinner"></div>';
  let r;
  try { r = await getJSON("/api/restauration"); } catch (e) { $("#rs-corps").innerHTML = ""; return rsMsg(e.message, "bad"); }
  if (r.candidat) return afficherCandidat(r.candidat);
  const ligne = (c, src) => `<tr><td>${esc(c.date || c.nom)}<div class="muted">${esc(c.lieu || "Nextcloud")}${
    c.taille ? " · " + tailleTxt(c.taille) : ""}</div></td>
    <td style="width:1%"><button class="btn ghost rs-choix" style="min-height:40px;padding:0 14px" data-src="${src}"
      data-id="${esc(c.id)}">Choisir</button></td></tr>`;
  $("#rs-corps").innerHTML = `
    <div class="muted" style="margin:8px 0">Remplace la base par une copie. Rien n'est remplacé avant votre confirmation :
      la copie est d'abord vérifiée et décrite. La base actuelle est gardée en <i>copie de sécurité</i> (pour revenir en
      arrière), et les pronostics figés plus récents que la copie sont conservés. Les jours manquants sont ensuite
      rechargés automatiquement.</div>
    <b>Depuis un fichier de cet appareil</b>
    <div class="muted">Fichier <i>pmu_sauvegarde_….db.gz</i> (bouton Télécharger ci-dessus) ou <i>pmu_….db.gz</i> récupéré sur Nextcloud.</div>
    <input type="file" id="rs-fichier" accept=".gz,.db" style="margin:8px 0">
    <button class="btn ghost" id="rs-envoyer">Vérifier ce fichier</button>
    <div style="margin-top:12px"><b>Copies sur le serveur</b></div>
    ${r.serveur.length ? `<table>${r.serveur.map((c) => ligne(c, "serveur")).join("")}</table>`
      : '<div class="muted">Aucune pour l’instant (la première copie est faite la nuit, à 3 h).</div>'}
    <div style="margin-top:12px"><b>Copies sur Nextcloud</b></div>
    <div id="rs-nc"><button class="btn ghost" id="rs-nc-btn">Afficher les copies Nextcloud</button></div>`;
  const brancher = () => document.querySelectorAll(".rs-choix").forEach((b) => (b.onclick = () => preparer(b.dataset.src, b.dataset.id)));
  brancher();
  $("#rs-nc-btn").onclick = async () => {
    $("#rs-nc").innerHTML = '<div class="spinner"></div>';
    try {
      const n = await getJSON("/api/restauration/nextcloud");
      $("#rs-nc").innerHTML = n.copies.length ? `<table>${n.copies.map((c) => ligne(c, "nextcloud")).join("")}</table>`
        : '<div class="muted">Aucune copie dans le dossier Nextcloud.</div>';
      brancher();
    } catch (e) { $("#rs-nc").innerHTML = `<div class="banner bad" style="margin:0">❌ ${esc(e.message)}</div>`; }
  };
  $("#rs-envoyer").onclick = async () => {
    const f = $("#rs-fichier").files[0];
    if (!f) return rsMsg("Choisissez d’abord un fichier.", "bad");
    try { afficherCandidat(await envoyerFichier(f)); } catch (e) { rsMsg(e.message, "bad"); }
  };
}
async function preparer(source, id) {
  rsMsg(source === "nextcloud" ? "Récupération sur Nextcloud et vérification…" : "Vérification de la copie…", "info");
  try { afficherCandidat(await rsPost("/api/restauration/preparer", { source, id })); } catch (e) { rsMsg(e.message, "bad"); }
}
function envoyerFichier(f) {
  return new Promise((ok, ko) => {
    const x = new XMLHttpRequest();
    x.open("PUT", "/api/restauration/fichier");
    x.setRequestHeader("Content-Type", "application/octet-stream");
    x.setRequestHeader("X-Nom-Fichier", encodeURIComponent(f.name));
    x.upload.onprogress = (e) => { if (e.lengthComputable) rsMsg(`Envoi du fichier : ${Math.round((e.loaded * 100) / e.total)} %…`, "info"); };
    x.upload.onload = () => rsMsg("Fichier reçu, vérification en cours…", "info");
    x.onload = () => {
      let d = {};
      try { d = JSON.parse(x.responseText); } catch (e) { /* réponse non JSON */ }
      x.status < 300 ? ok(d) : ko(new Error(typeof d.detail === "string" ? d.detail : "Erreur " + x.status));
    };
    x.onerror = () => ko(new Error("Envoi interrompu (connexion perdue)."));
    rsMsg("Envoi du fichier…", "info");
    x.send(f);
  });
}
function afficherCandidat(c) {
  rsMsg("");
  const a = c.actuelle || {};
  const plusAncienne = a.au && c.au < a.au;
  $("#rs-corps").innerHTML = `
    <div class="banner ok" style="margin:8px 0">✅ Copie vérifiée : ${esc(c.nom)}</div>
    <table>
      <tr><td></td><td><b>Copie</b></td><td><b>Base actuelle</b></td></tr>
      <tr><td>Courses terminées</td><td>${c.courses}</td><td>${a.courses ?? "?"}</td></tr>
      <tr><td>Période</td><td>${jourFr(c.du)} → ${jourFr(c.au)}</td><td>${a.courses ? jourFr(a.du) + " → " + jourFr(a.au) : "vide"}</td></tr>
      <tr><td>Pronostics figés</td><td colspan="2">${c.pronostics}${c.dernier_pronostic ? ` (dernier le ${new Date(c.dernier_pronostic).toLocaleDateString("fr-FR")})` : ""}</td></tr>
    </table>
    <div class="muted" style="margin:8px 0">${plusAncienne
      ? `La copie s’arrête au ${jourFr(c.au)}, la base actuelle au ${jourFr(a.au)} : les jours entre les deux seront rechargés
         automatiquement (depuis l’archive du serveur, sinon retéléchargés). `
      : ""}Les pronostics figés en direct absents de la copie sont repris de la base actuelle. La base actuelle est
      d’abord gardée en copie de sécurité : elle apparaîtra dans « Copies sur le serveur » pour revenir en arrière.</div>
    <button class="btn" id="rs-go" style="background:#b42318">Restaurer cette copie</button>
    <button class="btn ghost" id="rs-non">Abandonner</button>`;
  $("#rs-non").onclick = async () => { try { await rsPost("/api/restauration/abandonner"); chargerRestauration(); } catch (e) { rsMsg(e.message, "bad"); } };
  $("#rs-go").onclick = async () => {
    if (!confirm(`Remplacer la base actuelle (${a.courses ?? "?"} courses) par la copie « ${c.nom} » (${c.courses} courses) ?\n\n`
      + "Une copie de sécurité de la base actuelle est faite juste avant.")) return;
    $("#rs-go").disabled = $("#rs-non").disabled = true;
    rsMsg("Restauration en cours (copie de sécurité puis remplacement)…", "info");
    try {
      const b = await rsPost("/api/restauration/appliquer", { jeton: c.jeton });
      rsMsg(`Restauration faite : ${b.courses} courses jusqu’au ${jourFr(b.au)}. Copie de sécurité : ${b.copie_securite || "impossible"}. `
        + "Le rattrapage des jours manquants démarre dans la minute.", "ok");
      setTimeout(renderSauvegarde, 4000);
    } catch (e) { rsMsg(e.message, "bad"); $("#rs-go").disabled = $("#rs-non").disabled = false; }
  };
}

// ---------------------------------------------------------------- réglages : sauvegarde Nextcloud
async function renderNextcloud() {
  let r;
  try { r = await getJSON("/api/reglages/nextcloud"); } catch (e) { return; }
  const ok = r.dernier_resultat && r.dernier_resultat.startsWith("OK");
  $("#nc").innerHTML = `
    <b>Sauvegarde sur Nextcloud</b>
    <div class="muted">Facultatif. Aux jours et à l'heure choisis ci-dessous, la base est compressée et envoyée dans votre Nextcloud
      (${esc(r.garder)} dernières copies gardées). Utilisez un <i>mot de passe d'application</i> Nextcloud
      (Paramètres → Sécurité), pas votre mot de passe principal.</div>
    <details class="aide">
      <summary>❓ Comment faire ? (indispensable avec la double authentification)</summary>
      <ol>
        <li><b>Créer un mot de passe d'application</b> : dans Nextcloud (navigateur), cliquez sur votre avatar en haut à droite →
          <b>Paramètres personnels</b> → <b>Sécurité</b> → en bas, « Appareils et sessions » : tapez <i>PMU Tracker</i> puis
          <b>Créer un nouveau mot de passe d'application</b>.</li>
        <li>Nextcloud affiche un <b>nom d'utilisateur</b> et un <b>mot de passe</b> (5 groupes de 5 caractères) :
          copiez-les tout de suite, le mot de passe ne sera plus jamais affiché.</li>
        <li><b>Double authentification (2FA)</b> : c'est la seule méthode qui marche. Votre mot de passe habituel et le code
          de votre téléphone ne servent pas ici : le mot de passe d'application ne demande pas de code.</li>
        <li><b>Adresse</b> : celle de la page d'accueil de votre Nextcloud, par ex. <i>https://cloud.exemple.fr</i>
          (vous pouvez coller l'adresse de la barre du navigateur ou l'adresse WebDAV : elle est nettoyée toute seule).
          Collez le lien du <b>dossier</b> ouvert dans Nextcloud : l'adresse et le dossier sont remplis tout seuls.</li>
        <li><b>Utilisateur</b> : le nom d'utilisateur affiché à l'étape 2 (pas forcément votre e-mail). En cas de doute :
          Fichiers → <b>Paramètres de Fichiers</b> (en bas à gauche) → WebDAV, l'identifiant est à la fin de l'adresse.</li>
        <li><b>Tester</b> : un bandeau vert confirme. Puis cochez <b>Activer</b> et <b>Enregistrer</b>.
          « Sauvegarder maintenant » fait un premier envoi tout de suite (≈ 55 Mo par an d'historique).</li>
      </ol>
      <div class="muted">Pour couper l'accès : Nextcloud → Sécurité → supprimez « PMU Tracker ». Après 3 ou 4 essais ratés,
        Nextcloud ralentit les connexions : attendez quelques minutes avant de réessayer.</div>
    </details>
    <label class="row" style="margin:10px 0"><input type="checkbox" id="nc-actif" ${r.actif ? "checked" : ""}
      style="width:24px;height:24px"> Activer la sauvegarde automatique</label>
    <label class="nc-lib" for="nc-url"><b>Adresse</b> — le plus simple : ouvrez dans Nextcloud le dossier voulu et
      collez ici le lien de la barre d'adresse (l'appli en tire l'adresse et le dossier)</label>
    <input id="nc-url" placeholder="ex. http://192.168.0.59:8080" value="${esc(r.url)}" autocomplete="off">
    <label class="nc-lib" for="nc-user"><b>Utilisateur</b> — votre nom d'utilisateur Nextcloud</label>
    <input id="nc-user" placeholder="ex. yann" value="${esc(r.utilisateur)}" autocomplete="off">
    <label class="nc-lib" for="nc-pass"><b>Mot de passe d'application</b>${r.mot_de_passe_enregistre ? " — déjà enregistré : laissez vide" : ""}</label>
    <input id="nc-pass" type="password" placeholder="${r.mot_de_passe_enregistre ? "(enregistré)" : "Mot de passe d'application Nextcloud"}"
      autocomplete="new-password">
    <div class="grid3" style="grid-template-columns:2fr 1fr">
      <div><label class="nc-lib" for="nc-dossier"><b>Dossier</b> dans Nextcloud</label>
        <input id="nc-dossier" placeholder="ex. Sauvegarde BD/Pmu Tracker/Auto" value="${esc(r.dossier)}"></div>
      <div><label class="nc-lib" for="nc-garder"><b>Copies gardées</b></label>
        <input id="nc-garder" type="number" min="1" max="365" value="${esc(r.garder)}"></div>
    </div>
    <div class="nc-lib"><b>Jours de sauvegarde</b> — touchez un jour pour le cocher ou le décocher</div>
    <div class="nc-jours">${["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"].map((j, i) =>
      `<label><input type="checkbox" class="nc-jour" value="${i}" ${(r.jours || []).includes(i) ? "checked" : ""}><span>${j}</span></label>`).join("")}</div>
    <label class="nc-lib" for="nc-heure"><b>Heure de sauvegarde</b> — si le serveur est éteint à cette heure-là, l'envoi se fait à son retour, le même jour</label>
    <input id="nc-heure" type="time" value="${esc(r.heure || "03:00")}">
    <button class="btn" id="nc-save">Enregistrer</button>
    <div class="grid3" style="grid-template-columns:1fr 1fr">
      <button class="btn ghost" id="nc-test">Tester</button>
      <button class="btn ghost" id="nc-now">Sauvegarder maintenant</button>
    </div>
    <div id="nc-msg" style="margin-top:8px">${r.dernier_envoi
      ? `<div class="banner ${ok ? "ok" : "bad"}" style="margin:0">${ok ? "✅" : "❌"} Dernier envoi : ${new Date(r.dernier_envoi).toLocaleString("fr-FR")} — ${esc(r.dernier_resultat)}</div>`
      : '<div class="muted">Aucun envoi pour l’instant.</div>'}</div>`;
  const msg = (t, good, enCours) => ($("#nc-msg").innerHTML = enCours ? `<div class="banner info" style="margin:0">⏳ ${esc(t)}</div>`
    : `<div class="banner ${good ? "ok" : "bad"}" style="margin:0">${good ? "✅" : "❌"} ${esc(t)}</div>`);
  const post = async (url, body) => {
    const resp = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
    let data;
    try { data = await resp.json(); } catch { throw new Error("Le serveur a rencontré une erreur (" + resp.status + "). Réessayez ; si cela persiste, regardez les journaux du serveur."); }
    if (!resp.ok) throw new Error(data.detail || "Erreur " + resp.status);
    return data;
  };
  const save = () => post("/api/reglages/nextcloud", {
    actif: $("#nc-actif").checked, url: $("#nc-url").value, utilisateur: $("#nc-user").value,
    mot_de_passe: $("#nc-pass").value, dossier: $("#nc-dossier").value, garder: +$("#nc-garder").value || 30,
    jours: [...document.querySelectorAll(".nc-jour:checked")].map((c) => +c.value), heure: $("#nc-heure").value || "03:00",
  });
  $("#nc-save").onclick = async () => {
    try { const r2 = await save(); $("#nc-pass").value = ""; $("#nc-url").value = r2.url; $("#nc-dossier").value = r2.dossier;
      $("#nc-user").value = r2.utilisateur;
      msg(r2.actif && !r2.mot_de_passe_enregistre ? "Enregistré, mais le mot de passe d’application manque." : "Réglages enregistrés.", r2.mot_de_passe_enregistre || !r2.actif);
    } catch (e) { msg(e.message, false); }
  };
  for (const [id, url, wait] of [["#nc-test", "/api/reglages/nextcloud/tester", "Test en cours…"],
                                 ["#nc-now", "/api/reglages/nextcloud/maintenant", "Envoi en cours…"]]) {
    $(id).onclick = async () => {
      msg(wait, true, true);
      try { const r2 = await save(); $("#nc-pass").value = ""; $("#nc-url").value = r2.url; $("#nc-dossier").value = r2.dossier;
        $("#nc-user").value = r2.utilisateur; const r3 = await post(url); msg(r3.message, r3.ok); }
      catch (e) { msg(e.message, false); }
    };
  }
}

// ---------------------------------------------------------------- navigation
function setHeader(t, back) { $("#title").textContent = t; $("#btn-back").hidden = !back; }
function selectTab(tab, render = true) {
  st.tab = tab;
  document.querySelectorAll(".tabbar button").forEach((b) => b.classList.toggle("active", b.dataset.tab === tab));
  if (!render) return;
  st.courseId = null;
  ECRANS[tab]();
  window.scrollTo(0, 0);
}
const ECRANS = { courses: renderProgramme, ticket: renderTicket, bilan: () => renderBilan(), sauvegarde: renderSauvegarde,
  sante: renderSante };
document.querySelectorAll(".tabbar button").forEach((b) => (b.onclick = () => selectTab(b.dataset.tab)));
$("#btn-back").onclick = () => history.back();
window.onpopstate = () => { if (st.tab === "courses" && !enBureau()) { st.courseId = null; renderProgramme(); } };
// Actualiser : on reste sur le même écran, panneaux ouverts et position conservés
$("#btn-refresh").onclick = async () => {
  const y = window.scrollY;
  if (enBureau() && st.tab === "courses") {          // bureau : la liste ET la course affichée
    const ly = $("#liste") ? $("#liste").scrollTop : 0;
    await renderProgramme();
    if ($("#liste")) $("#liste").scrollTop = ly;
    if (st.courseId) await renderCourse(true, true);
  } else if (st.courseId) await renderCourse(true, true);
  else await ECRANS[st.tab]();
  window.scrollTo(0, y);
};
setInterval(() => { if (st.courseId && document.visibilityState === "visible" && !st.lastCourse?.course?.terminee) renderCourseCachedRefresh(); }, 60000);
async function renderCourseCachedRefresh() { const y = window.scrollY; await renderCourse(false, true); window.scrollTo(0, y); }

if ("serviceWorker" in navigator) navigator.serviceWorker.register("/sw.js").catch(() => {});
updateBadge();
renderProgramme();
