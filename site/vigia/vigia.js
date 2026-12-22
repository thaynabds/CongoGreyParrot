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
  var arvore = document.getElementById("arvore");
  var escolhidas = {};
  var nomes = {};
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
    return itens.filter(function (i) {
      if (pagina && i.tipo !== pagina) return false;
      var marcadas = Object.keys(escolhidas);
      if (marcadas.length && !(i.areas || []).some(function (c) { return escolhidas[c]; })) return false;
      if (termo && i.titulo.toLowerCase().indexOf(termo) === -1) return false;
      return true;
    });
  }

  // Mostra só as áreas mais específicas do item (profissões, ou subáreas se não houver profissão).
  function rotulosDeArea(codigos) {
    var especificas = codigos.filter(function (c) {
      return !codigos.some(function (outro) { return outro.indexOf(c + ".") === 0; });
    });
    return especificas.slice(0, 3).map(function (c) { return nomes[c] || c; });
  }

  function cartao(item) {
    var card = el("article", "cartao");
    var topo = el("div", "cabeca-cartao");
    topo.appendChild(el("span", "etiqueta", TITULO_TIPO[item.tipo] || item.tipo));
    rotulosDeArea(item.areas || []).forEach(function (r) {
      topo.appendChild(el("span", "etiqueta area", r));
    });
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

  // Árvore de áreas: área > subárea > profissão. Marcar um nó inclui tudo que está dentro dele.
  function montarArvore(nos) {
    var filhos = {};
    nos.forEach(function (n) {
      var p = n.pai || "";
      (filhos[p] = filhos[p] || []).push(n);
    });
    function desenhar(pai, destino) {
      (filhos[pai] || []).forEach(function (n) {
        var caixa = el("label", "no nivel-" + n.codigo.split(".").length);
        var check = el("input");
        check.type = "checkbox";
        check.value = n.codigo;
        check.addEventListener("change", function () {
          if (check.checked) escolhidas[n.codigo] = true; else delete escolhidas[n.codigo];
          desenhar2();
        });
        caixa.appendChild(check);
        caixa.appendChild(el("span", null, " " + n.nome));
        destino.appendChild(caixa);
        var sub = el("div", "subnos");
        destino.appendChild(sub);
        desenhar(n.codigo, sub);
      });
    }
    arvore.textContent = "";
    desenhar("", arvore);
    var limpar = el("button", "limpar", "Limpar seleção");
    limpar.type = "button";
    limpar.addEventListener("click", function () {
      escolhidas = {};
      arvore.querySelectorAll("input").forEach(function (c) { c.checked = false; });
      desenhar2();
    });
    arvore.appendChild(limpar);
  }

  function desenhar2() {
    var n = Object.keys(escolhidas).length;
    document.getElementById("areas-resumo").textContent = n ? n + " área(s) escolhida(s)" : "Todas as áreas";
    desenhar();
  }

  function atualizarStatus(dados) {
    var quando = dados.atualizado_em ? new Date(dados.atualizado_em).toLocaleString("pt-BR") : "nunca";
    var erros = (dados.fontes || []).filter(function (f) { return f.ultimo_erro; }).length;
    status.textContent = "Última verificação: " + quando +
      (erros ? " · " + erros + " fonte(s) com erro" : "");
  }

  busca.addEventListener("input", desenhar);

  fetch("../dados/vigia.json", { cache: "no-store" })
    .then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    })
    .then(function (dados) {
      dadosAtuais = dados;
      atualizarStatus(dados);
      (dados.areas || []).forEach(function (n) { nomes[n.codigo] = n.nome; });
      montarArvore(dados.areas || []);
      desenhar();
    })
    .catch(function () {
      status.textContent = "Não foi possível carregar a lista agora.";
    });
})();
