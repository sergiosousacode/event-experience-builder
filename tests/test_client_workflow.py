"""Exercita a integração local com briefings e imagens fictícios."""
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import re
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
        self.result(self.generate(data))
        original = self.config.read_bytes()
        data["content"]["event"]["title"] = "Título atualizado"
        self.assertNotEqual(self.generate(data).returncode, 0)
        self.assertNotEqual(self.generate(data, "--overwrite").returncode, 0)
        self.assertEqual(self.config.read_bytes(), original)
        token = self.update_token(self.generate(data, "--dry-run"))
        self.assertEqual(self.result(self.generate(data, "--apply", token))["details"]["title"], "Título atualizado")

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

    def single_sources(self):
        data = self.fixture()
        data["private"]["administrative"]["updatesOwner"] = "Equipe Fictícia"
        portrait, social = data["private"]["assets"]
        portrait["source"] = "retrato.webp"
        social["source"] = "originais/redes/card.webp"
        social["authorizationEvidence"] = "Autorização fictícia para integração."
        self.image(portrait["source"], (960, 1200))
        self.image(social["source"], (1200, 630))
        self.image("speakers/retrato-480.webp", (480, 600))
        return data

    def test_publicacao_usa_originais_na_raiz_e_em_subdiretorio_sem_espelho(self):
        data = self.single_sources()
        originals = {
            "retrato.webp": "speakers/retrato.webp",
            "originais/redes/card.webp": "media/social.webp",
            "speakers/retrato-480.webp": "speakers/retrato-480.webp",
        }
        snapshot = {path: (self.materials / path).read_bytes() for path in originals}
        private_stat = {path: (self.materials / path).stat().st_mtime_ns for path in originals}
        run = self.publish(data)
        config = self.result(run)
        self.assertEqual(config["seo"]["socialImage"]["path"], "/media/social.webp")
        self.assertIn("2 encontrado(s) em materiais, 2 selecionado(s)", run.stdout)
        self.assertIn("3 copiado(s), 0 reutilizado(s)", run.stdout)
        for source, destination in originals.items():
            self.assertEqual((self.site / "public" / destination).read_bytes(), snapshot[source])
            self.assertEqual((self.materials / source).read_bytes(), snapshot[source])
            self.assertEqual((self.materials / source).stat().st_mtime_ns, private_stat[source])
        self.assertEqual({str(p.relative_to(self.materials)) for p in self.materials.rglob("*") if p.is_file()},
                         set(originals))

    def test_publicacao_informa_arquivo_ausente_sem_criar_config(self):
        data = self.single_sources()
        data["private"]["assets"][0]["source"] = "originais/faltando.webp"
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ARQUIVO_AUSENTE", run.stdout)
        self.assertIn("private.assets.0.source", run.stdout)
        self.assertFalse(self.config.exists())

    def test_publicacao_recusa_origem_sem_autorizacao(self):
        data = self.single_sources()
        data["private"]["assets"][0]["authorization"] = "restrito"
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERRO [AUTORIZACAO]", run.stdout)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.site / "public").exists())

    def test_detecta_destino_declarado_duplicado_inclusive_variante(self):
        data = self.single_sources()
        data["private"]["assets"][1]["publication"]["path"] = "/SPEAKERS/RETRATO-480.webp"
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("DESTINO_DUPLICADO", run.stdout)
        self.assertIn("private.assets.0.publication.variants.0.path", run.stdout)
        self.assertFalse(self.config.exists())

    def test_detecta_arquivo_usado_como_diretorio_de_outro_destino(self):
        data = self.single_sources()
        data["private"]["assets"][1]["publication"]["path"] = "/speakers/retrato.webp/social.webp"
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("DESTINO_CONFLITO", run.stdout)
        self.assertFalse(self.config.exists())

    def test_recusa_origens_e_destinos_fora_do_escopo(self):
        data = self.single_sources()
        data["private"]["assets"][0]["source"] = "/etc/original.webp"
        data["private"]["assets"][1]["publication"]["path"] = "/media/../social.webp"
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERRO [SCHEMA] private.assets.0.source", run.stdout)
        self.assertIn("ERRO [SCHEMA] private.assets.1.publication.path", run.stdout)
        self.assertFalse(self.config.exists())

    def test_recusa_link_simbolico_na_origem_sem_espelho(self):
        data = self.single_sources()
        source = self.materials / "retrato.webp"
        external = self.root / "externo.webp"
        source.rename(external)
        source.symlink_to(external)
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERRO [ARQUIVO_CAMINHO] private.assets.0.source", run.stdout)
        self.assertFalse(self.config.exists())

    def test_recusa_raiz_de_materiais_atraves_de_ancestral_simbolico(self):
        data = self.single_sources()
        folder = self.root / "arquivos"
        folder.mkdir()
        self.materials.rename(folder / "materiais")
        link = self.root / "atalho"
        link.symlink_to(folder, target_is_directory=True)
        self.materials = link / "materiais"
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERRO [MATERIAIS]", run.stdout)
        self.assertFalse(self.config.exists())

    def test_reutiliza_imagens_publicas_identicas_sem_regravar(self):
        data = self.single_sources()
        self.result(self.publish(data))
        image = self.site / "public/media/social.webp"
        previous = image.stat()
        run = self.publish(data, "--overwrite")
        self.result(run)
        self.assertIn("0 copiado(s), 3 reutilizado(s)", run.stdout)
        self.assertEqual((image.stat().st_ino, image.stat().st_mtime_ns),
                         (previous.st_ino, previous.st_mtime_ns))

    def test_premium_seleciona_retrato_e_imagem_social_em_publicacao(self):
        data = self.single_sources()
        data["private"]["commercial"]["mode"] = "premium"
        for key in ("sections", "heroVariant", "theme"):
            data["technical"].pop(key, None)
        run = self.publish(data)
        config = self.result(run)
        self.assertEqual(config["experience"], {"mode": "premium"})
        self.assertIn("photo", config["content"]["speakers"]["profiles"][0])
        self.assertIn("socialImage", config["seo"])
        self.assertIn("2 selecionado(s)", run.stdout)

    def test_festival_premium_classifica_capa_logo_e_galeria_como_extensoes(self):
        data = self.fixture("casamento-classic-premium")
        data["private"]["commercial"]["projectType"] = "Festival"
        data["private"]["assets"] = []
        data["extraResources"] = []
        for use in ("hero", "logo_evento", "galeria"):
            asset_id = use.replace("_", "-")
            source = f"originais/{asset_id}.webp"
            self.image(source, (40, 20))
            data["private"]["assets"].append({"id": asset_id, "use": use, "source": source,
                "authorization": "autorizado", "authorizationEvidence": "Autorização fictícia.",
                "publication": {"path": f"/images/{asset_id}.webp"}})
            if use == "galeria":
                data["extraResources"].append({"resource": "galeria", "publicContent": {"assetId": asset_id}})
        run = self.generate(data, "--materials-dir", str(self.materials))
        self.result(run)
        self.assertEqual(run.stdout.count("[ATIVO_EXTENSAO]"), 3)
        self.assertIn("3 encontrado(s) em materiais, 0 selecionado(s)", run.stdout)
        self.assertIn("3 ignorado(s) pelo gerador (1 com referência explícita em extensão)", run.stdout)
        self.assertIn("0 copiado(s), 0 reutilizado(s)", run.stdout)
        self.assertFalse((self.site / "public").exists())


    def test_recusa_destino_publico_existente_com_outra_capitalizacao(self):
        data = self.single_sources()
        existing = self.site / "public/Media"
        existing.mkdir(parents=True)
        run = self.publish(data, "--overwrite")
        self.assertEqual(run.returncode, 1)
        self.assertIn("destino público /media/social.webp conflita", run.stderr)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.site / "public/media").exists())

    def test_publicacao_preserva_webp_com_transparencia(self):
        data = self.single_sources()
        source = self.materials / "originais/redes/card.webp"
        Image.new("RGBA", (1200, 630), (0, 100, 200, 128)).save(source, lossless=True)
        self.result(self.publish(data))
        target = self.site / "public/media/social.webp"
        self.assertEqual(source.read_bytes(), target.read_bytes())
        with Image.open(target) as image:
            self.assertEqual(image.getpixel((0, 0))[3], 128)

    def test_publicacao_recusa_gif_disfarcado_no_original_com_derivado_valido(self):
        data = self.single_sources()
        source = self.materials / data["private"]["assets"][0]["source"]
        Image.new("RGB", (8, 8), "blue").save(source, format="GIF")
        self.image("speakers/retrato.webp", (960, 1200))

        run = self.publish(data)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("ERRO [IMAGEM] private.assets.0.source", run.stdout)
        self.assertFalse(self.config.exists())

    def test_publicacao_recusa_xbm_disfarcado_no_derivado(self):
        data = self.single_sources()
        destination = self.materials / "media/social.webp"
        destination.parent.mkdir()
        Image.new("1", (8, 8)).save(destination, format="XBM")

        run = self.publish(data)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("ERRO [ATIVO] private.assets.1.publication.path", run.stdout)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.site / "public").exists())

    def test_publicacao_preserva_gif_com_extensao_correspondente(self):
        data = self.single_sources()
        social = data["private"]["assets"][1]
        social["source"] = "originais/redes/card.gif"
        social["publication"]["path"] = "/media/social.gif"
        self.image(social["source"], (1200, 630))

        result = self.result(self.publish(data))
        self.assertEqual(result["seo"]["socialImage"]["path"], "/media/social.gif")
        self.assertEqual((self.site / "public/media/social.gif").read_bytes(),
                         (self.materials / social["source"]).read_bytes())

    def test_publicacao_exige_derivado_quando_original_tem_outro_formato(self):
        data = self.single_sources()
        portrait = data["private"]["assets"][0]
        portrait["source"] = "originais/retrato.jpg"
        self.image(portrait["source"], (960, 1200))
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERRO [ATIVO] private.assets.0.publication.path", run.stdout)
        self.assertFalse(self.config.exists())
        self.assertFalse((self.site / "public").exists())

        self.image("speakers/retrato.webp", (960, 1200))
        self.result(self.publish(data))
        self.assertEqual((self.site / "public/speakers/retrato.webp").read_bytes(),
                         (self.materials / "speakers/retrato.webp").read_bytes())

    def test_publicacao_usa_origem_https_apenas_com_derivado_local(self):
        data = self.single_sources()
        social = data["private"]["assets"][1]
        social["source"] = "https://origem.example/social.webp"
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERRO [ARQUIVO_AUSENTE] private.assets.1.publication.path", run.stdout)
        self.assertFalse(self.config.exists())

        self.image("media/social.webp", (1200, 630))
        run = self.publish(data)
        self.result(run)
        self.assertIn("2 encontrado(s) em materiais", run.stdout)
        self.assertEqual((self.site / "public/media/social.webp").read_bytes(),
                         (self.materials / "media/social.webp").read_bytes())

    def test_detecta_pastas_publicas_declaradas_com_grafia_inconsistente(self):
        data = self.single_sources()
        data["private"]["assets"][1]["publication"]["path"] = "/Speakers/social.webp"
        run = self.publish(data)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERRO [DESTINO_CONFLITO] private.assets.1.publication.path", run.stdout)
        self.assertFalse(self.config.exists())

    def update_token(self, run):
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        match = re.search(r"Token da candidata: ([0-9a-f]{64})", run.stdout)
        self.assertIsNotNone(match, run.stdout)
        return match[1]

    def update_state(self):
        states = list(self.root.glob(".eeb-event-config-*"))
        self.assertEqual(len(states), 1, states)
        return states[0]

    def site_snapshot(self):
        return {str(path.relative_to(self.site)): (path.stat().st_ino, path.stat().st_mtime_ns,
                                                    path.read_bytes() if path.is_file() else None)
                for path in self.site.rglob("*")}

    def test_regeneracao_inicial_registra_configuracao_fora_do_site(self):
        self.result(self.generate(self.fixture()))
        state = self.update_state()
        self.assertEqual(state.stat().st_mode & 0o777, 0o700)
        records = list(state.glob("gerado-*.ts"))
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0].read_bytes(), self.config.read_bytes())
        self.assertEqual(records[0].stat().st_mode & 0o777, 0o600)
        self.assertEqual(list(state.glob("backup-*")), [])

    def test_regeneracao_simula_criacao_sem_gravar_site_ou_historico(self):
        data = self.single_sources()
        self.update_token(self.publish(data, "--dry-run"))
        self.assertEqual(self.site_snapshot(), {})
        self.assertEqual(list(self.root.glob(".eeb-event-config-*")), [])

    def test_regeneracao_produz_candidata_e_relatorio_privados(self):
        data = self.fixture()
        self.result(self.generate(data))
        original = self.site_snapshot()
        activities = data["content"]["schedule"]["days"][0]["activities"]
        activities[0]["time"] = "09:30"
        activities[1] = {"id": "trilha", "time": "11:00", "kind": "talk",
                         "title": "Trilha nova", "description": "Sessão fictícia."}
        run = self.generate(data, "--prepare")
        token = self.update_token(run)
        self.assertEqual(self.site_snapshot(), original)
        self.assertIn('ALTERACAO ["content", "schedule", "days", "id=dia-1", "activities", "id=abertura", "time"]', run.stdout)
        self.assertIn('REMOCAO ["content", "schedule", "days", "id=dia-1", "activities", "id=intervalo"]', run.stdout)
        self.assertIn('INCLUSAO ["content", "schedule", "days", "id=dia-1", "activities", "id=trilha"]', run.stdout)
        reviews = list(self.update_state().glob("revisao-*"))
        self.assertEqual(len(reviews), 1)
        review = reviews[0]
        report = json.loads((review / "comparacao.json").read_text(encoding="utf-8"))
        self.assertEqual(report["token"], token)
        self.assertIn(("09:00", "09:30"), [(item.get("anterior"), item.get("candidato")) for item in report["alteracoes"]])
        self.assertEqual((review / "event.candidato.ts").stat().st_mode & 0o777, 0o600)
        config = self.result(self.generate(data, "--apply", token))
        self.assertEqual(config["content"]["schedule"]["days"][0]["activities"][1]["id"], "trilha")
        self.assertEqual(self.config.read_bytes(), (review / "event.candidato.ts").read_bytes())

    def test_regeneracao_atualiza_ingresso_por_id(self):
        data = self.fixture()
        self.result(self.generate(data))
        data["content"]["registration"]["tickets"][1]["price"]["amountInCents"] = 11900
        run = self.generate(data, "--dry-run")
        token = self.update_token(run)
        self.assertIn('"id=oficinas", "price", "amountInCents"', run.stdout)
        config = self.result(self.generate(data, "--apply", token))
        self.assertEqual(config["content"]["registration"]["tickets"][1]["price"]["amountInCents"], 11900)

    def test_regeneracao_altera_palestrantes_e_mantem_imagens_desreferenciadas(self):
        data = self.single_sources()
        self.result(self.publish(data))
        profile = data["content"]["speakers"]["profiles"][0]
        profile["name"] = "Nome revisado"
        del profile["photoAssetId"]
        portrait = self.site / "public/speakers/retrato.webp"
        previous = (portrait.stat().st_ino, portrait.read_bytes())
        run = self.publish(data, "--dry-run")
        token = self.update_token(run)
        self.assertIn('"id=lia-exemplo", "name"', run.stdout)
        self.assertIn('REMOCAO ["content", "speakers", "profiles", "id=lia-exemplo", "photo"]', run.stdout)
        config = self.result(self.publish(data, "--apply", token))
        self.assertNotIn("photo", config["content"]["speakers"]["profiles"][0])
        self.assertEqual((portrait.stat().st_ino, portrait.read_bytes()), previous)

    def test_regeneracao_bloqueia_correcao_editorial_manual(self):
        data = self.fixture()
        self.result(self.generate(data))
        edited = self.config.read_bytes().replace(b'"Saiba mais"', b'"Corre\xc3\xa7\xc3\xa3o editorial"')
        self.config.write_bytes(edited)
        data["content"]["hero"]["exploreLabel"] = "Confira o evento"
        run = self.generate(data, "--prepare")
        token = self.update_token(run)
        self.assertIn("EventConfig atual: revisao-humana", run.stdout)
        self.assertIn('ALTERACAO ["content", "hero", "exploreLabel"]', run.stdout)
        refused = self.generate(data, "--apply", token)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("revise manualmente", refused.stderr)
        self.assertEqual(self.config.read_bytes(), edited)
        self.assertEqual(list(self.update_state().glob("backup-*")), [])

    def test_regeneracao_premium_com_import_personalizado_exige_revisao(self):
        data = self.fixture("casamento-classic-premium")
        self.result(self.generate(data))
        custom = b'import "./personalizado";\n' + self.config.read_bytes()
        self.config.write_bytes(custom)
        module = self.config.with_name("personalizado.ts")
        module.write_bytes(b'throw new Error("este modulo nao pode ser executado");\n')
        data["content"]["hero"]["exploreLabel"] = "Celebração"
        before = self.site_snapshot()
        run = self.generate(data, "--prepare")
        token = self.update_token(run)
        self.assertIn("Comparação semântica indisponível", run.stdout)
        self.assertNotIn("este modulo", run.stdout + run.stderr)
        self.assertNotEqual(self.generate(data, "--apply", token).returncode, 0)
        self.assertEqual(self.site_snapshot(), before)

    def test_regeneracao_recusa_token_obsoleto_apos_alteracao_no_briefing(self):
        data = self.fixture()
        self.result(self.generate(data))
        before = self.site_snapshot()
        data["content"]["event"]["title"] = "Primeira versão"
        token = self.update_token(self.generate(data, "--dry-run"))
        data["content"]["event"]["title"] = "Segunda versão"
        run = self.generate(data, "--apply", token)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("Revise um novo plano", run.stderr)
        self.assertEqual(self.site_snapshot(), before)

    def test_regeneracao_cria_backup_e_restaura_os_bytes_anteriores(self):
        data = self.fixture()
        self.result(self.generate(data))
        before = self.config.read_bytes()
        data["content"]["event"]["title"] = "Nome da nova edição"
        token = self.update_token(self.generate(data, "--dry-run"))
        applied = self.generate(data, "--apply", token)
        self.result(applied)
        match = re.search(r"Backup privado: ([0-9a-f]{32})", applied.stdout)
        self.assertIsNotNone(match)
        record = self.update_state() / f"backup-{match[1]}.json"
        self.assertEqual(record.stat().st_mode & 0o777, 0o600)
        rollback = self.cli("generate-event-config.py", "--site-dir", str(self.site),
                            "--state-dir", str(self.root), "--rollback", match[1])
        self.assertEqual(rollback.returncode, 0, rollback.stdout + rollback.stderr)
        self.assertEqual(self.config.read_bytes(), before)
        self.assertEqual(len(list(self.update_state().glob("backup-*"))), 2)

    def test_regeneracao_rollback_recusa_configuracao_editada_depois_da_aplicacao(self):
        data = self.fixture()
        self.result(self.generate(data))
        data["content"]["event"]["title"] = "Nova edição"
        token = self.update_token(self.generate(data, "--dry-run"))
        applied = self.generate(data, "--apply", token)
        self.result(applied)
        backup_id = re.search(r"Backup privado: ([0-9a-f]{32})", applied.stdout)[1]
        edited = self.config.read_bytes() + b"// edicao posterior\n"
        self.config.write_bytes(edited)
        run = self.cli("generate-event-config.py", "--site-dir", str(self.site),
                       "--state-dir", str(self.root), "--rollback", backup_id)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("diverge da versão instalada", run.stderr)
        self.assertEqual(self.config.read_bytes(), edited)

    def test_regeneracao_rollback_recusa_backup_com_bytes_corrompidos(self):
        data = self.fixture()
        self.result(self.generate(data))
        data["content"]["event"]["title"] = "Título da nova edição"
        token = self.update_token(self.generate(data, "--dry-run"))
        run = self.generate(data, "--apply", token)
        self.result(run)
        applied = self.config.read_bytes()
        backup_id = re.search(r"Backup privado: ([0-9a-f]{32})", run.stdout)[1]
        path = self.update_state() / f"backup-{backup_id}.json"
        record = json.loads(path.read_text(encoding="utf-8"))
        record["anterior"] = "Y29ycm9tcGlkbw=="
        path.write_text(json.dumps(record), encoding="utf-8")

        rollback = self.cli("generate-event-config.py", "--site-dir", str(self.site),
                            "--state-dir", str(self.root), "--rollback", backup_id)
        self.assertEqual(rollback.returncode, 1)
        self.assertIn("backup inválido ou corrompido", rollback.stderr)
        self.assertEqual(self.config.read_bytes(), applied)

    def test_regeneracao_revalida_autorizacao_revogada_apos_previa(self):
        data = self.single_sources()
        self.result(self.publish(data))
        data["content"]["event"]["title"] = "Título da nova edição"
        token = self.update_token(self.publish(data, "--dry-run"))
        previous = self.site_snapshot()
        data["private"]["assets"][0]["authorization"] = "restrito"

        run = self.publish(data, "--apply", token)
        self.assertEqual(run.returncode, 1)
        self.assertIn("ERRO [AUTORIZACAO]", run.stdout)
        self.assertEqual(self.site_snapshot(), previous)
        self.assertEqual(list(self.update_state().glob("backup-*")), [])

    def test_regeneracao_preserva_anterior_quando_substituicao_atomica_falha(self):
        data = self.single_sources()
        self.result(self.generate(data))
        before = self.config.read_bytes()
        token = self.update_token(self.publish(data, "--dry-run"))
        injection = """
import os
import runpy
import sys
from unittest.mock import patch

script = sys.argv.pop(1)
sys.path.insert(0, os.path.dirname(script))
with patch("client_files.os.replace", side_effect=OSError("falha simulada")):
    runpy.run_path(script, run_name="__main__")
"""
        run = subprocess.run([sys.executable, "-c", injection, str(ROOT / "scripts/generate-event-config.py"),
                              "--input", str(self.input), "--site-dir", str(self.site), "--mode", "publicacao",
                              "--materials-dir", str(self.materials), "--apply", token],
                             text=True, capture_output=True, check=False)
        self.assertEqual(run.returncode, 1, run.stdout + run.stderr)
        self.assertIn("Backup privado:", run.stdout)
        self.assertEqual(self.config.read_bytes(), before)
        self.assertEqual(list((self.site / "public").rglob("*.webp")), [])
        self.assertEqual(list(self.site.rglob(".eeb-*")), [])

    def test_regeneracao_bloqueia_conflito_com_imagem_publica(self):
        data = self.single_sources()
        self.result(self.generate(data))
        token = self.update_token(self.publish(data, "--dry-run"))
        image = self.site / "public/speakers/retrato.webp"
        image.parent.mkdir(parents=True)
        image.write_bytes(b"imagem administrada localmente")
        before = self.site_snapshot()
        run = self.publish(data, "--apply", token)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("ativo diferente no destino público", run.stderr)
        self.assertEqual(self.site_snapshot(), before)
        self.assertEqual(list(self.update_state().glob("backup-*")), [])

    def test_regeneracao_revalida_briefing_na_aplicacao(self):
        data = self.fixture()
        self.result(self.generate(data))
        before = self.site_snapshot()
        data["content"]["event"]["title"] = "Título revisado"
        token = self.update_token(self.generate(data, "--dry-run"))
        del data["content"]["event"]["title"]
        run = self.generate(data, "--apply", token)
        self.assertNotEqual(run.returncode, 0)
        self.assertIn("[SCHEMA]", run.stdout)
        self.assertEqual(self.site_snapshot(), before)

    def test_regeneracao_preserva_theme_componentes_e_extensoes_premium(self):
        data = self.fixture("casamento-classic-premium")
        self.result(self.generate(data))
        for path in ("src/theme/premium.css", "src/components/galeria.tsx",
                     "src/content/extensao.ts", "public/custom/arte.webp"):
            target = self.site / path
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(path.encode())
        old = self.site_snapshot()
        data["content"]["about"]["title"] = "Celebração revisada"
        token = self.update_token(self.generate(data, "--dry-run"))
        self.result(self.generate(data, "--apply", token))
        new = self.site_snapshot()
        # A troca atômica altera a entrada de diretório que contém event.ts.
        for path in ("src/content", "src/content/event.ts"):
            del old[path], new[path]
        self.assertEqual(new, old)

    def test_regeneracao_adota_apenas_geracao_anterior_identica(self):
        data = self.fixture()
        self.result(self.generate(data))
        self.update_state().rename(self.root / "outro-historico")
        before = self.site_snapshot()
        old_title = data["content"]["event"]["title"]
        data["content"]["event"]["title"] = "Conteúdo divergente"
        self.assertNotEqual(self.generate(data, "--adopt").returncode, 0)
        self.assertEqual(list(self.root.glob(".eeb-event-config-*")), [])
        data["content"]["event"]["title"] = old_title
        run = self.generate(data, "--adopt")
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        self.assertEqual(self.site_snapshot(), before)
        self.assertIn("EventConfig atual: gerenciado", self.generate(data, "--dry-run").stdout)

    def test_regeneracao_recusa_historico_dentro_do_site_ou_de_public(self):
        outside_public = self.root / "public"
        outside_public.mkdir()
        for path in (self.site, outside_public):
            with self.subTest(path=path.name):
                run = self.generate(self.fixture(), "--prepare", "--state-dir", str(path))
                self.assertNotEqual(run.returncode, 0)
                self.assertIn("fora do site e das saídas públicas", run.stderr)
                self.assertEqual(list(path.iterdir()), [])

    def test_recusa_criar_cliente_em_destino_publico_ainda_inexistente(self):
        base = self.root / "dist" / "projetos"
        run = self.client(base=base)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("destino privado em saída pública", run.stderr)
        self.assertFalse((self.root / "dist").exists())

    def test_conversor_recusa_site_vazio_da_estrutura_do_cliente(self):
        self.assertEqual(self.client().returncode, 0)
        client = self.root / "clientes/2027-001-casamento-exemplo"
        workbook, _ = fixture_workbook("casamento-classic-premium")
        workbook.save(client / "briefing.xlsx")
        workbook.close()
        run = self.cli("convert-briefing.py", "--input", str(client / "briefing.xlsx"),
                       "--output", str(client / "site/briefing.json"))
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("dentro do site do cliente", run.stderr)
        self.assertEqual(list((client / "site").iterdir()), [])

    def test_recusa_candidatas_e_relatorios_em_saidas_publicas(self):
        for name in ("out", "dist", "build", ".next"):
            with self.subTest(name=name):
                parent = self.root / name / "nested"
                parent.mkdir(parents=True)
                run = self.generate(self.fixture(), "--state-dir", str(parent), "--prepare")
                self.assertEqual(run.returncode, 1, run.stderr)
                self.assertIn("fora do site e das saídas públicas", run.stderr)
                self.assertEqual(list(parent.iterdir()), [])
                self.assertFalse(self.config.exists())

    def test_recusa_diretorio_personalizado_do_site_com_barra_dupla(self):
        private = self.site / "downloads"
        private.mkdir()
        run = self.generate(self.fixture(), "--state-dir", "/" + str(private), "--prepare")
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("destino privado dentro do site", run.stderr)
        self.assertEqual(list(private.iterdir()), [])

    def test_recusa_historico_padrao_ao_lado_de_briefing_em_out(self):
        self.input = self.root / "out" / "briefing.json"
        self.input.parent.mkdir()
        run = self.generate(self.fixture())
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("fora do site e das saídas públicas", run.stderr)
        self.assertEqual(list(self.input.parent.iterdir()), [self.input])
        self.assertFalse(self.config.exists())

    def test_recusa_historico_em_pasta_publica_acessada_por_link(self):
        public = self.root / "out"
        public.mkdir()
        alias = self.root / "documentos"
        alias.symlink_to(public, target_is_directory=True)
        run = self.generate(self.fixture(), "--state-dir", str(alias), "--prepare")
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("sem links simbólicos", run.stderr)
        self.assertEqual(list(public.iterdir()), [])

    def test_recusa_backup_em_destino_publico_mesmo_com_token_valido(self):
        data = self.fixture()
        self.result(self.generate(data))
        snapshot = self.site_snapshot()
        data["content"]["event"]["title"] = "Mudança revisada"
        token = self.update_token(self.generate(data, "--dry-run"))
        out = self.root / "build"
        out.mkdir()
        existing = out / "existente.json"
        existing.write_bytes(b"preservar")
        run = self.generate(data, "--state-dir", str(out), "--apply", token)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("fora do site e das saídas públicas", run.stderr)
        self.assertEqual(self.site_snapshot(), snapshot)
        self.assertEqual(list(out.iterdir()), [existing])
        self.assertEqual(existing.read_bytes(), b"preservar")
        self.assertEqual(list(self.update_state().glob("backup-*")), [])

    def test_recusa_rollback_quando_destino_do_backup_e_publico(self):
        state = self.root / "dist"
        state.mkdir()
        run = self.cli("generate-event-config.py", "--site-dir", str(self.site),
                       "--state-dir", str(state), "--rollback", "0" * 32)
        self.assertEqual(run.returncode, 1, run.stderr)
        self.assertIn("fora do site e das saídas públicas", run.stderr)
        self.assertEqual(list(state.iterdir()), [])
        self.assertFalse(self.config.exists())


if __name__ == "__main__":
    unittest.main()
