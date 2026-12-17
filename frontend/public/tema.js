// tema antes do primeiro desenho (sem piscar claro → escuro)
try {
  var t = localStorage.getItem("prumo-tema");
  if (t !== "claro" && t !== "escuro") t = matchMedia("(prefers-color-scheme: dark)").matches ? "escuro" : "claro";
  document.documentElement.dataset.tema = t;
} catch (e) {}
