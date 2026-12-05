// Comportamentos pequenos, ligados por atributos data-* (sem framework).

document.addEventListener("click", async (evento) => {
  const alvo = evento.target.closest("[data-acao]");
  if (!alvo) return;

  switch (alvo.dataset.acao) {
    case "revelar": {            // mostra/oculta a senha numa linha da lista
      const celula = alvo.closest(".senha-celula");
      const texto = celula.querySelector(".senha-texto");
      const oculta = texto.dataset.oculta !== "0";
      texto.textContent = oculta ? texto.dataset.valor : "••••••••";
      texto.dataset.oculta = oculta ? "0" : "1";
      alvo.textContent = oculta ? "ocultar" : "mostrar";
      break;
    }
    case "copiar": {             // copia login ou senha
      await copiar(alvo.dataset.valor);
      const original = alvo.textContent;
      alvo.textContent = "copiado!";
      setTimeout(() => (alvo.textContent = original), 1200);
      break;
    }
    case "alternar-campo": {     // mostra/oculta o campo de senha do formulário
      const campo = document.getElementById(alvo.dataset.alvo);
      const mostrar = campo.type === "password";
      campo.type = mostrar ? "text" : "password";
      alvo.textContent = mostrar ? "ocultar" : "mostrar";
      break;
    }
  }
});

// Confirmação antes de enviar formulários marcados com data-confirmar="mensagem".
document.addEventListener("submit", (evento) => {
  const mensagem = evento.target.dataset.confirmar;
  if (mensagem && !window.confirm(mensagem)) evento.preventDefault();
});

// Checkbox com data-autosubmit envia o formulário assim que é marcado/desmarcado.
document.addEventListener("change", (evento) => {
  if (evento.target.matches("[data-autosubmit]")) evento.target.form.requestSubmit();
});

async function copiar(texto) {
  try {
    await navigator.clipboard.writeText(texto);
  } catch {
    const area = document.createElement("textarea");   // plano B para contextos sem clipboard API
    area.value = texto;
    document.body.appendChild(area);
    area.select();
    document.execCommand("copy");
    area.remove();
  }
}
