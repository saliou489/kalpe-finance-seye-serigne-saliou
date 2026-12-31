// Seul script de l'application : mode nuit, menu déroulant, noms des fichiers choisis.
// Chargé dans <head>, avant l'affichage : une page de nuit ne commence pas par un éclair blanc.
// Sans lui, le menu reste affiché et toute l'application fonctionne (voir .js dans style.css).
'use strict';

const racine = document.documentElement;
racine.classList.add('js');

// --- Mode nuit

// Le navigateur peut refuser le stockage : le bouton marche alors pour la page affichée seulement
function themeGarde() {
  try { return localStorage.getItem('theme'); } catch { return null; }
}

function garderTheme(theme) {
  try { localStorage.setItem('theme', theme); } catch { /* rien à garder */ }
}

function appliquerTheme(theme) {
  if (theme === 'nuit') racine.dataset.theme = 'nuit';
  else delete racine.dataset.theme;
}

appliquerTheme(themeGarde());

document.addEventListener('DOMContentLoaded', () => {
  const lune = document.getElementById('lune');
  const nommer = () => lune.setAttribute('aria-label', racine.dataset.theme ? 'Mode clair' : 'Mode nuit');
  nommer();
  lune.addEventListener('click', () => {
    const theme = racine.dataset.theme ? 'clair' : 'nuit';
    appliquerTheme(theme);
    garderTheme(theme);
    nommer();
  });

  // --- Menu déroulant (absent de la page d'erreur interne)

  const bouton = document.getElementById('bouton-menu');
  if (bouton) {
    const entete = bouton.closest('header');
    const estOuvert = () => bouton.getAttribute('aria-expanded') === 'true';
    const ouvrir = (oui) => {
      entete.classList.toggle('ouvert', oui);
      bouton.setAttribute('aria-expanded', oui);
    };
    bouton.addEventListener('click', () => ouvrir(!estOuvert()));
    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && estOuvert()) {
        ouvrir(false);
        bouton.focus();
      }
    });
    // À côté du menu, ou sur l'une de ses pages : on le ferme
    document.addEventListener('click', (e) => {
      if (estOuvert() && !bouton.contains(e.target) && (!e.target.closest('.panneau') || e.target.closest('a'))) ouvrir(false);
    });
    // Au clavier, sortir du menu le ferme : sinon il cacherait l'élément atteint
    entete.addEventListener('focusout', (e) => {
      if (estOuvert() && e.relatedTarget && !entete.contains(e.relatedTarget)) ouvrir(false);
    });
  }

  // --- Fichiers choisis. textContent : un nom de fichier n'est jamais lu comme du HTML

  const fichiers = document.getElementById('fichiers');
  if (fichiers) {
    const afficher = () => {
      const noms = [...fichiers.files].map((f) => f.name);
      document.getElementById('noms').textContent = noms.length ? noms.join(', ') : 'Aucun fichier choisi';
    };
    fichiers.addEventListener('change', afficher);
    afficher();
  }
});
