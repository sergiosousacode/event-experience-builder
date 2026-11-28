"""Testa a CLI com o modelo oficial e preenchimentos exclusivamente fictícios."""
from datetime import date, time
from decimal import Decimal
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from openpyxl import load_workbook


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from briefing_fields import FIELDS

TEMPLATE = ROOT / "assets" / "briefing-template.xlsx"
EXAMPLES = ROOT / "references" / "briefing-examples" / "valid"
CONGRESS = "congresso-corporate-express"
WEDDING = "casamento-classic-premium"
INSTITUTIONAL = "institucional-corporate-permanente"


def extract(data, path):
    for key in path.strip(".").split(".") if path else ():
        if not isinstance(data, dict):
            return None
        data = data.get(key)
    return data


def fixture_workbook(example):
    """Preenche cópia do modelo a partir de um cenário fictício da etapa 09.3."""
    data = json.loads((EXAMPLES / f"{example}.json").read_text(encoding="utf-8"))
    workbook = load_workbook(TEMPLATE, keep_links=False)
    for sheet_name, fields in FIELDS.items():
        sheet = workbook[sheet_name]
        if sheet["A1"].value == "Campo":
            for row in range(2, sheet.max_row + 1):
                path = fields[sheet.cell(row, 1).value]
                value = extract(data, path)
                if path.endswith("budgetInCents") and value is not None:
                    value = str(Decimal(value) / 100).replace(".", ",")
                if isinstance(value, bool):
                    value = "Sim" if value else "Não"
                sheet.cell(row, 2).value = value
            continue

        first = next(path for path in fields.values() if not path.startswith("@"))
        prefix = first.rsplit("[]", 1)[0]
        rows = []
        if "[]." in prefix:
            parent_path, child_path = prefix.split("[].")
            for parent in extract(data, parent_path) or []:
                rows.extend((parent["id"], child) for child in extract(parent, child_path) or [])
        else:
            rows = [(None, item) for item in extract(data, prefix) or []]
        headers = [cell.value for cell in sheet[1]]
        for row, (parent_id, item) in enumerate(rows, start=2):
            for column, header in enumerate(headers, start=1):
                path = fields[header]
                value = parent_id if path.startswith("@") else extract(item, path.rsplit("[]", 1)[1])
                sheet.cell(row, column).value = value
    return workbook, data


class ConvertBriefingTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.source = Path(directory.name) / "briefing.xlsx"
        self.target = Path(directory.name) / "briefing.json"

    def prepare(self, scenario=INSTITUTIONAL, changes=()):
        workbook, expected = fixture_workbook(scenario)
        for sheet, cell, value in changes:
            if sheet not in workbook:
                workbook.create_sheet(sheet)
            workbook[sheet][cell] = value
        workbook.save(self.source)
        workbook.close()
        return expected

    def cli(self, *options):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "convert-briefing.py"),
             "--input", str(self.source), "--output", str(self.target), *options],
            text=True, capture_output=True, check=False,
        )

    def read_output(self, run):
        self.assertEqual(run.returncode, 0, run.stderr)
        return json.loads(self.target.read_text(encoding="utf-8"))

    def assert_rejected(self, message):
        run = self.cli()
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn(message, run.stderr)
        self.assertFalse(self.target.exists())
        return run

    def test_congresso_corporate_express(self):
        expected = self.prepare(CONGRESS, [
            ("Administrativo", "B2", "  CONGRESSO-EXEMPLO  "),
            ("Comercial", "B9", date(2027, 5, 15)),
            ("Comercial", "B10", "4500,00"),
            ("Comercial", "B11", " brl "),
            ("Evento", "B12", "2027-06-12 09:00-03:00"),
            ("Atividades", "A2", " DIA-1 "),
            ("Atividades", "C2", time(9)),
            ("Atividades", "G2", " LIA-EXEMPLO "),
            ("Links_Perfis", "C2", " HTTPS://EXAMPLE.COM/perfil "),
            ("SEO", "B3", "https://CONGRESSO.example.com/"),
        ])
        self.assertEqual(self.read_output(self.cli()), expected)

    def test_casamento_classic_premium(self):
        expected = self.prepare(WEDDING)
        self.assertEqual(self.read_output(self.cli()), expected)

    def test_site_institucional_permanente(self):
        expected = self.prepare()
        self.assertEqual(self.read_output(self.cli()), expected)

    def test_secoes_opcionais_vazias_e_metadados_ignorados(self):
        expected = self.prepare(changes=[
            ("Sobre", "B3", "   "),
            ("Pilares", "A2", "   "),
            ("Instrucoes", "B3", "=1+1"),
            ("Dicionario", "E2", "IGNORAR"),
            ("Exemplos", "A2", "IGNORAR"),
        ])
        run = self.cli()
        self.assertEqual(self.read_output(run), expected)
        self.assertEqual(run.stderr, "")

    def test_rotulos_padronizados_e_personalizados_isolados(self):
        expected = self.prepare(changes=[
            ("Programacao", "B3", "Dias da programação"),
            ("Programacao", "B5", "Palestra"),
            ("Inscricoes", "B6", "Gratuito"),
            ("Inscricoes", "B8", "Inscrições abertas"),
            ("Localizacao", "B8", "Traçar a rota"),
        ])
        run = self.cli()
        self.assertEqual(self.read_output(run), expected)
        self.assertIn("Localizacao!B8", run.stderr)
        self.assertNotIn("Programacao!", run.stderr)
        self.assertNotIn("Inscricoes!", run.stderr)

    def test_secao_explicitamente_desativada_e_express_sem_bloco(self):
        self.prepare(CONGRESS, [
            ("Inscricoes", "B15", "Não"),
            ("Ingressos", "E2", "valor ignorado"),
            ("Inscricoes", "B14", "URL incompleta descartada"),
        ])
        run = self.cli()
        result = self.read_output(run)
        self.assertNotIn("registration", result["content"])
        self.assertIn("registration", result["technical"]["sections"])
        self.assertFalse(result["private"]["sectionActivation"]["registration"])
        self.assertIn("Inscricoes!B15", run.stderr)
        self.assertIn("Inscricoes!B14", run.stderr)
        self.assertIn("Secoes_Express!A6", run.stderr)

    def test_campos_obrigatorios_ausentes(self):
        self.prepare(changes=[("Administrativo", "B3", None), ("Rodape", "B2", None)])
        run = self.assert_rejected("Administrativo!B3")
        self.assertIn("Rodape!B2", run.stderr)

    def test_secao_ativada_sem_conteudo(self):
        self.prepare(changes=[("Sobre", "B8", "Sim")])
        self.assert_rejected("Sobre!B8")

    def test_linha_auxiliar_parcial(self):
        self.prepare(changes=[("Pilares", "A2", "Único campo da linha")])
        self.assert_rejected("Pilares!B2")

    def test_dia_sem_atividades_emite_lista_vazia(self):
        self.prepare(CONGRESS, [("Atividades", f"{column}{row}", None)
                                for row in (2, 3) for column in "ABCDEFG"])
        result = self.read_output(self.cli())
        self.assertEqual(result["content"]["schedule"]["days"][0]["activities"], [])

    def test_rodape_so_com_rotulos_e_ano_e_omitido(self):
        self.prepare(changes=[("Rodape", "B4", None)])
        result = self.read_output(self.cli())
        self.assertNotIn("footer", result["content"])

    def test_rotulo_de_telefone_sem_numero_e_parcial(self):
        self.prepare(changes=[("Rodape", "B4", None), ("Rodape", "B5", "(00) 0000-0000")])
        self.assert_rejected("Rodape!B6")

    def test_identificadores_duplicados_apos_normalizacao(self):
        self.prepare(CONGRESS, [
            ("Atividades", "B3", " ABERTURA "),
            ("Arquivos", "A3", "RETRATO-EXEMPLO"),
        ])
        run = self.assert_rejected("Atividades!B3")
        self.assertIn("Arquivos!A3", run.stderr)
        self.assertIn("duplicado", run.stderr)

    def test_referencias_invalidas(self):
        self.prepare(CONGRESS, [
            ("Atividades", "A3", "dia-inexistente"),
            ("Atividades", "G2", "perfil-inexistente"),
            ("Links_Perfis", "A2", "perfil-inexistente"),
            ("Variantes_Imagem", "A2", "arquivo-inexistente"),
            ("SEO", "B4", "retrato-exemplo"),
        ])
        run = self.assert_rejected("Atividades!A3")
        for cell in ("Atividades!G2", "Links_Perfis!A2", "Variantes_Imagem!A2", "SEO!B4"):
            self.assertIn(cell, run.stderr)

    def test_datas_invalidas_e_instante_sem_offset(self):
        self.prepare(CONGRESS, [
            ("Dias", "B2", "2027-02-30"),
            ("Evento", "B12", "2027-06-12T09:00:00"),
        ])
        run = self.assert_rejected("Dias!B2")
        self.assertIn("Evento!B12", run.stderr)
        self.assertIn("offset", run.stderr)

    def test_valor_monetario_incorreto(self):
        self.prepare(CONGRESS, [("Comercial", "B10", "1.200,00"), ("Ingressos", "E3", "89,99")])
        run = self.assert_rejected("Comercial!B10")
        self.assertIn("Ingressos!E3", run.stderr)

    def test_ingresso_gratuito_com_valor_e_pago_sem_valor(self):
        self.prepare(CONGRESS, [("Ingressos", "E2", 100), ("Ingressos", "E3", None)])
        run = self.assert_rejected("Ingressos!E2")
        self.assertIn("Ingressos!E3", run.stderr)

    def test_formato_email_e_url_invalida_sem_expor_valores(self):
        self.prepare(CONGRESS, [
            ("Administrativo", "B5", "email-invalido"),
            ("Inscricoes", "B14", "https://example.com:99999/"),
        ])
        run = self.assert_rejected("Administrativo!B5")
        self.assertIn("formato inválido (email)", run.stderr)
        self.assertIn("Inscricoes!B14", run.stderr)
        self.assertNotIn("email-invalido", run.stderr)
        self.assertNotIn("example.com", run.stderr)

    def test_formula_em_celula_de_entrada_nao_e_executada(self):
        self.prepare(changes=[("Administrativo", "B3", '=HYPERLINK("https://example.com","Exemplo")')])
        run = self.assert_rejected("Administrativo!B3")
        self.assertIn("sem fórmulas", run.stderr)
        self.assertNotIn("example.com", run.stderr)

    def test_arquivo_de_entrada_inexistente(self):
        self.assert_rejected("arquivo de entrada inexistente")

    def test_nao_sobrescreve_sem_autorizacao(self):
        self.prepare()
        self.target.write_text("original", encoding="utf-8")
        run = self.cli()
        self.assertEqual(run.returncode, 1)
        self.assertIn("--overwrite", run.stderr)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "original")

    def test_sobrescrita_autorizada_apos_validacao(self):
        self.prepare(changes=[("Administrativo", "B3", None)])
        self.target.write_text("original", encoding="utf-8")
        self.assertEqual(self.cli("--overwrite").returncode, 1)
        self.assertEqual(self.target.read_text(encoding="utf-8"), "original")
        expected = self.prepare()
        self.assertEqual(self.read_output(self.cli("--overwrite")), expected)


if __name__ == "__main__":
    unittest.main()
