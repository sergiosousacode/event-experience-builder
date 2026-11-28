"""Testes da validação semântica com cenários exclusivamente fictícios."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "references" / "briefing-examples" / "valid"
CONGRESS = "congresso-corporate-express"
WEDDING = "casamento-classic-premium"
INSTITUTIONAL = "institucional-corporate-permanente"


class ValidateBriefingTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.input = self.root / "briefing.json"
        self.materials = self.root / "materials"
        self.materials.mkdir()

    def load(self, scenario=CONGRESS):
        return json.loads((EXAMPLES / f"{scenario}.json").read_text(encoding="utf-8"))

    def cli(self, data, *args):
        self.input.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
        return self.run_cli(*args)

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts" / "validate-briefing.py"),
             "--input", str(self.input), "--as-of", "2027-06-01", *args],
            text=True, capture_output=True, check=False,
        )

    def assert_result(self, run, code, *messages):
        self.assertEqual(run.returncode, code, run.stdout + run.stderr)
        for message in messages:
            self.assertIn(message, run.stdout)

    def image(self, relative, size):
        target = self.materials / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        Image.new("RGB", size, "#1749A3").save(target)

    def publication_ready(self):
        data = self.load()
        private = data["private"]
        private["administrative"]["updatesOwner"] = "Equipe Fictícia de Manutenção"
        private["assets"][1]["authorizationEvidence"] = "Registro fictício. Validade: 2027-06-01."
        self.image("entrega/retrato-original.jpg", (960, 1200))
        self.image("speakers/retrato.webp", (960, 1200))
        self.image("speakers/retrato-480.webp", (480, 600))
        self.image("entrega/social.webp", (1200, 630))
        self.image("media/social.webp", (1200, 630))
        return data

    def publish(self, data):
        return self.cli(data, "--level", "publicacao", "--materials-dir", str(self.materials))

    def test_congresso_valido_no_briefing(self):
        self.assert_result(self.cli(self.load()), 0, "INFO [NATIVO]", "0 erro(s)")

    def test_congresso_apto_para_publicacao(self):
        self.assert_result(self.publish(self.publication_ready()), 0, "0 erro(s)")

    def test_casamento_sem_palestrantes_ou_inscricoes_nativas(self):
        run = self.cli(self.load(WEDDING))
        self.assert_result(run, 0, "ordem efetiva do Starter: hero, about", "[DESENVOLVIMENTO]")
        self.assertNotIn("content.speakers", run.stdout)
        self.assertNotIn("content.registration", run.stdout)

    def test_institucional_sem_data_aceito_no_briefing(self):
        self.assert_result(self.cli(self.load(INSTITUTIONAL)), 0, "AVISO [ADAPTACAO] content.event.timing")

    def test_institucional_sem_data_exige_adaptacao_para_publicacao(self):
        data = self.load(INSTITUTIONAL)
        data["technical"]["status"] = "published"
        data["private"]["deploymentOwner"] = "Equipe Fictícia"
        data["private"]["administrative"]["updatesOwner"] = "Equipe Fictícia"
        self.assert_result(self.publish(data), 1, "ERRO [ADAPTACAO] content.event.timing")

    def test_fuso_invalido(self):
        data = self.load()
        data["content"]["event"]["timing"]["timeZone"] = "America/CidadeFicticia"
        self.assert_result(self.cli(data), 1, "ERRO [FUSO] content.event.timing.timeZone")

    def test_offset_incompativel(self):
        data = self.load()
        data["content"]["event"]["timing"]["window"]["startsAt"] = "2027-06-12T09:00:00-02:00"
        self.assert_result(self.cli(data), 1, "ERRO [OFFSET] content.event.timing.window.startsAt")

    def test_instantes_utc_representados_com_z(self):
        data = self.load()
        data["content"]["event"]["timing"]["window"] = {
            "startsAt": "2027-06-12T12:00:00Z", "endsAt": "2027-06-12T21:00:00Z",
        }
        self.assert_result(self.cli(data), 0, "0 erro(s)")

    def test_datas_incoerentes(self):
        data = self.load()
        timing = data["content"]["event"]["timing"]
        timing["date"] = "2027-06-13"
        timing["window"]["endsAt"] = "2027-06-12T08:30:00-03:00"
        self.assert_result(self.cli(data), 1, "ERRO [CRONOLOGIA] content.event.timing.date",
                           "ERRO [CRONOLOGIA] content.event.timing.window.endsAt")

    def test_programacao_fora_do_periodo(self):
        data = self.load()
        day = data["content"]["schedule"]["days"][0]
        day["activities"][0]["time"] = "08:59"
        day["activities"][1]["time"] = "18:00"
        self.assert_result(self.cli(data), 1, "ERRO [AGENDA_PERIODO] content.schedule.days.0.activities.0.time",
                           "ERRO [AGENDA_PERIODO] content.schedule.days.0.activities.1.time")
        day["date"] = "2027-06-11"
        self.assert_result(self.cli(data), 1, "ERRO [AGENDA_PERIODO] content.schedule.days.0.date")

    def test_horario_inexistente_na_transicao_de_fuso(self):
        data = self.load()
        timing = data["content"]["event"]["timing"]
        timing.update(timeZone="America/New_York", date="2027-03-14", window={
            "startsAt": "2027-03-14T01:00:00-05:00", "endsAt": "2027-03-14T04:00:00-04:00",
        })
        day = data["content"]["schedule"]["days"][0]
        day["date"] = timing["date"]
        day["activities"][0]["time"] = "02:30"
        day["activities"][1]["time"] = "03:30"
        self.assert_result(self.cli(data), 1, "ERRO [AGENDA_HORARIO] content.schedule.days.0.activities.0.time")

    def test_disponibilidade_invalida(self):
        data = self.load()
        availability = data["private"]["commercial"]["availability"]
        availability["period"] = "45 dias"
        self.assert_result(self.cli(data), 1, "ERRO [SCHEMA] private.commercial.availability.period")
        availability["period"] = "Permanente"
        self.assert_result(self.cli(data), 1, "ERRO [SCHEMA] private.commercial.availability.endAction")

    def test_disponibilidade_independente_do_evento(self):
        data = self.load()
        data["private"]["commercial"]["availability"]["startsAt"] = "2027-07-01T09:00:00+01:00"
        self.assert_result(self.cli(data), 0, "INFO [DISPONIBILIDADE]")

    def test_locale_moeda_e_porta_invalidos(self):
        data = self.load()
        data["technical"]["formatting"].update(locale="zz-ZZ", currency="ZZZ")
        data["content"]["registration"]["destination"] = "https://inscricao.example.com:99999/"
        self.assert_result(self.cli(data), 1, "ERRO [LOCALE]", "ERRO [MOEDA]", "ERRO [URL]")

    def test_arquivo_inexistente(self):
        data = self.publication_ready()
        (self.materials / "entrega/retrato-original.jpg").unlink()
        self.assert_result(self.publish(data), 1, "ERRO [ARQUIVO_AUSENTE] private.assets.0.source")

    def test_imagem_sem_registro_de_evidencia(self):
        data = self.publication_ready()
        del data["private"]["assets"][1]["authorizationEvidence"]
        self.assert_result(self.cli(data), 0, "AVISO [AUTORIZACAO] private.assets.1.authorizationEvidence")
        self.assert_result(self.publish(data), 1, "ERRO [AUTORIZACAO] private.assets.1.authorizationEvidence")

    def test_autorizacao_expirada(self):
        data = self.publication_ready()
        data["private"]["assets"][0]["authorizationEvidence"] = "Registro fictício. Validade: 2027-05-31."
        self.assert_result(self.publish(data), 1, "ERRO [AUTORIZACAO_EXPIRADA] private.assets.0.authorizationEvidence")

    def test_autorizacao_restrita_e_pendente(self):
        data = self.publication_ready()
        data["private"]["assets"][0]["authorization"] = "restrito"
        asset = data["private"]["assets"][1]
        asset["authorization"] = "pendente"
        del asset["publication"]
        self.assert_result(self.publish(data), 1, "ERRO [AUTORIZACAO] private.assets.0.authorization",
                           "ERRO [AUTORIZACAO] private.assets.1.authorization")

    def test_travessia_de_diretorio(self):
        data = self.load()
        data["private"]["assets"][0]["source"] = "../fora.jpg"
        self.assert_result(self.publish(data), 1, "ERRO [SCHEMA] private.assets.0.source")

    def test_link_simbolico_de_arquivo_e_diretorio(self):
        data = self.publication_ready()
        target = self.materials / "media/social.webp"
        outside = self.root / "fora.webp"
        target.replace(outside)
        target.symlink_to(outside)
        external_directory = self.root / "externo"
        (self.materials / "entrega").replace(external_directory)
        (self.materials / "entrega").symlink_to(external_directory, target_is_directory=True)
        self.assert_result(self.publish(data), 1, "ERRO [ARQUIVO_CAMINHO] private.assets.1.publication.path",
                           "ERRO [ARQUIVO_CAMINHO] private.assets.0.source")

    def test_dimensoes_e_proporcao_de_imagem(self):
        data = self.publication_ready()
        self.image("speakers/retrato-480.webp", (450, 400))
        self.image("speakers/retrato.webp", (900, 1200))
        self.assert_result(self.publish(data), 1, "ERRO [DIMENSOES] private.assets.0.publication.path",
                           "ERRO [DIMENSOES] private.assets.0.publication.variants.0.width",
                           "ERRO [PROPORCAO] private.assets.0.publication.variants.0.path")

    def test_origem_remota_e_registrada_sem_baixar(self):
        data = self.publication_ready()
        data["private"]["assets"][0]["source"] = "https://arquivos.example.com/retrato.jpg"
        (self.materials / "entrega/retrato-original.jpg").unlink()
        self.assert_result(self.publish(data), 0, "0 erro(s)")

    def test_credenciais_urls_assinadas_e_chaves_ficticias_sao_redigidas(self):
        data = self.load()
        private = data["private"]
        private["administrative"]["internalNotes"] = "senha: valor-ficticio-verificacao"
        private["assets"][0]["source"] = "https://example.com/foto?X-Amz-Signature=assinatura-ficticia"
        private["assets"][0]["authorizationEvidence"] = "-----BEGIN PRIVATE KEY-----\nFICTICIO"
        data["content"]["registration"]["destination"] = "https://login:credencial-ficticia@example.com"
        run = self.cli(data)
        self.assert_result(run, 1, "ERRO [SEGREDO] private.administrative.internalNotes",
                           "ERRO [SEGREDO] private.assets.0.source",
                           "ERRO [SEGREDO] private.assets.0.authorizationEvidence",
                           "ERRO [SEGREDO] content.registration.destination")
        for secret in ("valor-ficticio-verificacao", "assinatura-ficticia", "credencial-ficticia", "FICTICIO"):
            self.assertNotIn(secret, run.stdout + run.stderr)

    def test_vazamento_de_propriedades_privadas(self):
        data = self.load()
        note = "Nota administrativa exclusivamente fictícia."
        data["private"]["administrative"]["internalNotes"] = note
        event = data["content"]["event"]
        event["description"] += " " + note
        event["budgetInCents"] = 123456789
        event["propriedade-ficticia-sensivel"] = "valor fictício"
        run = self.cli(data)
        self.assert_result(run, 1, "ERRO [PRIVACIDADE] content.event.description",
                           "ERRO [PRIVACIDADE] content.event.budgetInCents")
        for private_value in (note, "123456789", "propriedade-ficticia-sensivel"):
            self.assertNotIn(private_value, run.stdout + run.stderr)

    def test_contato_administrativo_em_conteudo_publico(self):
        data = self.load(INSTITUTIONAL)
        email = data["private"]["administrative"]["briefingEmail"]
        data["content"]["footer"]["contact"]["email"] = email
        self.assert_result(self.cli(data), 0, "AVISO [PRIVACIDADE] content.footer.contact.email")
        data["content"]["event"]["description"] += " " + email
        run = self.cli(data)
        self.assert_result(run, 1, "ERRO [PRIVACIDADE] content.event.description")
        self.assertNotIn(email, run.stdout + run.stderr)

    def test_demo_nao_pode_publicar_como_oficial(self):
        data = self.load(WEDDING)
        data["technical"]["kind"] = "demo"
        del data["technical"]["status"]
        self.assert_result(self.cli(data), 0, "0 erro(s)")
        self.assert_result(self.cli(data, "--level", "publicacao"), 1, "ERRO [ESTADO]")

    def test_publicacao_sem_requisitos(self):
        self.assert_result(self.cli(self.load(WEDDING), "--level", "publicacao"), 1,
                           "ERRO [ESTADO]", "ERRO [DISPONIBILIDADE]", "ERRO [RESPONSAVEL]")
        data = self.load()
        del data["content"]["registration"]["destination"]
        self.assert_result(self.cli(data, "--level", "publicacao"), 1,
                           "ERRO [SCHEMA] content.registration.destination")

    def test_publicacao_arquivada_respeita_seo_e_inscricao(self):
        data = self.publication_ready()
        data["technical"]["status"] = "archived"
        self.assert_result(self.publish(data), 1, "ERRO [SEO] content.seo.allowIndexing")
        data["content"]["seo"]["allowIndexing"] = False
        self.assert_result(self.publish(data), 0, "AVISO [INSCRICAO] content.registration.status")

    def test_classificacao_de_recursos_sem_suporte_nativo(self):
        data = self.load(WEDDING)
        data["extraResources"].append({"resource": "faq"})
        self.assert_result(self.cli(data), 0, "AVISO [ADAPTACAO] extraResources.2.resource",
                           "AVISO [DESENVOLVIMENTO] extraResources.0.resource", "INFO [NATIVO] content.hero")

    def test_compatibilidade_express_com_galeria_personalizada(self):
        data = self.load()
        data["extraResources"] = [{"resource": "galeria"}]
        self.assert_result(self.cli(data), 0, "AVISO [EXTENSAO_VISUAL] extraResources.0.resource",
                           "AVISO [REVISAO_COMERCIAL] extraResources.0.resource", "modelo Express")

    def test_compatibilidade_premium_com_pagamento_integrado(self):
        data = self.load(WEDDING)
        data["extraResources"] = [{
            "resource": "pagamento",
            "publicContent": {"url": "https://pagamentos.example.com/checkout"},
            "internalRequirement": "Integração aprovada em anotação fictícia reservada.",
        }]
        data["private"]["commercial"]["scope"] = "Aprovação fictícia reservada."
        run = self.cli(data)
        self.assert_result(run, 0, "AVISO [INFRAESTRUTURA_ADICIONAL] extraResources.0.resource",
                           "provedor, backend, confirmação e registro das transações",
                           "AVISO [REVISAO_COMERCIAL] extraResources.0.resource", "modelo Premium")
        self.assertNotIn("fictícia reservada", run.stdout + run.stderr)

    def test_compatibilidade_casamento_com_rsvp(self):
        run = self.cli(self.load(WEDDING))
        self.assert_result(run, 0, "AVISO [INFRAESTRUTURA_ADICIONAL] extraResources.0.resource",
                           "RSVP", "acompanhantes", "retenção", "AVISO [REVISAO_COMERCIAL] extraResources.0.resource")

    def test_compatibilidade_festival_com_galeria_e_contagem_regressiva(self):
        data = self.load(WEDDING)
        data["private"]["commercial"]["projectType"] = "Festival"
        data["extraResources"] = [{"resource": "galeria"}, {"resource": "contagem_regressiva"}]
        self.assert_result(self.cli(data), 0, "AVISO [EXTENSAO_VISUAL] extraResources.0.resource",
                           "AVISO [EXTENSAO_VISUAL] extraResources.1.resource", "instante-alvo e o fuso")

    def test_compatibilidade_link_externo_de_inscricao(self):
        run = self.cli(self.load())
        self.assert_result(run, 0, "INFO [CONFIGURAVEL] content.registration.destination",
                           "link externo de inscrição")
        self.assertNotIn("[INFRAESTRUTURA_ADICIONAL]", run.stdout)

    def test_compatibilidade_checkout_externo_sem_requisito_de_integracao(self):
        data = self.load()
        data["extraResources"] = [{
            "resource": "pagamento", "publicContent": {"url": "https://pagamentos.example.com/checkout"},
        }]
        run = self.cli(data)
        self.assert_result(run, 0, "INFO [CONFIGURAVEL] extraResources.0.resource",
                           "entrega se limita ao encaminhamento", "AVISO [REVISAO_COMERCIAL] extraResources.0.resource")
        self.assertNotIn("[INFRAESTRUTURA_ADICIONAL] extraResources.0.resource", run.stdout)
        self.assertNotIn("[DESENVOLVIMENTO] extraResources.0.resource", run.stdout)

    def test_compatibilidade_formulario_persistente(self):
        data = self.load()
        data["extraResources"] = [{"resource": "formulario", "internalRequirement": "Guardar respostas."}]
        self.assert_result(self.cli(data), 0, "AVISO [INFRAESTRUTURA_ADICIONAL] extraResources.0.resource",
                           "formulário persistente", "banco de dados ou armazenamento gerenciado")

    def test_compatibilidade_painel_administrativo(self):
        data = self.load()
        data["extraResources"] = [{"resource": "painel"}]
        self.assert_result(self.cli(data), 0, "AVISO [INFRAESTRUTURA_ADICIONAL] extraResources.0.resource",
                           "backend ou CMS", "autenticação, autorização e armazenamento")

    def test_compatibilidade_institucional_permanente(self):
        run = self.cli(self.load(INSTITUTIONAL))
        self.assert_result(run, 0, "AVISO [ADAPTACAO_ESTRUTURAL] content.event.timing",
                           "INFO [CONFIGURAVEL] private.commercial.availability.period",
                           "AVISO [REVISAO_COMERCIAL] extraResources.0.resource")
        self.assertNotIn("janela contratual termina", run.stdout)

    def test_compatibilidade_secao_selecionada_sem_conteudo(self):
        data = self.load()
        data["technical"]["sections"].append("about")
        self.assert_result(self.cli(data), 0, "AVISO [SECAO_OCULTA] technical.sections.5",
                           "Preencha o conteúdo ou retire a seção da seleção")

    def test_compatibilidade_conteudo_fora_da_selecao_express(self):
        data = self.load()
        data["technical"]["sections"].remove("speakers")
        self.assert_result(self.cli(data), 0, "AVISO [SECAO_DESATIVADA] content.speakers",
                           "Inclua a seção ou confirme a omissão")

    def test_compatibilidade_conteudo_com_seletor_desativado(self):
        data = self.load()
        data["private"]["sectionActivation"] = {"speakers": False}
        self.assert_result(self.cli(data), 1, "ERRO [SECAO_DESATIVADA] content.speakers",
                           "Ative a seção ou retire o bloco", "ERRO [SCHEMA]")

    def test_compatibilidade_disponibilidade_inicia_apos_inicio_do_evento(self):
        data = self.load()
        availability = data["private"]["commercial"]["availability"]
        availability["startsAt"] = "2027-06-12T12:01:00Z"
        self.assert_result(self.cli(data), 0, "AVISO [REVISAO_COMERCIAL] private.commercial.availability.startsAt",
                           "começa após o início do evento")
        availability["startsAt"] = "2027-06-12T12:00:00Z"
        run = self.cli(data)
        self.assert_result(run, 0)
        self.assertNotIn("começa após o início do evento", run.stdout)

    def test_compatibilidade_disponibilidade_termina_durante_evento(self):
        data = self.publication_ready()
        data["private"]["commercial"]["availability"].update(period="30 dias", startsAt="2027-05-13T12:00:00Z")
        self.assert_result(self.publish(data), 1, "ERRO [REVISAO_COMERCIAL] private.commercial.availability",
                           "termina antes do fim do evento")

    def test_compatibilidade_materiais_pos_evento_com_desativacao(self):
        data = self.load(WEDDING)
        data["extraResources"] = [{"resource": "materiais_pos_evento"}]
        self.assert_result(self.cli(data), 0, "AVISO [REVISAO_COMERCIAL] private.commercial.availability.endAction",
                           "prazo de acesso e um destino após o encerramento")

    def test_ordem_e_visibilidade_express(self):
        data = self.load()
        data["technical"]["sections"] = ["footer", "hero", "registration", "speakers"]
        footer = self.load(INSTITUTIONAL)["content"]["footer"]
        footer["navigation"] = [{"section": "schedule", "label": "Agenda"}]
        data["content"]["footer"] = footer
        self.assert_result(self.cli(data), 0, "ordem efetiva do Starter: hero, registration, speakers, footer",
                           "AVISO [NAVEGACAO]", "AVISO [SEO] content.seo.confirmedEventDetails")

    def test_vinculos_e_identificadores(self):
        data = self.load()
        activities = data["content"]["schedule"]["days"][0]["activities"]
        activities[0]["speakerId"] = "perfil-ficticio-ausente"
        activities[1]["id"] = activities[0]["id"]
        self.assert_result(self.cli(data), 1, "ERRO [VINCULO] content.schedule.days.0.activities.0.speakerId",
                           "ERRO [VINCULO] content.schedule.days.0.activities.1.id")

    def test_rejeita_tipos_invalidos_sem_falha_interna(self):
        data = self.load()
        data["content"]["registration"]["tickets"][0]["price"] = 42
        run = self.cli(data)
        self.assert_result(run, 1, "ERRO [SCHEMA] content.registration.tickets.0.price")
        self.assertNotIn("Traceback", run.stderr)
        data["technical"] = 1
        run = self.cli(data)
        self.assert_result(run, 1, "ERRO [SCHEMA] technical")
        self.assertNotIn("Traceback", run.stderr)

    def test_rejeita_json_malformado_sem_expor_entrada(self):
        self.input.write_text('{"segredo-ficticio":1,"segredo-ficticio":2}', encoding="utf-8")
        run = self.run_cli()
        self.assertEqual(run.returncode, 2)
        self.assertIn("ERRO [ENTRADA]", run.stderr)
        self.assertNotIn("segredo-ficticio", run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
