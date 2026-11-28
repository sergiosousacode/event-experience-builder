"""Exercita a integração local com briefings e imagens fictícios."""
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

from test_convert_briefing import fixture_workbook


ROOT = Path(__file__).resolve().parents[1]
VALID = ROOT / "references" / "briefing-examples" / "valid"


class ClientWorkflowTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.site = self.root / "site"
        self.site.mkdir()
        self.materials = self.root / "materiais"
        self.materials.mkdir()
        self.as_of = datetime.now(UTC).date()
        self.input = self.root / "briefing.json"
        self.config = self.site / "src" / "content" / "event.ts"

    def cli(self, script, *options):
        return subprocess.run([sys.executable, str(ROOT / "scripts" / script), *options],
                              text=True, capture_output=True, check=False)

    def client(self, project_id="2027-001", slug="casamento-exemplo", base=None):
        return self.cli("create-client.py", "--id", project_id, "--slug", slug,
                        "--base-dir", str(base or self.root / "clientes"))

    def generate(self, data, *options):
        self.input.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return self.cli("generate-event-config.py", "--input", str(self.input), "--site-dir",
                        str(self.site), "--as-of", self.as_of.isoformat(), *options)

    def fixture(self, name="congresso-corporate-express"):
        return json.loads((VALID / f"{name}.json").read_text(encoding="utf-8"))

    def result(self, run):
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        literal = self.config.read_text(encoding="utf-8").split("export const event: EventConfig = ", 1)[1]
        return json.loads(literal.removesuffix(";\n"))

    def publish(self, data, *opts):
        return self.generate(data, "--mode", "publicacao", "--materials-dir",
                             str(self.materials), *opts)

    def image(self, relative, size):
        dest = self.materials / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", size, "#1749A3").save(dest)

    def ready(self):
        data = self.fixture()
        data["private"]["administrative"]["updatesOwner"] = "Equipe Fictícia"
        data["private"]["assets"][1]["authorizationEvidence"] = "Registro fictício para integração."
        for path, size in {
            "entrega/retrato-original.jpg": (960, 1200), "speakers/retrato.webp": (960, 1200),
            "speakers/retrato-480.webp": (480, 600), "entrega/social.webp": (1200, 630),
            "media/social.webp": (1200, 630),
        }.items():
            self.image(path, size)
        return data

    def test_cria_estrutura_com_template_integro_sem_git(self):
        template = ROOT / "assets" / "briefing-template.xlsx"
        original = template.read_bytes()
        run = self.client()
        self.assertEqual(run.returncode, 0, run.stderr)
        client = self.root / "clientes/2027-001-casamento-exemplo"
        self.assertEqual({path.name for path in client.iterdir()},
                         {"briefing.xlsx", "materiais", "documentos", "site"})
        self.assertTrue(all((client / name).is_dir() for name in ("materiais", "documentos", "site")))
        self.assertEqual((client / "briefing.xlsx").read_bytes(), original)
        self.assertEqual(template.read_bytes(), original)

    def test_cliente_ja_existente_e_preservado(self):
        self.assertEqual(self.client().returncode, 0)
        path = self.root / "clientes/2027-001-casamento-exemplo/briefing.xlsx"
        path.write_bytes(b"arquivo ficticio existente")
        self.assertNotEqual(self.client().returncode, 0)
        self.assertEqual(path.read_bytes(), b"arquivo ficticio existente")

    def test_identificadores_e_base_invalidos(self):
        for project_id, slug in (("../2027", "evento"), ("2027-001", "a/b"),
                                 ("2027-001", ".."), ("2027", "não-ascii")):
            with self.subTest(project_id=project_id, slug=slug):
                self.assertNotEqual(self.client(project_id, slug).returncode, 0)
        base = self.root / "alias"
        base.symlink_to(self.materials, target_is_directory=True)
        self.assertNotEqual(self.client(base=base).returncode, 0)
        self.assertEqual(list(self.materials.iterdir()), [])

    def test_base_dentro_de_repositorio_e_recusada(self):
        git = self.root / ".git"
        git.mkdir()
        (git / "HEAD").write_text("ref: refs/heads/main\n", encoding="utf-8")
        self.assertNotEqual(self.client().returncode, 0)
        self.assertFalse((self.root / "clientes").exists())

    def test_fluxo_cliente_excel_json_e_event_config(self):
        run = self.client()
        self.assertEqual(run.returncode, 0, run.stderr)
        client = self.root / "clientes/2027-001-casamento-exemplo"
        workbook, _ = fixture_workbook("casamento-classic-premium")
        workbook.save(client / "briefing.xlsx")
        workbook.close()
        source = client / "documentos/briefing.json"
        run = self.cli("convert-briefing.py", "--input", str(client / "briefing.xlsx"),
                       "--output", str(source))
        self.assertEqual(run.returncode, 0, run.stderr)
        site = client / "site"
        self.config = site / "src/content/event.ts"
        run = self.cli("generate-event-config.py", "--input", str(source), "--site-dir", str(site))
        self.assertEqual(self.result(run)["experience"], {"mode": "premium"})
        self.assertFalse((site / "briefing.json").exists())

    def test_desenvolvimento_sem_indexacao_destino_ou_campos_internos(self):
        data = self.fixture()
        original = json.dumps(data, ensure_ascii=False)
        config = self.result(self.generate(data))
        self.assertEqual(config["status"], "draft")
        self.assertEqual(config["seo"], {"allowIndexing": False})
        self.assertNotIn("registrationDestination", config)
        self.assertEqual(config["content"]["registration"]["status"], "closed")
        source = self.config.read_text(encoding="utf-8")
        for term in ("budgetInCents", "briefingEmail", "deploymentOwner", "authorizationEvidence",
                     "photoAssetId", "socialImageAssetId", "entrega/", "retrato-exemplo"):
            self.assertNotIn(term, source)
        self.assertEqual(self.input.read_text(encoding="utf-8"), original)

    def test_caracteres_especiais_e_tentativa_de_injecao_sao_dados(self):
        data = self.fixture()
        title = 'Ação é “válida” — "; process.exit(99); // ` ${2+2} </script>\u2028\u2029'
        data["content"]["event"]["title"] = title
        config = self.result(self.generate(data))
        self.assertEqual(config["details"]["title"], title)
        source = self.config.read_text(encoding="utf-8")
        self.assertNotIn("</script>", source)
        self.assertNotIn("\u2028", source)
        run = subprocess.run(["node", "--experimental-strip-types", str(self.config)],
                             text=True, capture_output=True, check=False)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, "")

    def test_ativo_autorizado_e_variante_em_desenvolvimento(self):
        config = self.result(self.generate(self.ready(), "--materials-dir", str(self.materials)))
        profile = config["content"]["speakers"]["profiles"][0]
        self.assertEqual(profile["photo"]["variants"], [{"src": "/speakers/retrato-480.webp", "width": 480}])
        self.assertTrue((self.site / "public/speakers/retrato.webp").is_file())
        self.assertFalse((self.site / "public/media/social.webp").exists())

    def test_ativo_pendente_em_desenvolvimento_usa_iniciais(self):
        data = self.ready()
        asset = data["private"]["assets"][0]
        asset["authorization"] = "pendente"
        del asset["publication"]
        config = self.result(self.generate(data, "--materials-dir", str(self.materials)))
        profile = config["content"]["speakers"]["profiles"][0]
        self.assertNotIn("photo", profile)
        self.assertEqual(profile["initials"], "LE")
        self.assertFalse((self.site / "public").exists())

    def test_publicacao_copia_apenas_imagens_necessarias(self):
        data = self.ready()
        (self.materials / "documento.txt").write_text("Documento fictício", encoding="utf-8")
        config = self.result(self.publish(data))
        self.assertEqual(config["status"], "published")
        self.assertTrue(config["seo"]["allowIndexing"])
        self.assertEqual(config["registrationDestination"], data["content"]["registration"]["destination"])
        self.assertEqual({str(path.relative_to(self.site / "public"))
                          for path in (self.site / "public").rglob("*") if path.is_file()},
                         {"speakers/retrato.webp", "speakers/retrato-480.webp", "media/social.webp"})
        self.assertEqual(config["content"]["schedule"]["days"][0]["activities"][0]["speakerId"], "lia-exemplo")

    def test_publicacao_recusa_ativo_expirado(self):
        data = self.ready()
        expired = self.as_of - timedelta(days=1)
        data["private"]["assets"][1]["authorizationEvidence"] = f"Validade: {expired.isoformat()}."
        run = self.publish(data)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("AUTORIZACAO_EXPIRADA", run.stdout)
        self.assertFalse(self.config.exists())

    def test_geracao_recusa_data_retroativa_de_autorizacao(self):
        past = (self.as_of - timedelta(days=1)).isoformat()
        run = self.generate(self.fixture(), "--as-of", past)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("data atual ou futura", run.stderr)
        self.assertFalse(self.config.exists())

    def test_publicacao_recusa_recursos_adicionais_pendentes(self):
        data = self.ready()
        data["extraResources"] = [{"resource": "formulario", "internalRequirement": "Integração fictícia"}]
        run = self.publish(data)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("resolver recursos adicionais", run.stdout)
        self.assertFalse(self.config.exists())

    def test_casamento_premium_preserva_ausencia_de_secoes(self):
        config = self.result(self.generate(self.fixture("casamento-classic-premium")))
        self.assertEqual(config["experience"], {"mode": "premium"})
        self.assertEqual(set(config["content"]), {"hero", "about"})
        self.assertEqual(config["content"]["about"]["pillars"], [])

    def test_express_omite_secoes_ocultas_e_preserva_palestrante_da_agenda(self):
        data = self.fixture()
        data["technical"]["sections"] = ["hero", "schedule"]
        config = self.result(self.generate(data))
        self.assertEqual(set(config["content"]), {"hero", "schedule", "speakers"})
        self.assertEqual(config["content"]["speakers"]["profiles"][0]["id"], "lia-exemplo")
        self.assertNotIn("photo", config["content"]["speakers"]["profiles"][0])

    def test_institucional_sem_data_sinaliza_adaptacao(self):
        run = self.generate(self.fixture("institucional-corporate-permanente"))
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("EventConfig v1 exige data e fuso", run.stdout)
        self.assertFalse(self.config.exists())

    def test_event_config_existente_exige_autorizacao(self):
        data = self.fixture()
        self.config.parent.mkdir(parents=True)
        self.config.write_bytes(b"// original")
        self.assertNotEqual(self.generate(data).returncode, 0)
        self.assertEqual(self.config.read_bytes(), b"// original")
        self.result(self.generate(data, "--overwrite"))

    def test_destino_simbolico_e_materiais_fora_da_raiz(self):
        data = self.ready()
        asset = self.materials / "speakers/retrato.webp"
        outside = self.root / "fora.webp"
        asset.replace(outside)
        asset.symlink_to(outside)
        self.assertNotEqual(self.publish(data).returncode, 0)
        self.assertFalse(self.config.exists())
        remote = self.root / "externo"
        remote.mkdir()
        (self.site / "src").symlink_to(remote, target_is_directory=True)
        self.assertNotEqual(self.generate(data, "--overwrite").returncode, 0)
        self.assertEqual(list(remote.iterdir()), [])

    def test_ativo_publico_existente_diferente_e_preservado(self):
        data = self.ready()
        existing = self.site / "public/speakers/retrato.webp"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"arquivo existente")
        self.assertNotEqual(self.publish(data, "--overwrite").returncode, 0)
        self.assertEqual(existing.read_bytes(), b"arquivo existente")
        self.assertFalse(self.config.exists())

    def test_recusa_imagem_em_extensao_executavel(self):
        data = self.ready()
        source = self.materials / "media/social.webp"
        source.rename(source.with_suffix(".html"))
        data["private"]["assets"][1]["publication"]["path"] = "/media/social.html"
        run = self.publish(data)
        self.assertNotEqual(run.returncode, 0, run.stdout)
        self.assertIn("ERRO [ATIVO]", run.stdout)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.site / "public/media/social.html").exists())

    def test_briefing_dentro_do_site_e_recusado(self):
        self.input = self.site / "briefing.json"
        run = self.generate(self.fixture())
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("fora do diretório site", run.stderr)
        self.assertFalse(self.config.exists())


if __name__ == "__main__":
    unittest.main()
