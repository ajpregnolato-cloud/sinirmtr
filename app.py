import tkinter as tk
import customtkinter as ctk

from src.database import inicializar_banco
from src.settings import carregar_configuracoes_api, salvar_configuracoes_api
from src.api_sinir import SinirApi, SinirApiError
from src.ui.cadastros_tab import CadastrosTab
from src.ui.sinir_tab import SinirTab
from src.ui.residuos_tab import ResiduosTab
from src.ui.emissao_tab import EmissaoTab


ctk.set_appearance_mode("light")
ctk.set_default_color_theme("blue")


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        inicializar_banco()

        self.title("MTR SINIR em Lote - Supply")
        self.geometry("1280x720")

        self.tabs = ctk.CTkTabview(self)
        self.tabs.pack(fill="both", expand=True, padx=15, pady=15)

        self.tab_dashboard = self.tabs.add("Dashboard")
        self.tab_config = self.tabs.add("Configurações")
        self.tab_sinir = self.tabs.add("SINIR")
        self.tab_empresas = self.tabs.add("Empresas")
        self.tab_catalogo = self.tabs.add("Catálogo de Resíduos")
        self.tab_emissao = self.tabs.add("Emissão em Lote")
        self.tab_historico = self.tabs.add("Histórico")

        self._montar_dashboard()
        self._montar_api()
        self.sinir_tab = SinirTab(self.tab_sinir, log_callback=self.log)
        self.sinir_tab.pack(fill="both", expand=True)
        self.cadastros_tab = CadastrosTab(self.tab_empresas, log_callback=self.log)
        self.cadastros_tab.pack(fill="both", expand=True)
        self.residuos_tab = ResiduosTab(self.tab_catalogo)
        self.residuos_tab.pack(fill="both", expand=True)
        self._montar_emissao_com_scroll()
        self._montar_logs()

        self._carregar_config()


    def _montar_emissao_com_scroll(self):
        container = ctk.CTkFrame(self.tab_emissao)
        container.pack(fill="both", expand=True, padx=5, pady=5)

        self.emissao_canvas = tk.Canvas(container, highlightthickness=0)
        self.emissao_canvas.pack(side="left", fill="both", expand=True)

        scroll_y = ctk.CTkScrollbar(
            container,
            orientation="vertical",
            command=self.emissao_canvas.yview,
        )
        scroll_y.pack(side="right", fill="y")

        scroll_x = ctk.CTkScrollbar(
            self.tab_emissao,
            orientation="horizontal",
            command=self.emissao_canvas.xview,
        )
        scroll_x.pack(side="bottom", fill="x", padx=5)

        self.emissao_canvas.configure(
            yscrollcommand=scroll_y.set,
            xscrollcommand=scroll_x.set,
        )

        self.emissao_inner = ctk.CTkFrame(self.emissao_canvas)
        self.emissao_canvas.create_window(
            (0, 0),
            window=self.emissao_inner,
            anchor="nw",
        )

        self.emissao_tab = EmissaoTab(self.emissao_inner, log_callback=self.log)
        self.emissao_tab.pack(fill="both", expand=True)

        # Largura mínima maior que telas menores, para permitir rolagem horizontal.
        self.emissao_inner.configure(width=1650)

        def atualizar_scrollregion(_event=None):
            self.emissao_canvas.configure(scrollregion=self.emissao_canvas.bbox("all"))

        self.emissao_inner.bind("<Configure>", atualizar_scrollregion)
        self.emissao_canvas.bind("<Configure>", atualizar_scrollregion)

        def rolar_mouse(event):
            self.emissao_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")

        self.emissao_canvas.bind_all("<MouseWheel>", rolar_mouse)

    def _montar_dashboard(self):
        ctk.CTkLabel(
            self.tab_dashboard,
            text="MTR SINIR em Lote - Supply",
            font=("Arial", 26, "bold"),
        ).pack(pady=30)

        ctk.CTkLabel(
            self.tab_dashboard,
            text="V1: emissão em lote, download de PDFs e vínculo por Ordem de Coleta.",
            font=("Arial", 16),
        ).pack(pady=10)

    def _montar_api(self):
        frame = ctk.CTkFrame(self.tab_config)
        frame.pack(fill="x", padx=20, pady=20)

        self.base_url = self._campo(frame, "Base URL", 0)
        self.cpf_cnpj = self._campo(frame, "CPF/CNPJ API", 1)
        self.unidade = self._campo(frame, "Unidade API", 2)
        self.senha = self._campo(frame, "Senha API", 3, show="*")

        botoes = ctk.CTkFrame(self.tab_config)
        botoes.pack(fill="x", padx=20, pady=10)

        ctk.CTkButton(
            botoes,
            text="Salvar Configuração",
            command=self.salvar_config,
            width=180,
        ).pack(side="left", padx=10, pady=10)

        ctk.CTkButton(
            botoes,
            text="Testar Autenticação",
            command=self.testar_autenticacao,
            width=180,
        ).pack(side="left", padx=10, pady=10)

    def _montar_logs(self):
        self.log_text = ctk.CTkTextbox(self.tab_historico)
        self.log_text.pack(fill="both", expand=True, padx=20, pady=20)

    def _montar_placeholder(self, tab, texto):
        ctk.CTkLabel(tab, text=texto, font=("Arial", 18)).pack(pady=40)

    def _campo(self, parent, label, row, show=None):
        ctk.CTkLabel(parent, text=label, anchor="w").grid(
            row=row, column=0, padx=15, pady=8, sticky="w"
        )
        entry = ctk.CTkEntry(parent, width=650, show=show)
        entry.grid(row=row, column=1, padx=15, pady=8, sticky="w")
        return entry

    def _carregar_config(self):
        cfg = carregar_configuracoes_api()
        self.base_url.insert(0, cfg.base_url)
        self.cpf_cnpj.insert(0, cfg.cpf_cnpj)
        self.unidade.insert(0, cfg.unidade)
        self.senha.insert(0, cfg.senha)
        self.log("Configurações carregadas.")

    def log(self, msg):
        self.log_text.insert("end", msg + "\n")
        self.log_text.see("end")

    def salvar_config(self):
        salvar_configuracoes_api(
            self.base_url.get(),
            self.cpf_cnpj.get(),
            self.unidade.get(),
            self.senha.get(),
        )
        self.log("Configurações salvas com sucesso.")

    def testar_autenticacao(self):
        try:
            self.salvar_config()

            api = SinirApi(
                base_url=self.base_url.get(),
                cpf_cnpj=self.cpf_cnpj.get(),
                senha=self.senha.get(),
                unidade=self.unidade.get(),
            )

            api.autenticar()
            self.log("Autenticação realizada com sucesso.")

        except SinirApiError as e:
            self.log(f"Erro SINIR: {e}")
        except Exception as e:
            self.log(f"Erro inesperado: {e}")


if __name__ == "__main__":
    app = App()
    app.mainloop()