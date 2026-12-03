// Congo Grey Parrot: demonstração da página do projeto.
// Tudo roda aqui no navegador. A página não envia nada a lugar nenhum:
// os únicos pedidos de rede são testes.json e testes-historico.json, no mesmo endereço da página.
// Texto vindo de fora (esses JSON) só entra pela propriedade textContent.
"use strict";

(function () {
  const $ = (id) => document.getElementById(id);
  const el = (tag, texto, classe) => {
    const node = document.createElement(tag);
    if (texto !== undefined) node.textContent = texto;
    if (classe) node.className = classe;
    return node;
  };

  // ---------- Tema da página ----------
  const raiz = document.documentElement;
  const botaoTema = $("botao-tema");
  function aplicarTema(escuro) {
    raiz.dataset.tema = escuro ? "escuro" : "claro";
    botaoTema.setAttribute("aria-pressed", String(escuro));
    botaoTema.textContent = escuro ? "Tema claro" : "Tema escuro";
  }
  let temaSalvo = null;
  try { temaSalvo = localStorage.getItem("congo-tema"); } catch (_) { /* sem armazenamento */ }
  aplicarTema(temaSalvo ? temaSalvo === "escuro" : window.matchMedia("(prefers-color-scheme: dark)").matches);
  botaoTema.addEventListener("click", () => {
    const escuro = raiz.dataset.tema !== "escuro";
    aplicarTema(escuro);
    try { localStorage.setItem("congo-tema", escuro ? "escuro" : "claro"); } catch (_) { /* ignora */ }
  });

  // ---------- Abas dos programas ----------
  const abas = Array.from(document.querySelectorAll('[role="tab"]'));
  function escolherAba(aba, focar) {
    abas.forEach((outra) => {
      const ativa = outra === aba;
      outra.setAttribute("aria-selected", String(ativa));
      outra.tabIndex = ativa ? 0 : -1;
      $(outra.getAttribute("aria-controls")).hidden = !ativa;
    });
    if (focar) aba.focus();
  }
  abas.forEach((aba, i) => {
    aba.addEventListener("click", () => escolherAba(aba, false));
    aba.addEventListener("keydown", (ev) => {
      let alvo = null;
      if (ev.key === "ArrowRight") alvo = abas[(i + 1) % abas.length];
      else if (ev.key === "ArrowLeft") alvo = abas[(i - 1 + abas.length) % abas.length];
      else if (ev.key === "Home") alvo = abas[0];
      else if (ev.key === "End") alvo = abas[abas.length - 1];
      if (alvo) { ev.preventDefault(); escolherAba(alvo, true); }
    });
  });

  // ---------- Programa de computador ----------
  const TELAS = [
    ["home", "Início", "Arraste áudio, vídeo, texto ou legenda para a janela. Mostra se o faster-whisper, o Piper, o espeak-ng e o FFmpeg estão disponíveis neste computador."],
    ["transcribe", "Transcrever", "Transcreve áudio e vídeo com o Whisper no idioma da fala ou traduz a fala para inglês. Escolha o modelo, o idioma, um trecho e a marcação por palavra. O texto sai editável."],
    ["speech", "Texto para voz", "Lê o texto com uma voz Piper instalada, ou com o espeak-ng. Ajuste velocidade e tom. O áudio só vai para o disco quando você salva."],
    ["translate", "Traduzir", "Traduz um texto com o motor instalado, lado a lado com o original."],
    ["subtitles", "Legendas", "Edite os tempos, divida e una trechos, desloque tudo meio segundo, salve SRT, VTT ou ASS, ou grave a legenda no vídeo com o FFmpeg."],
    ["summary", "Resumir", "Escolhe as frases mais importantes do próprio texto e separa decisões, tarefas e perguntas. Funciona sem internet e não inventa nada."],
    ["convert", "Converter mídia", "Converte áudio e vídeo com o FFmpeg. O arquivo original permanece; você escolhe o nome e a pasta do resultado."],
    ["documents", "Documentos", "Abre TXT, Markdown, DOCX ou PDF com texto selecionável para salvar, ler em voz alta ou resumir."],
    ["library", "Biblioteca", "Os arquivos da pasta de saída, para salvar uma cópia, abrir a pasta ou excluir."],
    ["models", "Modelos e vozes", "Modelos Whisper e o catálogo de vozes Piper. Nada grande é baixado sem a sua confirmação."],
    ["history", "Histórico", "O que foi transcrito, convertido e salvo, e quando."],
    ["settings", "Configurações", "Dezesseis temas, filtros de cor para daltonismo, inversão de cores, tamanho da letra e a pasta padrão dos arquivos."],
    ["ai", "AI Conector", "Liga o Claude Desktop, o Cursor ou o Claude Code ao programa por MCP. Só stdio: nenhuma porta de rede aberta."],
  ];
  const lista = $("lista-telas");
  const captura = $("captura");
  const img = $("captura-img");
  let telaAtual = 0;
  let escuroCaptura = false;
  const botoesTela = TELAS.map(([chave, nome], i) => {
    const b = el("button", nome);
    b.type = "button";
    b.setAttribute("aria-pressed", String(i === 0));
    b.addEventListener("click", () => mostrarTela(i));
    b.addEventListener("keydown", (ev) => {
      if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
        ev.preventDefault();
        const j = (i + (ev.key === "ArrowDown" ? 1 : -1) + TELAS.length) % TELAS.length;
        mostrarTela(j);
        botoesTela[j].focus();
      }
    });
    lista.appendChild(b);
    // Área clicável sobre o botão do menu lateral dentro da captura.
    const alvo = el("button", undefined, "alvo");
    alvo.type = "button";
    alvo.tabIndex = -1;
    alvo.setAttribute("aria-hidden", "true");
    alvo.style.top = ((50 + 46 * i) / 800 * 100).toFixed(3) + "%";
    alvo.title = nome;
    alvo.addEventListener("click", () => mostrarTela(i));
    captura.appendChild(alvo);
    return b;
  });

  // Carrega as imagens dos dois temas aos poucos, para trocar sem atraso.
  function precarregar() {
    TELAS.forEach(([chave]) => {
      [chave, chave + "-escuro"].forEach((nome) => { const i = new Image(); i.src = "telas/" + nome + ".png"; });
    });
  }
  if ("requestIdleCallback" in window) requestIdleCallback(precarregar); else setTimeout(precarregar, 1500);

  function mostrarTela(i) {
    telaAtual = i;
    const [chave, nome, texto] = TELAS[i];
    botoesTela.forEach((b, j) => b.setAttribute("aria-pressed", String(j === i)));
    img.classList.add("trocando");
    img.src = "telas/" + chave + (escuroCaptura ? "-escuro" : "") + ".png";
    img.alt = "Tela " + nome + " do programa de computador" + (escuroCaptura ? ", tema escuro" : "");
    $("captura-titulo").textContent = nome;
    $("captura-texto").textContent = texto;
  }
  img.addEventListener("load", () => img.classList.remove("trocando"));
  img.addEventListener("error", () => img.classList.remove("trocando"));
  function temaCaptura(escuro) {
    escuroCaptura = escuro;
    $("captura-claro").setAttribute("aria-pressed", String(!escuro));
    $("captura-escuro").setAttribute("aria-pressed", String(escuro));
    mostrarTela(telaAtual);
  }
  $("captura-claro").addEventListener("click", () => temaCaptura(false));
  $("captura-escuro").addEventListener("click", () => temaCaptura(true));
  // A captura começa no mesmo tema da página e acompanha a troca de tema.
  if (raiz.dataset.tema === "escuro") temaCaptura(true);
  botaoTema.addEventListener("click", () => temaCaptura(raiz.dataset.tema === "escuro"));

  // ---------- Celular ----------
  const celTela = $("cel-tela");
  const celSecoes = Array.from(document.querySelectorAll("[data-cel]"));
  const celNav = Array.from(document.querySelectorAll("#cel-nav button"));
  function irCel(destino) {
    celSecoes.forEach((s) => { s.hidden = s.dataset.cel !== destino; });
    celNav.forEach((b) => {
      if (b.dataset.ir === destino) b.setAttribute("aria-current", "page");
      else b.removeAttribute("aria-current");
    });
    $("cel-conteudo").scrollTop = 0;
  }
  document.querySelectorAll("#cel-tela [data-ir]").forEach((b) => b.addEventListener("click", () => irCel(b.dataset.ir)));

  // Gravar: só um cronômetro. Não pede microfone.
  const mic = $("cel-mic");
  let relogio = null;
  let segundos = 0;
  mic.addEventListener("click", () => {
    const gravando = !mic.classList.contains("gravando");
    mic.classList.toggle("gravando", gravando);
    mic.setAttribute("aria-pressed", String(gravando));
    mic.setAttribute("aria-label", gravando ? "Parar" : "Gravar");
    clearInterval(relogio);
    if (gravando) {
      segundos = 0;
      $("cel-gravar-msg").textContent = "Gravando gravacao-demonstracao.m4a";
      relogio = setInterval(() => {
        segundos += 1;
        $("cel-tempo").textContent = String(Math.floor(segundos / 60)).padStart(2, "0") + ":" + String(segundos % 60).padStart(2, "0");
      }, 1000);
    } else {
      $("cel-gravar-msg").textContent = "Gravação pronta: gravacao-demonstracao.m4a.";
    }
  });

  // Ler: voz do navegador, sem rede.
  const vel = $("cel-vel");
  vel.addEventListener("input", () => { $("cel-vel-valor").textContent = Number(vel.value).toFixed(1).replace(".", ","); });
  const temVoz = "speechSynthesis" in window && typeof SpeechSynthesisUtterance === "function";
  $("cel-ler").addEventListener("click", () => {
    const texto = $("cel-texto").value.trim().slice(0, 2000);
    if (!texto) { $("cel-ler-msg").textContent = "Digite um texto antes de ler."; return; }
    if (!temVoz) { $("cel-ler-msg").textContent = "Este navegador não tem voz para ler em voz alta."; return; }
    window.speechSynthesis.cancel();
    const fala = new SpeechSynthesisUtterance(texto);
    fala.lang = "pt-BR";
    fala.rate = Number(vel.value) || 1;
    window.speechSynthesis.speak(fala);
    $("cel-ler-msg").textContent = "Lendo com uma voz instalada neste aparelho.";
  });
  $("cel-parar").addEventListener("click", () => { if (temVoz) window.speechSynthesis.cancel(); });

  document.querySelectorAll("[data-cel-tema]").forEach((b) => {
    b.addEventListener("click", () => {
      const escuro = b.dataset.celTema === "escuro";
      celTela.classList.toggle("escuro", escuro);
      document.querySelectorAll("[data-cel-tema]").forEach((o) => {
        const ligado = o === b;
        o.setAttribute("aria-checked", String(ligado));
        o.querySelector("i").classList.toggle("on", ligado);
      });
    });
  });

  // ---------- Bot de Discord ----------
  // Rolagem igual à do bot: "1d20+5: 23" e, embaixo, "1d20 (18) 5".
  function sortear(lados) {
    const a = new Uint32Array(1);
    crypto.getRandomValues(a);
    return 1 + (a[0] % lados);
  }
  function rolar(expr) {
    let total = 0;
    const partes = [];
    expr.replace(/\s+/g, "").split(/(?=[+-])/).forEach((termo) => {
      const sinal = termo.startsWith("-") ? -1 : 1;
      const corpo = termo.replace(/^[+-]/, "");
      const m = /^(\d+)d(\d+)$/.exec(corpo);
      if (m) {
        const dados = Array.from({ length: Number(m[1]) }, () => sortear(Number(m[2])));
        total += sinal * dados.reduce((x, y) => x + y, 0);
        partes.push((sinal < 0 ? "-" : "") + corpo + " (" + dados.join("+") + ")");
      } else {
        total += sinal * Number(corpo);
        partes.push((sinal < 0 ? "-" : "") + corpo);
      }
    });
    return { total, detalhe: partes.join(" ") };
  }
  const RESUMO_REUNIAO = [
    "Resumo da reunião (3 de 7 frases, escolhidas do próprio texto):",
    "- Bruno: O cronograma do aplicativo atrasou duas semanas por causa da integração com o servidor.",
    "- Ana: Ficou decidido que a integração com o servidor terá prioridade nesta semana.",
    "- Ana: Combinamos de apresentar o cronograma novo ao cliente na segunda.",
    "",
    "Decisões:",
    "- Ana: Ficou decidido que a integração com o servidor terá prioridade nesta semana.",
    "- Ana: Combinamos de apresentar o cronograma novo ao cliente na segunda.",
    "",
    "Tarefas:",
    "- Carla: Eu vou preparar o relatório de testes do aplicativo até sexta.",
    "",
    "Perguntas:",
    "- Bruno: Quem vai falar com o cliente sobre o novo cronograma?",
  ].join("\n");
  const COMANDOS = [
    ["/dados rolar", "expressao: 1d20+5", () => { const r = rolar("1d20+5"); return "1d20+5: " + r.total + "\n" + r.detalhe; }],
    ["/dados rolar", "expressao: 2d6+1d4", () => { const r = rolar("2d6+1d4"); return "2d6+1d4: " + r.total + "\n" + r.detalhe; }],
    ["/dados vantagem", "expressao: 1d20+3", () => { const a = rolar("1d20+3"), b = rolar("1d20+3"); return "Vantagem: " + Math.max(a.total, b.total) + "\n" + a.total + " e " + b.total; }],
    ["/iniciativa lista", "", () => "1. Lyra (19)\n2. Goblin (14)\n3. Thorin (11)"],
    ["/iniciativa proximo", "", () => "Agora: Lyra (19).\n1. Lyra (19)\n2. Goblin (14)\n3. Thorin (11)"],
    ["/reuniao entrar", "", () => "A transcrição ao vivo está ligada. O nome de cada pessoa entra em cada fala. Use /reuniao sair para parar. O áudio é transcrito neste computador com faster-whisper."],
    ["/reuniao transcricao", "", () => "Transcrição, com o nome em cada fala:\n[19:02:05] Ana: Bom dia a todos. Hoje vamos revisar o cronograma do projeto do aplicativo.\n[19:02:11] Bruno: O cronograma do aplicativo atrasou duas semanas por causa da integração com o servidor.\n[19:02:19] Carla: Eu vou preparar o relatório de testes do aplicativo até sexta."],
    ["/reuniao resumo", "", () => RESUMO_REUNIAO],
    ["/reuniao sair", "", () => "Saí da chamada. O texto já gravado continua em /reuniao transcricao e /reuniao resumo."],
    ["/conector", "", () => "AI Conector: só a conta definida em CONGO_DISCORD_OWNER_ID vê os detalhes deste computador."],
  ];
  const caixaMsgs = $("dc-mensagens");
  function mensagemBot(comando, args, texto) {
    const msg = el("div", undefined, "msg");
    const avatar = el("div", undefined, "avatar");
    const foto = el("img");
    foto.src = "icone.png"; foto.alt = ""; foto.width = 40; foto.height = 40;
    avatar.appendChild(foto);
    const corpo = el("div");
    const usado = el("div", undefined, "comando-usado");
    usado.appendChild(document.createTextNode("Você usou "));
    usado.appendChild(el("b", comando + (args ? " " + args : "")));
    const nome = el("div", "Congo Grey Parrot", "nome");
    nome.appendChild(el("span", "APP", "app"));
    corpo.append(usado, nome, el("div", texto, "embed"));
    msg.append(avatar, corpo);
    caixaMsgs.appendChild(msg);
    while (caixaMsgs.children.length > 8) caixaMsgs.removeChild(caixaMsgs.firstChild);
    caixaMsgs.scrollTop = caixaMsgs.scrollHeight;
  }
  const botoesDc = COMANDOS.map(([comando, args, resposta]) => {
    const b = el("button", comando + (args ? " " + args.replace(/^\w+: /, "") : ""));
    b.type = "button";
    b.setAttribute("aria-pressed", "false");
    b.addEventListener("click", () => {
      botoesDc.forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
      mensagemBot(comando, args, resposta());
    });
    $("dc-comandos").appendChild(b);
    return b;
  });
  mensagemBot(COMANDOS[0][0], COMANDOS[0][1], COMANDOS[0][2]());

  // ---------- Reuniões (saída real do congo-reunioes) ----------
  const SAIDAS = [
  [
    "importar",
    "congo-reunioes importar reuniao-teams.vtt --plataforma teams",
    "Reunião: Microsoft Teams\nResumo: 6 falas de 3 pessoas. Falas por pessoa: Ana (3), Bruno (2), Carla (1). De 00:00:02,000 a 00:00:27,000.\n\nQuem falou, o que disse e quando:\n[00:00:02,000] Ana: Bom dia a todos. Hoje vamos revisar o cronograma do projeto do aplicativo.\n[00:00:07,000] Bruno: O cronograma do aplicativo atrasou duas semanas por causa da integração com o servidor.\n[00:00:13,000] Ana: Ficou decidido que a integração com o servidor terá prioridade nesta semana.\n[00:00:18,000] Carla: Eu vou preparar o relatório de testes do aplicativo até sexta.\n[00:00:23,000] Bruno: Quem vai falar com o cliente sobre o novo cronograma?\n[00:00:27,000] Ana: Combinamos de apresentar o cronograma novo ao cliente na segunda.\n\nPor pessoa:\nAna:\n- [00:00:02,000] Bom dia a todos. Hoje vamos revisar o cronograma do projeto do aplicativo.\n- [00:00:13,000] Ficou decidido que a integração com o servidor terá prioridade nesta semana.\n- [00:00:27,000] Combinamos de apresentar o cronograma novo ao cliente na segunda.\nBruno:\n- [00:00:07,000] O cronograma do aplicativo atrasou duas semanas por causa da integração com o servidor.\n- [00:00:23,000] Quem vai falar com o cliente sobre o novo cronograma?\nCarla:\n- [00:00:18,000] Eu vou preparar o relatório de testes do aplicativo até sexta.\n\n6 falas guardadas."
  ],
  [
    "notas",
    "congo-reunioes notas",
    "Reunião: todas\nResumo: 6 falas de 3 pessoas. Falas por pessoa: Ana (3), Bruno (2), Carla (1). De 00:00:02,000 a 00:00:27,000.\n\nQuem falou, o que disse e quando:\n[00:00:02,000] Ana: Bom dia a todos. Hoje vamos revisar o cronograma do projeto do aplicativo.\n[00:00:07,000] Bruno: O cronograma do aplicativo atrasou duas semanas por causa da integração com o servidor.\n[00:00:13,000] Ana: Ficou decidido que a integração com o servidor terá prioridade nesta semana.\n[00:00:18,000] Carla: Eu vou preparar o relatório de testes do aplicativo até sexta.\n[00:00:23,000] Bruno: Quem vai falar com o cliente sobre o novo cronograma?\n[00:00:27,000] Ana: Combinamos de apresentar o cronograma novo ao cliente na segunda.\n\nPor pessoa:\nAna:\n- [00:00:02,000] Bom dia a todos. Hoje vamos revisar o cronograma do projeto do aplicativo.\n- [00:00:13,000] Ficou decidido que a integração com o servidor terá prioridade nesta semana.\n- [00:00:27,000] Combinamos de apresentar o cronograma novo ao cliente na segunda.\nBruno:\n- [00:00:07,000] O cronograma do aplicativo atrasou duas semanas por causa da integração com o servidor.\n- [00:00:23,000] Quem vai falar com o cliente sobre o novo cronograma?\nCarla:\n- [00:00:18,000] Eu vou preparar o relatório de testes do aplicativo até sexta."
  ],
  [
    "resumo",
    "congo-reunioes resumo",
    RESUMO_REUNIAO.replace("Resumo da reunião (", "Resumo da reunião (todas) (") + "\n\nPalavras que mais aparecem: cronograma, aplicativo, cliente, integração, novo, servidor"
  ],
  [
    "plataformas",
    "congo-reunioes plataformas",
    "Reuniões conhecidas. Este programa não entra na conta delas.\nPara estas e para qualquer outra, importe a transcrição com congo-reunioes importar.\nMicrosoft Teams. https://learn.microsoft.com/microsoftteams/meeting-transcription-captions Baixe a transcrição em VTT. O nome de quem falou vem nesse arquivo.\nGoogle Meet. https://support.google.com/meet/answer/12849897 No Google Workspace a reunião pode gerar transcrição. Importe o VTT ou o texto exportado.\nZoom. https://support.zoom.com/ Importe o VTT da transcrição, se a reunião tiver gerado uma.\nWebex. https://help.webex.com/ Importe o VTT ou um texto no formato Nome: fala.\nJitsi Meet. https://jitsi.org/ Não confirmei transcrição com nomes. Use o áudio local ou um texto Nome: fala.\nUm nome que não esteja aqui também serve. Ele fica só como rótulo da anotação."
  ],
  [
    "conector",
    "congo-reunioes conector",
    "AI Conector · Congo Grey Parrot Reuniões\nLigue uma IA (Claude Desktop, Cursor, Claude Code ou outro cliente MCP) a este programa.\n\nServidor MCP instalado: sim\nConectado ao Claude Desktop: não\nConectado ao Cursor: não\n\nClaude Code (cole no terminal):\nclaude mcp add --scope user congo-reunioes -- '~/CongoGreyParrot/congo-grey-parrot-reunioes/.venv/bin/congo-reunioes-mcp'\n\nO que a IA pode fazer aqui:\nimportar_pasta: Importa as transcrições novas de uma pasta (padrão: Downloads), sem subpastas, sem repetir arquivo.\nimportar_transcricao: Importa um VTT, SRT, TXT ou DOCX (transcrição do Meet baixada do Google Docs), da pasta pessoal e fora de pastas ocultas.\nlimpar_notas: Apaga as anotações guardadas (de uma plataforma ou todas). Só apaga com confirmar=true, depois de perguntar à pessoa.\nlistar_notas: Mostra as anotações já importadas neste computador.\nlistar_plataformas: Lista Teams, Meet, Zoom e as outras reuniões conhecidas. Não entra na conta delas.\nnotas_json: As falas guardadas em JSON (pessoa, fala, quando), para a IA analisar com precisão.\nresumir_reuniao: Resume as falas guardadas: frases principais (tiradas do próprio texto), decisões, tarefas e perguntas.\nresumir_texto: Resume um texto colado, sem guardar nada. Aceita linhas no formato Nome: fala.\ntranscrever_audio: Transcreve um áudio ou vídeo da pasta pessoal (fora de pastas ocultas) e guarda o texto nas notas."
  ]
];
  const saida = $("re-saida");
  let digitando = null;
  function mostrarSaida(i) {
    const [, comando, texto] = SAIDAS[i];
    clearInterval(digitando);
    saida.textContent = "";
    saida.appendChild(el("span", "$ ", "prompt"));
    const linhaComando = el("span", "");
    saida.appendChild(linhaComando);
    const corpo = el("span", "");
    saida.appendChild(corpo);
    const reduzir = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduzir) { linhaComando.textContent = comando + "\n"; corpo.textContent = texto + "\n"; saida.appendChild(el("span", "$ ", "prompt")); return; }
    let n = 0;
    digitando = setInterval(() => {
      n += 1;
      linhaComando.textContent = comando.slice(0, n);
      if (n >= comando.length) {
        clearInterval(digitando);
        linhaComando.textContent = comando + "\n";
        corpo.textContent = texto + "\n";
        saida.appendChild(el("span", "$ ", "prompt"));
        saida.appendChild(el("span", "", "cursor"));
      }
    }, 22);
  }
  const botoesRe = SAIDAS.map(([nome], i) => {
    const b = el("button", nome);
    b.type = "button";
    b.setAttribute("aria-pressed", String(i === 0));
    b.addEventListener("click", () => {
      botoesRe.forEach((o) => o.setAttribute("aria-pressed", String(o === b)));
      mostrarSaida(i);
    });
    $("re-comandos").appendChild(b);
    return b;
  });
  mostrarSaida(0);

  // ---------- Contador de testes ----------
  const numero = (v) => (Number.isInteger(v) && v >= 0 && v < 1e7 ? v : null);
  const fmt = (v) => v.toLocaleString("pt-BR");
  function mostrarTestes(dados) {
    const total = numero(dados.total), passaram = numero(dados.passaram), falharam = numero(dados.falharam);
    const suites = Array.isArray(dados.suites) ? dados.suites.slice(0, 50) : [];
    if (total === null || passaram === null || falharam === null) throw new Error("formato inválido");
    $("t-total").textContent = fmt(total);
    $("t-passaram").textContent = fmt(passaram);
    $("t-falharam").textContent = fmt(falharam);
    $("t-falharam-caixa").classList.toggle("ruim", falharam > 0);
    $("t-suites").textContent = fmt(suites.length);
    const corpo = $("t-tabela");
    corpo.textContent = "";
    suites.forEach((s) => {
      const t = numero(s.total), p = numero(s.passaram);
      if (t === null || p === null || typeof s.nome !== "string") return;
      const tr = el("tr");
      tr.appendChild(el("td", s.nome.slice(0, 80)));
      tr.appendChild(el("td", fmt(t), "n"));
      tr.appendChild(el("td", fmt(p), "n"));
      const td = el("td");
      const barra = el("div", undefined, "barra-ok");
      const cheio = el("i");
      cheio.style.width = (t ? Math.round((p / t) * 100) : 0) + "%";
      barra.appendChild(cheio);
      barra.setAttribute("role", "img");
      barra.setAttribute("aria-label", (t ? Math.round((p / t) * 100) : 0) + "% passaram");
      td.appendChild(barra);
      tr.appendChild(td);
      corpo.appendChild(tr);
    });
    const quando = typeof dados.data === "string" ? new Date(dados.data) : null;
    const partes = [];
    if (quando && !isNaN(quando)) partes.push("Última execução: " + quando.toLocaleString("pt-BR", { dateStyle: "long", timeStyle: "short" }) + ".");
    $("t-quando").textContent = partes.join(" ");
    if (typeof dados.execucao === "string" && /^https:\/\/github\.com\/thaynabds\/CongoGreyParrot\/actions\/runs\/\d+$/.test(dados.execucao)) {
      const a = el("a", "Ver esta execução no GitHub");
      a.href = dados.execucao;
      $("t-quando").append(" ", a);
    }
    const selo = $("selo-testes");
    $("selo-texto").textContent = falharam === 0 ? fmt(total) + " testes automáticos passando" : fmt(falharam) + " de " + fmt(total) + " testes falhando";
    selo.classList.toggle("falhou", falharam > 0);
  }
  // ---------- Histórico das execuções ----------
  const RESULTADOS = { success: "passou", failure: "falhou", cancelled: "cancelada" };
  const URL_RUN = /^https:\/\/github\.com\/thaynabds\/CongoGreyParrot\/actions\/runs\/\d+$/;
  function mostrarHistorico(dados) {
    const lista = (Array.isArray(dados.execucoes) ? dados.execucoes : []).filter((e) =>
      e && numero(e.total) !== null && numero(e.falharam) !== null && typeof e.data === "string").slice(0, 500);
    if (!lista.length) throw new Error("histórico vazio");
    const corpo = $("h-tabela");
    const desenhar = (quantas) => {
      corpo.textContent = "";
      lista.slice(0, quantas).forEach((e) => {
        const tr = el("tr");
        const quando = new Date(e.data);
        tr.appendChild(el("td", isNaN(quando) ? "–" : quando.toLocaleString("pt-BR", { dateStyle: "short", timeStyle: "short" })));
        const origem = (e.evento === "pull_request" ? "PR · " : "") + String(e.branch || "").slice(0, 60);
        tr.appendChild(el("td", origem));
        tr.appendChild(el("td", fmt(e.total), "n"));
        tr.appendChild(el("td", fmt(e.falharam), "n"));
        const td = el("td");
        const chave = Object.prototype.hasOwnProperty.call(RESULTADOS, e.conclusao) ? e.conclusao : "cancelled";
        const rotulo = el("span", RESULTADOS[chave], "resultado " + chave);
        if (typeof e.execucao === "string" && URL_RUN.test(e.execucao)) {
          const a = el("a");
          a.href = e.execucao;
          a.appendChild(rotulo);
          td.appendChild(a);
        } else td.appendChild(rotulo);
        tr.appendChild(td);
        corpo.appendChild(tr);
      });
    };
    desenhar(12);
    const mais = $("h-mais");
    if (lista.length > 12) {
      mais.hidden = false;
      mais.textContent = "Mostrar todas as " + fmt(lista.length) + " execuções";
      mais.addEventListener("click", () => { desenhar(lista.length); mais.hidden = true; });
    }
    const primeira = lista[lista.length - 1];
    const ultima = lista[0];
    const desde = new Date(primeira.data);
    $("h-resumo").textContent = fmt(lista.length) + " execuções registradas" +
      (isNaN(desde) ? "" : " desde " + desde.toLocaleDateString("pt-BR", { dateStyle: "long" })) +
      ". Os testes foram de " + fmt(primeira.total) + " para " + fmt(ultima.total) + ".";
  }
  fetch("testes-historico.json", { cache: "no-cache", credentials: "omit" })
    .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
    .then(mostrarHistorico)
    .catch(() => {
      $("h-tabela").textContent = "";
      const tr = el("tr");
      const td = el("td", "O histórico aparece depois da próxima execução dos testes no GitHub.");
      td.colSpan = 5;
      tr.appendChild(td);
      $("h-tabela").appendChild(tr);
    });

  fetch("testes.json", { cache: "no-cache", credentials: "omit" })
    .then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json(); })
    .then(mostrarTestes)
    .catch(() => {
      $("t-tabela").textContent = "";
      const tr = el("tr");
      const td = el("td", "Os números aparecem depois da próxima execução dos testes no GitHub.");
      td.colSpan = 4;
      tr.appendChild(td);
      $("t-tabela").appendChild(tr);
      ["t-total", "t-passaram", "t-falharam", "t-suites"].forEach((id) => { $(id).textContent = "–"; });
    });
})();
