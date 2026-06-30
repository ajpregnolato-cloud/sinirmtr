import customtkinter as ctk
import threading

from src.settings import carregar_configuracoes_api
from src.api_sinir import SinirApi, SinirApiError
from src.sync_sinir import SinirSyncService


class SinirTab(ctk.CTkFrame):
    def __init__(self, master, log_callback=None):
        super().__init__(master)
        self.log_callback = log_callback or (lambda msg: None)
        self._montar_tela()

    def _montar_tela(self):
        ctk.CTkLabel(self, text="SINIR - Sincronização", font=("Arial", 22, "bold")).pack(pady=15)

        botoes = ctk.CTkFrame(self)
        botoes.pack(fill="x", padx=20, pady=10)

        ctk.CTkButton(botoes, text="Testar Conexão", command=self.testar_conexao).pack(side="left", padx=6)
        ctk.CTkButton(botoes, text="Sincronizar Listas", command=self.sincronizar_listas).pack(side="left", padx=6)
        ctk.CTkButton(botoes, text="Sincronizar Resíduos", command=self.sincronizar_residuos).pack(side="left", padx=6)
        ctk.CTkButton(botoes, text="Sincronizar Tudo", command=self.sincronizar_tudo).pack(side="left", padx=6)

        self.log_text = ctk.CTkTextbox(self)
        self.log_text.pack(fill="both", expand=True, padx=20, pady=20)

    def log(self, msg):
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")
        self.log_callback(msg)

    def _api(self):
        cfg = carregar_configuracoes_api()
        return SinirApi(cfg.base_url, cfg.cpf_cnpj, cfg.senha, cfg.unidade)

    def _executar_thread(self, func):
        threading.Thread(target=func, daemon=True).start()

    def testar_conexao(self):
        def run():
            try:
                api = self._api()
                api.autenticar()
                self.log("Conexão/autenticação SINIR realizada com sucesso.")
            except SinirApiError as e:
                self.log(f"Erro SINIR: {e}")
            except Exception as e:
                self.log(f"Erro inesperado: {e}")

        self._executar_thread(run)

    def sincronizar_listas(self):
        def run():
            try:
                sync = SinirSyncService(self._api(), log_callback=self.log)
                sync.sincronizar_unidades_medida()
                sync.sincronizar_estados_fisicos()
                sync.sincronizar_classes()
                sync.sincronizar_acondicionamentos()
                sync.sincronizar_tratamentos()
                self.log("Listas auxiliares sincronizadas.")
            except Exception as e:
                self.log(f"Erro na sincronização: {e}")

        self._executar_thread(run)

    def sincronizar_residuos(self):
        def run():
            try:
                sync = SinirSyncService(self._api(), log_callback=self.log)
                sync.sincronizar_residuos()
            except Exception as e:
                self.log(f"Erro na sincronização de resíduos: {e}")

        self._executar_thread(run)

    def sincronizar_tudo(self):
        def run():
            try:
                sync = SinirSyncService(self._api(), log_callback=self.log)
                sync.sincronizar_tudo()
            except Exception as e:
                self.log(f"Erro na sincronização geral: {e}")

        self._executar_thread(run)