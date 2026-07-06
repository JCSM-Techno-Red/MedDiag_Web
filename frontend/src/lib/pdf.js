import { api } from "./api";

/**
 * Busca um endpoint que retorna um PDF (binário) e dispara o download
 * no navegador, extraindo o nome do arquivo do header Content-Disposition
 * quando disponível.
 */
export async function baixarPdf(url, nomeFallback = "documento.pdf") {
  const resposta = await api.get(url, { responseType: "blob" });

  const disposition = resposta.headers["content-disposition"] || "";
  const match = disposition.match(/filename="?([^"]+)"?/);
  const nomeArquivo = match ? match[1] : nomeFallback;

  const blobUrl = window.URL.createObjectURL(resposta.data);
  const link = document.createElement("a");
  link.href = blobUrl;
  link.download = nomeArquivo;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  window.URL.revokeObjectURL(blobUrl);
}
