// Lista de oportunidades (Hackathons e Concursos). Lê ../dados/vigia.json e só mostra.
// Nada aqui escreve no vigia: as ações ficam no servidor MCP. Usa só textContent.
(function () {
  "use strict";

  var pagina = document.body.dataset.tipo || "";
  var TITULO_TIPO = { hackathon: "hackathon", bootcamp: "bootcamp", trainee: "trainee", concurso: "concurso", programa: "programa", outro: "outro" };
  var ROTULO_TEMA = {
    prazo: "Prazo",
    contratacao: "Contratação",
    custo: "Custo",
    requisitos: "Requisitos",
    formato: "Formato",
    proximos_passos: "Próximos passos"
  };

  var lista = document.getElementById("lista");
  var status = document.getElementById("status");
  var busca = document.getElementById("busca");
  var filtroArea = document.getElementById("filtro-area");
  var contador = document.getElementById("contador");
  var dadosAtuais = null;

  function el(tag, classe, texto) {
    var e = document.createElement(tag);
    if (classe) e.className = classe;
    if (texto !== undefined && texto !== null) e.textContent = texto;
    return e;
  }

  function linkSeguro(url) {
    try {
      var u = new URL(url);
      return u.protocol === "https:" || u.protocol === "http:" ? u.href : null;
    } catch (e) {
      return null;
    }
  }

  function filtrar(itens) {
    var termo = (busca.value || "").trim().toLowerCase();
    var area = filtroArea.value;
    return itens.filter(function (i) {
      if (pagina && i.tipo !== pagina) return false;
      if (area && i.area !== area) return false;
      if (termo && i.titulo.toLowerCase().indexOf(termo) === -1) return false;
      return true;
    });
  }

  function cartao(item) {
    var card = el("article", "cartao");
    var topo = el("div", "topo");
    topo.appendChild(el("span", "etiqueta", TITULO_TIPO[item.tipo] || item.tipo));
    if (item.area) topo.appendChild(el("span", "etiqueta area", item.area.toUpperCase()));
    if (item.pontuacao > 0) topo.appendChild(el("span", "relevancia", "Relevância " + item.pontuacao));
    card.appendChild(topo);

    var href = linkSeguro(item.url);
    var h = el("h3");
    if (href) {
      var a = el("a", null, item.titulo);
      a.href = href;
      a.rel = "noopener noreferrer";
      a.target = "_blank";
      h.appendChild(a);
    } else {
      h.textContent = item.titulo;
    }
    card.appendChild(h);

    var temas = item.temas || {};
    var chaves = Object.keys(ROTULO_TEMA).filter(function (k) { return temas[k] && temas[k] !== item.titulo; });
    if (chaves.length) {
      var dl = el("dl", "temas");
      chaves.forEach(function (k) {
        dl.appendChild(el("dt", null, ROTULO_TEMA[k]));
        dl.appendChild(el("dd", null, temas[k]));
      });
      card.appendChild(dl);
    } else {
      card.appendChild(el("p", "suave", "Nenhum destaque automático. Abra a página para ver os detalhes."));
    }

    var campos = item.campos || {};
    var resumo = [];
    if (campos.datas && campos.datas.length) resumo.push("Datas: " + campos.datas.join(", "));
    if (campos.salarios && campos.salarios.length) resumo.push("Salário: " + campos.salarios.join(", "));
    if (campos.vagas) resumo.push("Vagas: " + campos.vagas);
    if (resumo.length) card.appendChild(el("p", "campos", resumo.join("  ·  ")));
    return card;
  }

  function desenhar() {
    if (!dadosAtuais) return;
    var itens = filtrar(dadosAtuais.itens || []);
    lista.textContent = "";
    contador.textContent = itens.length + (itens.length === 1 ? " item" : " itens");
    if (!itens.length) {
      lista.appendChild(el("p", "vazio", "Nada encontrado com esses filtros agora."));
      return;
    }
    itens.sort(function (a, b) { return b.pontuacao - a.pontuacao; });
    itens.forEach(function (i) { lista.appendChild(cartao(i)); });
  }

  function preencherAreas(itens) {
    var areas = {};
    itens.forEach(function (i) { if (i.area) areas[i.area] = true; });
    Object.keys(areas).sort().forEach(function (a) {
      var op = el("option", null, a.toUpperCase());
      op.value = a;
      filtroArea.appendChild(op);
    });
  }

  function atualizarStatus(dados) {
    var quando = dados.atualizado_em ? new Date(dados.atualizado_em).toLocaleString("pt-BR") : "nunca";
    var erros = (dados.fontes || []).filter(function (f) { return f.ultimo_erro; }).length;
    status.textContent = "Última verificação: " + quando +
      (erros ? " · " + erros + " fonte(s) com erro" : "");
  }

  busca.addEventListener("input", desenhar);
  filtroArea.addEventListener("change", desenhar);

  fetch("../dados/vigia.json", { cache: "no-store" })
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (dados) {
      dadosAtuais = dados;
      atualizarStatus(dados);
      preencherAreas(dados.itens || []);
      desenhar();
    })
    .catch(function () {
      status.textContent = "Não foi possível carregar a lista agora.";
    });
})();
