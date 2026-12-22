// Congo Grey Parrot: alternância de tema para as páginas que não usam demo.js.
// Usa a mesma chave de armazenamento (congo-tema), então o tema escolhido vale em todo o site.
"use strict";

(function () {
  const raiz = document.documentElement;
  const botao = document.getElementById("botao-tema");
  if (!botao) return;

  function aplicar(escuro) {
    raiz.dataset.tema = escuro ? "escuro" : "claro";
    botao.setAttribute("aria-pressed", String(escuro));
    botao.textContent = escuro ? "Tema claro" : "Tema escuro";
  }

  let salvo = null;
  try { salvo = localStorage.getItem("congo-tema"); } catch (_) { /* sem armazenamento */ }
  aplicar(salvo ? salvo === "escuro" : window.matchMedia("(prefers-color-scheme: dark)").matches);

  botao.addEventListener("click", () => {
    const escuro = raiz.dataset.tema !== "escuro";
    aplicar(escuro);
    try { localStorage.setItem("congo-tema", escuro ? "escuro" : "claro"); } catch (_) { /* ignora */ }
  });
})();
