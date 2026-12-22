// Monta a lista a partir de resultados.json. Usa só textContent (sem HTML vindo de fora).
(function () {
  "use strict";

  var atualizado = document.getElementById("atualizado");
  var secao = document.getElementById("fontes");

  function linha(texto, classe) {
    var p = document.createElement("p");
    if (classe) p.className = classe;
    p.textContent = texto;
    return p;
  }

  function linkSeguro(url) {
    // Só http e https; qualquer outro esquema vira texto simples.
    try {
      var u = new URL(url);
      return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
    } catch (e) {
      return null;
    }
  }

  function desenhar(dados) {
    atualizado.textContent = "Última verificação: " +
      new Date(dados.atualizado_em).toLocaleString("pt-BR");
    secao.textContent = "";
    dados.fontes.forEach(function (fonte) {
      var bloco = document.createElement("article");
      var titulo = document.createElement("h2");
      titulo.textContent = fonte.nome + (fonte.tipo ? " · " + fonte.tipo : "");
      bloco.appendChild(titulo);

      if (fonte.status !== "ok") {
        bloco.appendChild(linha("Não foi possível verificar (" + fonte.mensagem + ").", "erro"));
      } else if (fonte.vagas.length === 0) {
        bloco.appendChild(linha("Nada novo com as palavras-chave agora.", "suave"));
      }

      var lista = document.createElement("ul");
      fonte.vagas.forEach(function (vaga) {
        var item = document.createElement("li");
        var href = linkSeguro(vaga.url);
        if (href) {
          var a = document.createElement("a");
          a.href = href;
          a.rel = "noopener noreferrer";
          a.textContent = vaga.titulo;
          item.appendChild(a);
        } else {
          item.textContent = vaga.titulo;
        }
        lista.appendChild(item);
      });
      bloco.appendChild(lista);
      secao.appendChild(bloco);
    });
  }

  fetch("resultados.json", { cache: "no-store" })
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(desenhar)
    .catch(function () {
      atualizado.textContent = "Não foi possível carregar a lista agora.";
    });
})();
