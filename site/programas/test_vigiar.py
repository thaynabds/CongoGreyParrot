import json
import tempfile
import unittest
from pathlib import Path

import vigiar


PAGINA = """
<html><body>
  <a href="/hack-2027">Hackathon de Inverno 2027</a>
  <a href="https://exemplo.com/bootcamp">Bootcamp de Dados</a>
  <a href="javascript:alert(1)">Hackathon falso</a>
  <a href="/hack-2027">Hackathon de Inverno 2027</a>
  <a href="/sobre">Sobre nós</a>
  <a href="mailto:x@y.z">programa de contato</a>
</body></html>
"""


class NormalizarTest(unittest.TestCase):
    def test_ignora_acento_e_caixa(self):
        self.assertEqual(vigiar.normalizar("Programação"), vigiar.normalizar("PROGRAMACAO"))


class UrlTest(unittest.TestCase):
    def test_aceita_http_e_https(self):
        self.assertTrue(vigiar.url_valida("https://exemplo.com/a"))
        self.assertTrue(vigiar.url_valida("http://exemplo.com"))

    def test_recusa_outros_esquemas_e_vazio(self):
        for url in ["javascript:alert(1)", "file:///etc/passwd", "ftp://x.y", "https://", ""]:
            with self.subTest(url=url):
                self.assertFalse(vigiar.url_valida(url))


class EncontrarVagasTest(unittest.TestCase):
    def test_filtra_por_palavra_e_resolve_link_relativo(self):
        achados = vigiar.encontrar_vagas(PAGINA, "https://org.exemplo/", ["hackathon", "bootcamp"])
        self.assertEqual(
            achados,
            [
                {"titulo": "Hackathon de Inverno 2027", "url": "https://org.exemplo/hack-2027"},
                {"titulo": "Bootcamp de Dados", "url": "https://exemplo.com/bootcamp"},
            ],
        )

    def test_nao_inclui_esquema_perigoso_nem_repetido(self):
        achados = vigiar.encontrar_vagas(PAGINA, "https://org.exemplo/", ["hackathon"])
        self.assertEqual(len(achados), 1)
        self.assertTrue(all(a["url"].startswith("http") for a in achados))

    def test_sem_palavras_nao_acha_nada(self):
        self.assertEqual(vigiar.encontrar_vagas(PAGINA, "https://org.exemplo/", []), [])


class FonteInvalidaTest(unittest.TestCase):
    def test_url_ruim_vira_erro_sem_baixar(self):
        resultado = vigiar.vigiar_fonte({"nome": "x", "url": "file:///etc/passwd", "palavras": ["x"]})
        self.assertEqual(resultado["status"], "erro")
        self.assertEqual(resultado["vagas"], [])


class GravarTest(unittest.TestCase):
    def test_grava_json_valido_de_forma_atomica(self):
        with tempfile.TemporaryDirectory() as pasta:
            destino = Path(pasta) / "resultados.json"
            vigiar.gravar({"fontes": [{"nome": "Ç", "vagas": []}]}, destino)
            self.assertEqual(json.loads(destino.read_text(encoding="utf-8"))["fontes"][0]["nome"], "Ç")
            self.assertEqual(list(Path(pasta).glob("*.tmp")), [])


if __name__ == "__main__":
    unittest.main()
